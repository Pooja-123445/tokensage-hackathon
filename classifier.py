"""
classifier.py — Complexity Classifier for TokenSage

Scores an incoming query from 0.0 (trivial) to 1.0 (highly complex) using
cheap, dependency-free heuristics. This is intentionally lightweight so it
can run instantly on-device (the real-world equivalent of the "classifier"
stage that sits in front of the AMD Ryzen AI NPU inference path).

Swap-in point: replace `score()` internals with a small embedding-similarity
model (e.g. a distilled sentence-transformer exported to ONNX) if you want
semantic scoring instead of / in addition to these heuristics — the rest of
the pipeline (router, logging, feedback) does not need to change.
"""

import re

# Signals that suggest a query needs real reasoning / generation power
COMPLEX_KEYWORDS = [
    "explain why", "analyze", "compare", "design", "architecture", "optimize",
    "debug", "refactor", "write a", "generate a", "plan a", "strategy",
    "step by step", "pros and cons", "essay", "story", "code", "function",
    "algorithm", "prove", "derive", "summarize the following", "translate",
]

# Signals that suggest a query is trivial / lookup-style
SIMPLE_KEYWORDS = [
    "hi", "hello", "hey", "thanks", "thank you", "what is", "who is",
    "define", "meaning of", "what time", "how are you", "bye",
]

CODE_BLOCK_PATTERN = re.compile(r"```|def |class |import |SELECT |function\(")


def score(query: str) -> float:
    """Return a complexity score in [0.0, 1.0]. Higher = route to cloud."""
    if not query or not query.strip():
        return 0.0

    q = query.strip()
    q_lower = q.lower()
    word_count = len(q.split())

    s = 0.0

    # 1. Length signal (longer queries tend to need more reasoning)
    if word_count <= 6:
        s += 0.05
    elif word_count <= 15:
        s += 0.20
    elif word_count <= 40:
        s += 0.45
    else:
        s += 0.65

    # 2. Keyword signals
    if any(k in q_lower for k in COMPLEX_KEYWORDS):
        s += 0.30
    if any(q_lower.startswith(k) or k in q_lower for k in SIMPLE_KEYWORDS) and word_count <= 8:
        s -= 0.25

    # 3. Structural signals — code, multi-sentence, multi-question
    if CODE_BLOCK_PATTERN.search(q):
        s += 0.35
    sentence_count = len(re.findall(r"[.!?]+", q))
    if sentence_count >= 3:
        s += 0.15
    if q.count("?") >= 2:
        s += 0.10

    # 4. Numbers/constraints often imply planning or multi-step tasks
    if re.search(r"\b\d+\s*(day|week|month|step|item|budget|\$|₹)", q_lower):
        s += 0.15

    return max(0.0, min(1.0, round(s, 3)))


def explain(query: str, threshold: float) -> dict:
    """Return the score plus a short human-readable reason, for the dashboard."""
    sc = score(query)
    route = "cloud" if sc >= threshold else "local"
    reasons = []
    if len(query.split()) > 15:
        reasons.append("long query")
    if any(k in query.lower() for k in COMPLEX_KEYWORDS):
        reasons.append("complex-task keyword")
    if CODE_BLOCK_PATTERN.search(query):
        reasons.append("contains code")
    if not reasons:
        reasons.append("short / simple lookup pattern")
    return {"score": sc, "threshold": threshold, "route": route, "reasons": reasons}
