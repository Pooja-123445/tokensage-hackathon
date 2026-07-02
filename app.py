"""
app.py — TokenSage Flask application

Endpoints:
  POST /api/chat       { "query": "..." }         -> routed answer + routing metadata
  POST /api/feedback    { "log_id": 1, "feedback": "good"|"bad" } -> adapts threshold
  GET  /api/stats                                  -> dashboard aggregates
  GET  /                                           -> dashboard/chat UI (static/index.html)

Run:
  python app.py
  # then open http://localhost:8000
"""

from flask import Flask, request, jsonify, send_from_directory
import os

import db
import router

app = Flask(__name__, static_folder="static", static_url_path="")

db.init_db()


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or "").strip()
    if not query:
        return jsonify({"error": "query is required"}), 400
    if len(query) > 4000:
        return jsonify({"error": "query too long (max 4000 chars)"}), 400

    result = router.handle_query(query)
    return jsonify(result)


@app.route("/api/feedback", methods=["POST"])
def feedback():
    payload = request.get_json(silent=True) or {}
    log_id = payload.get("log_id")
    fb = payload.get("feedback")
    if log_id is None or fb not in ("good", "bad"):
        return jsonify({"error": "log_id and feedback ('good'|'bad') are required"}), 400

    db.record_feedback(int(log_id), fb)
    return jsonify({"ok": True, "new_threshold": db.get_threshold()})


@app.route("/api/stats", methods=["GET"])
def stats():
    return jsonify(db.get_stats())


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("DEBUG", "false").lower() == "true")
