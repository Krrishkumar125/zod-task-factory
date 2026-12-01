import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from taskfactory.authors import llm
from taskfactory.blueprint import load_blueprint

DRAFT = {
    "id": "demo-feature",
    "title": "Demo",
    "category": "c",
    "subsystem": "s",
    "difficulty": "easy",
    "public_api": ["z.demo"],
    "novelty_probes": ["demo\\("],
    "spec": "## Spec",
    "solution_patch": "--- a/x.ts\n+++ b/x.ts\n@@ -1 +1 @@\n-a\n+b\n",
    "tests": [{"dest": "packages/x/demo.test.ts", "content": "test"}],
}


def test_settings_require_environment(monkeypatch):
    monkeypatch.delenv("TF_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("TF_LLM_MODEL", raising=False)
    with pytest.raises(llm.LLMNotConfigured):
        llm.settings()


def test_parse_reply_accepts_fenced_json():
    reply = "Here it is:\n```json\n" + json.dumps(DRAFT) + "\n```"
    assert llm.parse_reply(reply)["id"] == "demo-feature"


def test_parse_reply_rejects_missing_keys():
    with pytest.raises(ValueError, match="solution_patch"):
        llm.parse_reply(json.dumps({k: v for k, v in DRAFT.items() if k != "solution_patch"}))


def test_draft_round_trip_through_a_local_endpoint(tmp_path, monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["messages"][0]["role"] == "user"
            reply = {"choices": [{"message": {"content": json.dumps(DRAFT)}}]}
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("TF_LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
        monkeypatch.setenv("TF_LLM_MODEL", "local-test")
        opp = {"id": "string-format:demo", "note": "n", "evidence": "e"}
        root = llm.draft_blueprint(opp, "context", "colinhacks/zod", "0" * 40, tmp_path)
    finally:
        server.shutdown()
    bp = load_blueprint(root)
    assert bp.source == "llm"
    assert bp.opportunity == "string-format:demo"
    assert bp.tests[0][1] == "packages/x/demo.test.ts"
