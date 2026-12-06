# TokenSage — Hybrid Token-Efficient Routing Agent

**AMD Developer Hackathon – Act II | Track 1: Hybrid Token-Efficient Routing Agent**
**Team: AMD Amazers | Pooja M — Sona College of Technology, Salem, Tamil Nadu**

TokenSage is an AI agent that scores every incoming query for complexity and
routes it to the cheapest capable model: simple queries are answered
on-device by a local small language model (designed for AMD Ryzen AI NPU
acceleration via ONNX Runtime), while genuinely complex queries escalate to
a full cloud LLM. Every decision is logged, and the routing threshold adapts
automatically from user feedback.

---

## How it works

```
User Query → Complexity Classifier → Router Decision Engine
                                         ├── Local Path  (simple)  → on-device SLM
                                         └── Cloud Path (complex)  → cloud LLM API
                                         → Response + Logging → Feedback loop
```

- **`classifier.py`** — scores each query 0.0–1.0 using length, keyword, and
  structural heuristics (dependency-free, instant).
- **`router.py`** — compares the score to an adaptive threshold and dispatches
  to `local_model.py` or `cloud_model.py`; auto-escalates if the local
  model's confidence is too low.
- **`local_model.py`** — the on-device inference path. Ships as a fast
  template/retrieval engine for the hackathon demo, with a clearly marked
  seam for swapping in real ONNX Runtime + AMD Ryzen AI NPU (Vitis AI
  Execution Provider) inference.
- **`cloud_model.py`** — calls a real cloud LLM (Anthropic or OpenAI) if
  `CLOUD_API_KEY` is set; otherwise runs in **mock mode** so the whole
  pipeline is demo-able with zero API keys.
- **`db.py`** — SQLite logging of every decision, feedback, and the current
  adaptive threshold.
- **`static/index.html`** — single-file chat + live dashboard UI (no build
  step required).

---

## Run locally (no Docker)

Requires Python 3.10+.

```bash
git clone <your-repo-url>
cd tokensage
pip install -r requirements.txt
python app.py
```

Open **http://localhost:8000**.

## Run with Docker (recommended for submission)

```bash
git clone <your-repo-url>
cd tokensage
cp .env.example .env      # optional — works fine with defaults / mock mode
docker-compose up --build
```

Open **http://localhost:8000**.

---

## Using a real cloud model (optional)

By default the cloud path runs in **mock mode** — no API key needed, and the
full routing logic is still fully demonstrable. To use a real model, set in
`.env`:

```
CLOUD_PROVIDER=anthropic        # or "openai"
CLOUD_API_KEY=sk-...
CLOUD_MODEL=claude-sonnet-4-6   # or e.g. gpt-4o-mini
```

## Using real AMD Ryzen AI NPU inference (optional, for local path)

`local_model.py` is written with a clear swap-in point. Replace its
`generate()` body with an ONNX Runtime session using the Vitis AI Execution
Provider once you have a quantized model (e.g. Phi-3-mini INT4) exported to
ONNX:

```python
import onnxruntime as ort
session = ort.InferenceSession(
    "phi-3-mini-int4.onnx",
    providers=["VitisAIExecutionProvider", "CPUExecutionProvider"],
)
```

No other file needs to change — the router, logging, and dashboard already
consume whatever `local_model.generate()` returns.

---

## API reference

| Endpoint            | Method | Body                                      | Returns                                  |
|----------------------|--------|--------------------------------------------|-------------------------------------------|
| `/api/chat`          | POST   | `{"query": "..."}`                        | routed answer + score, route, tokens, cost |
| `/api/feedback`      | POST   | `{"log_id": 1, "feedback": "good"\|"bad"}` | updated adaptive threshold                |
| `/api/stats`         | GET    | —                                          | dashboard aggregates + recent decisions   |
| `/api/health`        | GET    | —                                          | `{"status": "ok"}`                        |

---

## Project structure

```
tokensage/
├── app.py              # Flask app + API routes
├── router.py            # routing decision engine
├── classifier.py         # complexity scoring
├── local_model.py        # local/NPU inference path (swap-in point for ONNX+NPU)
├── cloud_model.py        # cloud LLM inference path (real or mock)
├── db.py                 # SQLite logging + adaptive threshold
├── static/index.html      # chat UI + live dashboard (single file, no build step)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## Hardware notes

The local inference path is designed to run on AMD Ryzen AI NPU-enabled
devices via the ONNX Runtime Vitis AI Execution Provider. The hosted/demo
version in this repo uses a lightweight simulated local model so the app
runs anywhere with zero model downloads; see "Using real AMD Ryzen AI NPU
inference" above for the production swap-in.

## Recent-query filtering

The dashboard's recent-decision list can be filtered by text. Entries are rendered with DOM text nodes, so query contents are treated as text rather than HTML.
