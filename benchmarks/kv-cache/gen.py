"""Generate BF16 and locally quantized FP8 KV cache from fixed prompts."""

import argparse
import hashlib
import json
from pathlib import Path


DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
DEFAULT_REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
FRAME_TOKENS = 256


def cache_pairs(cache):
    if hasattr(cache, "layers"):
        return [(layer.keys, layer.values) for layer in cache.layers]
    if hasattr(cache, "key_cache"):
        return list(zip(cache.key_cache, cache.value_cache, strict=True))
    if hasattr(cache, "to_legacy_cache"):
        return cache.to_legacy_cache()
    return cache


def write_prompt(args, tokenizer, model, name, text, tokens):
    import torch

    ids = tokenizer(text, return_tensors="pt").input_ids[:, :tokens].to(args.device)
    if ids.shape[1] != tokens:
        raise ValueError(f"Prompt {name} is shorter than {tokens} tokens")
    with torch.no_grad():
        pairs = cache_pairs(model(ids, use_cache=True).past_key_values)

    bf16_digest = hashlib.sha256()
    fp8_digest = hashlib.sha256()
    scales = []
    with (
        (args.output_dir / f"{name}.bf16").open("xb") as bf16_file,
        (args.output_dir / f"{name}.fp8").open("xb") as fp8_file,
    ):
        for keys, values in pairs:
            for tensor in (keys, values):
                tensor = tensor[0].permute(1, 0, 2).contiguous()
                if tensor.dtype != torch.bfloat16 or tensor.shape[0] != tokens:
                    raise ValueError(f"Unexpected KV tensor for {name}")
                data = tensor.view(torch.uint8).cpu().numpy().tobytes()
                bf16_file.write(data)
                bf16_digest.update(data)

                # Match the original per-tensor E4M3FN quantization.
                scale = (tensor.float().abs().amax() / 448.0).clamp(min=1e-12)
                scales.append(float(scale))
                quantized = (tensor.float() / scale).to(torch.float8_e4m3fn)
                data = quantized.view(torch.uint8).cpu().numpy().tobytes()
                fp8_file.write(data)
                fp8_digest.update(data)

        bf16_bytes = bf16_file.tell()
        fp8_bytes = fp8_file.tell()

    scale_file = args.output_dir / f"{name}.fp8scales"
    with scale_file.open("x", encoding="utf-8") as output:
        json.dump(scales, output)

    keys = pairs[0][0]
    frame_fp8 = FRAME_TOKENS * keys.shape[1] * keys.shape[3]
    return {
        "tokens": tokens,
        "layers": len(pairs),
        "bf16": {"bytes": bf16_bytes, "frame_bytes": frame_fp8 * 2, "sha256": bf16_digest.hexdigest()},
        "fp8": {"bytes": fp8_bytes, "frame_bytes": frame_fp8, "sha256": fp8_digest.hexdigest()},
        "fp8_scales_bytes": scale_file.stat().st_size,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enwik8", type=Path, required=True, help="Path to the unpacked enwik8 file")
    parser.add_argument("--aceapex-source", type=Path, required=True, help="ACEAPEX checkout root")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--revision", help="Hugging Face model commit")
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    parser.add_argument("--enwik-tokens", type=int, default=4096)
    parser.add_argument("--code-tokens", type=int, default=16384)
    args = parser.parse_args()

    if not args.revision:
        if args.model != DEFAULT_MODEL:
            parser.error("--revision is required for a different model")
        args.revision = DEFAULT_REVISION
    if any(count <= 0 or count % FRAME_TOKENS for count in (args.enwik_tokens, args.code_tokens)):
        parser.error(f"Token counts must be positive multiples of {FRAME_TOKENS}")

    is_historical_grid = (args.enwik_tokens, args.code_tokens) == (4096, 16384)
    suffix = lambda count: f"{count // 1024}k" if count % 1024 == 0 else str(count)
    with args.enwik8.open(encoding="utf-8", errors="replace") as corpus:
        prose = corpus.read(400000)
    sources = sorted(path for path in (args.aceapex_source / "src").iterdir()
                     if path.is_file() and path.suffix in (".cpp", ".h"))
    if not sources:
        raise ValueError("ACEAPEX source prompt is empty")
    code = "".join(path.read_text(encoding="utf-8", errors="replace") for path in sources)
    prompts = (
        (f"enwik8_{suffix(args.enwik_tokens)}", prose, args.enwik_tokens),
        (f"code_{suffix(args.code_tokens)}", code, args.code_tokens),
    )

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, revision=args.revision, torch_dtype=torch.bfloat16
    ).to(args.device).eval()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "model": args.model,
        "model_revision": args.revision,
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "device": args.device,
        "historical_token_grid": is_historical_grid,
        "source_prompt_sha256": hashlib.sha256(code.encode()).hexdigest(),
        "datasets": {},
    }
    for name, text, count in prompts:
        data["datasets"][name] = write_prompt(args, tokenizer, model, name, text, count)
    with (args.output_dir / "data.json").open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
        output.write("\n")
    print(json.dumps(data))


if __name__ == "__main__":
    main()
