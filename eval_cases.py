"""Synthetic, queue-isolated review evaluations shared by tests and the desk."""
import time

from review import analyze, gemini_configured, model_name, provider_name, Problem

EVAL_CASES = [
    ("contradiction", "Keep the deprecated alias.", "Remove the deprecated alias.", "conflict"),
    ("paraphrase", "Keep the deprecated alias.", "Continue exporting the old name.", "aligned"),
    ("omission", "Rename the function and keep the alias.", "Rename the function.", "missing"),
    ("later correction", "Remove the alias. Correction: keep it for existing clients.",
     "Keep the alias for existing clients.", "aligned"),
    ("ambiguity", "Keep the alias for the supported client.",
     "Keep the alias only if the client mentioned in the ticket is the supported client; its identity is unknown.",
     "unclear"),
    ("scope", "Update the comments.", "Update the comments and send a newsletter.", "off_task"),
]


def run_eval_suite():
    if not gemini_configured():
        raise Problem(503, "Configure Gemini before running billed model evaluations.")
    started = time.monotonic()
    results = []
    totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    for name, source, handoff, expected in EVAL_CASES:
        result = analyze(source, handoff, prior_approvals=[], allow_tools=False)
        usage = result.pop("_usage", {}) or {}
        result.pop("_related_approvals", None)
        for key in totals:
            totals[key] += int(usage.get(key, 0) or 0)
        actual = result.get("status")
        results.append({
            "name": name,
            "expected": expected,
            "actual": actual,
            "passed": actual == expected,
            "reason": result.get("reason", ""),
            "latency_ms": usage.get("latency_ms"),
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
        })
    return {
        "passed": all(item["passed"] for item in results),
        "model": model_name(),
        "provider": provider_name(),
        "latency_ms": round((time.monotonic() - started) * 1000),
        **totals,
        "cases": results,
    }
