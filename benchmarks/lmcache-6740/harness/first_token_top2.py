"""Read vLLM raw first-token logits and compare one shared-KV serving run."""

import math
import re
from statistics import median

LANES = ("raw-a", "zstd", "aceapex", "raw-b")
DISPUTED = ("prefix-00014", "prefix-00079")
REQUEST_OPTIONS = {"logprobs": 2, "return_tokens_as_token_ids": True}
REQUEST_OPTIONS.update(min_tokens=0, repetition_penalty=1.0, presence_penalty=0.0,
                       frequency_penalty=0.0)
TOKEN_ID = re.compile(r"token_id:(\d+)")


def parse_top2(choice):
    """The OpenAI-shaped 'logprobs' field contains logits in raw_logits mode."""
    token_ids = choice["token_ids"]
    if len(token_ids) != 1 or type(token_ids[0]) is not int:
        raise ValueError("Expected exactly one generated token ID")
    first_token = token_ids[0]
    alternatives = choice["logprobs"]["top_logprobs"]
    if len(alternatives) != 1 or not isinstance(alternatives[0], dict):
        raise ValueError("Expected the alternatives for exactly one generated token")
    scores = {}
    for label, score in alternatives[0].items():
        match = TOKEN_ID.fullmatch(label)
        if match is None or type(score) not in (int, float) or not math.isfinite(score):
            raise ValueError("vLLM did not return token IDs with finite raw logits")
        token = int(match[1])
        if token in scores:
            raise ValueError("Duplicate numeric token ID in the top alternatives")
        scores[token] = score
    if len(scores) < 2 or first_token not in scores:
        raise ValueError("The sampled token and at least two alternatives must be present")
    ordered = sorted(scores.items(), key=lambda entry: (-entry[1], entry[0]))
    (first_id, first_score), (second_id, second_score) = ordered[:2]
    if scores[first_token] != first_score:
        raise ValueError("Greedy first token did not have a maximum raw logit")
    return {
        "first_token_id": first_token,
        "top_tokens": [{"token_id": first_id, "raw_logit": first_score},
                       {"token_id": second_id, "raw_logit": second_score}],
        "top1_top2_logit_gap": first_score - second_score,
    }


def compare_lanes(lanes, expected_ids):
    ids = list(expected_ids)
    if (not ids or len(ids) != len(set(ids)) or set(lanes) != set(LANES)
            or any(set(results) != set(ids) for results in lanes.values())):
        raise ValueError("The replay needs every unique original ID in every lane")
    rows = []
    for item in ids:
        observations = {lane: lanes[lane][item] for lane in LANES}
        tokens = {lane: val["first_token_id"] for lane, val in observations.items()}
        if tokens["raw-a"] != tokens["raw-b"]:
            status = "raw-control-drift"
        elif len(set(tokens.values())) == 1:
            status = "match"
        else:
            status = "compressed-output-mismatch"
        rows.append({"id": item, "status": status, "lanes": observations})

    def counts(lane):
        pairs = [(row["lanes"]["raw-a"], row["lanes"][lane]) for row in rows]
        gaps = [b["top1_top2_logit_gap"] for _, b in pairs]
        return {
            "first_token_matches_raw_a": sum(a["first_token_id"] == b["first_token_id"] for a, b in pairs),
            "top2_token_ids_match_raw_a": sum(
                [token["token_id"] for token in a["top_tokens"]] ==
                [token["token_id"] for token in b["top_tokens"]] for a, b in pairs
            ),
            "top2_raw_logits_exact_matches_raw_a": sum(a["top_tokens"] == b["top_tokens"] for a, b in pairs),
            "logit_gap_min": min(gaps),
            "logit_gap_median": median(gaps),
            "logit_gap_max": max(gaps),
            "logit_gap_max_abs_delta_vs_raw_a": max(
                abs(a["top1_top2_logit_gap"] - b["top1_top2_logit_gap"]) for a, b in pairs
            ),
        }

    statuses = {row["status"] for row in rows}
    verdict = ("FAIL" if "compressed-output-mismatch" in statuses else
               "INCONCLUSIVE" if "raw-control-drift" in statuses else "PASS")
    return {"status": verdict, "prompts": len(ids), "summary": {lane: counts(lane) for lane in LANES},
            "disputed_prefixes": [row for row in rows if row["id"] in DISPUTED], "rows": rows}
