"""Generate token-major BF16 KV and the matched byte-split frame input."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


MODELS = {
    "1.5b": ("Qwen/Qwen2.5-1.5B-Instruct", "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"),
    "7b": ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"),
}
TOKENS_PER_FRAME = 256


def layers(cache):
    if hasattr(cache, "layers"):
        return [(layer.keys, layer.values) for layer in cache.layers]
    if hasattr(cache, "key_cache"):
        return list(zip(cache.key_cache, cache.value_cache, strict=True))
    if hasattr(cache, "to_legacy_cache"):
        return cache.to_legacy_cache()
    return cache


def save_frames(frames, frame_bytes, output, label):
    sha, split_sha = hashlib.sha256(), hashlib.sha256()
    count = 0
    with (
        (output / f"{label}.kv").open("xb") as raw,
        (output / f"{label}.split").open("xb") as split,
    ):
        for frame in frames:
            if len(frame) != frame_bytes:
                raise ValueError("KV frame was truncated")
            hi_lo = frame[1::2] + frame[0::2]
            restored = bytearray(frame_bytes)
            restored[0::2] = hi_lo[frame_bytes // 2:]
            restored[1::2] = hi_lo[:frame_bytes // 2]
            if restored != frame:
                raise ValueError("BF16 layout round trip failed")
            raw.write(frame)
            split.write(hi_lo)
            sha.update(frame)
            split_sha.update(hi_lo)
            count += 1
    return {
        "frame_bytes": frame_bytes, "frames": count, "bytes": count * frame_bytes,
        "sha256": sha.hexdigest(), "split_sha256": split_sha.hexdigest(),
    }


def kv_frames(pairs, tokens, dtype):
    import torch

    for keys, values in pairs:
        for tensor in (keys, values):
            view = tensor[0].permute(1, 0, 2).contiguous()
            if view.shape[0] != tokens or view.dtype != dtype:
                raise ValueError("unexpected KV tensor geometry")
            for offset in range(0, tokens, TOKENS_PER_FRAME):
                yield view[offset:offset + TOKENS_PER_FRAME].view(torch.uint8).cpu().numpy().tobytes()


def make_inputs(args):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    name, revision = MODELS[args.model]
    tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(name, revision=revision,
                                               dtype=torch.bfloat16).cuda().eval()
    source = args.code_source
    commit = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    stems = sorted(p for p in (source / "src").iterdir() if p.suffix in (".cpp", ".h") and p.is_file())
    code = "".join(path.read_text(encoding="utf-8", errors="replace") for path in stems)
    starts = [("code_16k", code, 16384)]
    if args.model == "1.5b":
        with args.enwik.open(encoding="utf-8", errors="replace") as handle:
            starts.insert(0, ("enwik8_4k", handle.read(400000), 4096))
    model_rows = {}
    for label, text, tokens in starts:
        ids = tokenizer(text, return_tensors="pt").input_ids[:, :tokens].cuda()
        if ids.shape[1] != tokens:
            raise ValueError("KV prompt shorter than fixed token count")
        with torch.inference_mode():
            cache = model(ids, use_cache=True).past_key_values
        pairs = layers(cache)
        frame_bytes = pairs[0][0].shape[1] * pairs[0][0].shape[-1] * 2 * TOKENS_PER_FRAME
        written = save_frames(kv_frames(pairs, tokens, torch.bfloat16), frame_bytes, args.output, label)
        if written["frames"] != len(pairs) * 2 * (tokens // TOKENS_PER_FRAME):
            raise ValueError("incomplete KV frame grid")
        model_rows[label] = {
            "tokens": tokens, "layers": len(pairs), **written,
            "token_sha256": hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest(),
        }
        del pairs, cache, ids
        torch.cuda.empty_cache()
    return {
        "model": name, "model_revision": revision, "aceapex_text_commit": commit,
        "torch": torch.__version__, "transformers": transformers.__version__,
        "datasets": model_rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, default="1.5b")
    parser.add_argument("--code-source", type=Path, required=True)
    parser.add_argument("--enwik", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    record = make_inputs(args)
    (args.output / "data.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
