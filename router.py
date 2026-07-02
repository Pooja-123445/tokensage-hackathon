"""
router.py — Router Decision Engine

Ties the classifier, local model, and cloud model together:
  1. Score the query
  2. Compare against the current adaptive threshold
  3. Dispatch to local or cloud
  4. Log the decision (tokens, latency, cost, tokens "saved" vs all-cloud baseline)
"""

import classifier
import local_model
import cloud_model
import db


def handle_query(query: str) -> dict:
    threshold = db.get_threshold()
    score = classifier.score(query)
    route = "local" if score < threshold else "cloud"

    if route == "local":
        result = local_model.generate(query)
        tokens_used = result["tokens_used"]
        estimated_cost_usd = tokens_used / 1000 * cloud_model.LOCAL_COST_PER_1K_TOKENS

        # Escalate automatically if local model isn't confident (zero-config fallback)
        if result.get("confidence", 1.0) < 0.4:
            cloud_result = cloud_model.generate(query)
            route = "cloud (auto-escalated)"
            tokens_used = cloud_result["tokens_used"]
            estimated_cost_usd = cloud_result["estimated_cost_usd"]
            result = cloud_result
    else:
        result = cloud_model.generate(query)
        tokens_used = result["tokens_used"]
        estimated_cost_usd = result["estimated_cost_usd"]

    # "Tokens saved" = what a hypothetical all-cloud baseline would have cost for this query,
    # minus what we actually spent. For local answers, we estimate the cloud-equivalent token cost.
    hypothetical_cloud_tokens = max(tokens_used, len(query.split()) * 4 + 40)
    tokens_saved = max(0, hypothetical_cloud_tokens - tokens_used) if "local" in route else 0

    log_id = db.log_decision(
        query=query,
        score=score,
        route=route,
        tokens_used=tokens_used,
        tokens_saved=tokens_saved,
        latency_ms=result["latency_ms"],
        estimated_cost_usd=estimated_cost_usd,
    )

    return {
        "log_id": log_id,
        "answer": result["text"],
        "route": route,
        "complexity_score": score,
        "threshold_used": threshold,
        "engine": result.get("engine", route),
        "tokens_used": tokens_used,
        "tokens_saved": tokens_saved,
        "latency_ms": result["latency_ms"],
        "estimated_cost_usd": round(estimated_cost_usd, 6),
    }
