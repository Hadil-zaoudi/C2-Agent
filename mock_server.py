from flask import Flask, request, jsonify
import uuid
from datetime import datetime

app = Flask(__name__)

# In-memory database
AGENTS = {}  # agent_id -> {"info": {...}, "status": "idle", "tasks": [], "results": []}

# ---- Agent registration ----
@app.route("/agent/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "invalid registration"}), 400

    agent_id = data.get("agentId") or str(uuid.uuid4())
    AGENTS[agent_id] = {
        "info": {
            "hostname": data.get("hostname", "unknown"),
            "os": data.get("os", "unknown"),
            "ip": data.get("agentIP", "unknown"),
        },
        "status": "registered",
        "tasks": [],
        "results": [],
        "last_seen": datetime.utcnow().isoformat()
    }

    print(f"[server] Agent registered: {agent_id} ({AGENTS[agent_id]['info']})")
    return jsonify({"status": "ok", "agentId": agent_id}), 200


# ---- Beacon (agent check-in) ----
@app.route("/beacon", methods=["POST"])
def beacon():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "invalid beacon"}), 400

    agent_id = data.get("agentId")
    if agent_id not in AGENTS:
        return jsonify({"error": "unknown agent"}), 404

    # Update agent status + last_seen
    AGENTS[agent_id]["status"] = data.get("status", "idle")
    AGENTS[agent_id]["last_seen"] = datetime.utcnow().isoformat()

    # Send back queued tasks
    tasks = AGENTS[agent_id]["tasks"]
    AGENTS[agent_id]["tasks"] = []  # clear queue after sending
    print(f"[server] Beacon from {agent_id}, sending tasks: {tasks}")
    return jsonify({"tasking": tasks}), 200


# ---- Result endpoint ----
@app.route("/result", methods=["POST"])
def result():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "invalid result"}), 400

    agent_id = data.get("agentId")
    if agent_id not in AGENTS:
        return jsonify({"error": "unknown agent"}), 404

    output = data.get("output", "")
    AGENTS[agent_id]["results"].append(output)

    print(f"[server] Results received from {agent_id}: {output[:100]}...")
    return jsonify({"status": "received"}), 200


# ---- CLI endpoints ----
@app.route("/agent/list", methods=["GET"])
def list_agents():
    return jsonify(AGENTS), 200


@app.route("/task", methods=["POST"])
def add_task():
    data = request.get_json(silent=True)
    agent_id = data.get("agent_id")
    cmd = data.get("command")

    if not agent_id or agent_id not in AGENTS:
        return jsonify({"error": "unknown agent"}), 404
    if not cmd:
        return jsonify({"error": "no command"}), 400

    AGENTS[agent_id]["tasks"].append(cmd)
    print(f"[server] Task queued for {agent_id}: {cmd}")
    return jsonify({"status": "queued", "command": cmd}), 200


@app.route("/task/<agent_id>", methods=["GET"])
def get_tasks(agent_id):
    if agent_id not in AGENTS:
        return jsonify({"error": "unknown agent"}), 404
    return jsonify(AGENTS[agent_id]["tasks"]), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
