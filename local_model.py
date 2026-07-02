"""
local_model.py — Local inference path (AMD Ryzen AI NPU integration point)

For the hackathon prototype this uses a fast, dependency-free
retrieval/template engine so the whole app runs anywhere with zero model
downloads. This module is the deliberate seam where real on-device
inference plugs in.

--- Swapping in real NPU inference ---
Replace `generate()` below with an ONNX Runtime session using the Vitis AI
Execution Provider, e.g.:

    import onnxruntime as ort
    session = ort.InferenceSession(
        "phi-3-mini-int4.onnx",
        providers=["VitisAIExecutionProvider", "CPUExecutionProvider"],
    )
    # tokenize -> session.run(...) -> decode -> return text

Everything else (classifier, router, logging, dashboard) is already wired
to work unmodified once `generate()` returns real model output instead of
the template response.
"""

import random
import time

GREETINGS = ["hi", "hello", "hey", "good morning", "good evening", "good afternoon"]

CANNED_ANSWERS = {
    "what is an api": "An API (Application Programming Interface) is a set of rules that lets two software systems talk to each other.",
    "what is an npu": "An NPU (Neural Processing Unit) is a dedicated chip for running AI model inference efficiently, separate from the CPU/GPU.",
    "what is onnx": "ONNX (Open Neural Network Exchange) is an open format for representing machine learning models so they can run across different runtimes and hardware.",
}


def _looks_like_greeting(q: str) -> bool:
    ql = q.lower().strip().rstrip("!.")
    return any(ql == g or ql.startswith(g + " ") for g in GREETINGS)


def generate(query: str) -> dict:
    """
    Simulated on-device SLM inference.
    Returns dict: { text, tokens_used, latency_ms, confidence }
    """
    start = time.perf_counter()
    q_lower = query.lower().strip().rstrip("?")

    if _looks_like_greeting(query):
        text = random.choice([
            "Hey! How can I help you today?",
            "Hello! What can I do for you?",
            "Hi there — what would you like to know?",
        ])
        confidence = 0.97
    elif q_lower in CANNED_ANSWERS:
        text = CANNED_ANSWERS[q_lower]
        confidence = 0.93
    elif "thank" in q_lower:
        text = "You're welcome!"
        confidence = 0.98
    elif len(query.split()) <= 8:
        text = (f"(Local model) Here's a quick answer to \"{query.strip()}\" — "
                f"for anything needing deeper reasoning, I'll escalate to the cloud model.")
        confidence = 0.55
    else:
        text = "(Local model) I can only handle short, simple queries confidently — this looks like it needs more depth."
        confidence = 0.25

    # simulate NPU-accelerated low latency (no network round trip)
    time.sleep(0.01)
    latency_ms = int((time.perf_counter() - start) * 1000) + random.randint(15, 40)
    tokens_used = max(4, len(text.split()))

    return {
        "text": text,
        "tokens_used": tokens_used,
        "latency_ms": latency_ms,
        "confidence": confidence,
        "engine": "local-npu-slm (simulated)",
    }
