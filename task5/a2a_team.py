"""三角色 A2A 0.3.0 同步消息演示，使用本地样例证据。"""

import json
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen
from uuid import uuid4

SOURCE = {"id": "fixture-01", "finding": "样例组的任务完成率为 8/10。"}


def research(payload):
    return {"topic": payload["topic"], "evidence": [SOURCE]}


def write(payload):
    evidence = payload["research"]["evidence"][0]
    draft = {"text": evidence["finding"], "citations": [evidence["id"]]}
    if payload.get("review"):
        draft["limitations"] = "样本仅有10个任务，无法推断其他任务的表现。"
    return draft


def review(payload):
    draft = payload["draft"]
    issues = []
    if draft.get("citations") != [SOURCE["id"]] or draft.get("text") != SOURCE["finding"]:
        issues.append("核对证据及引用")
    if not draft.get("limitations"):
        issues.append("补充样本量与适用范围")
    return {"accept": not issues, "issues": issues}


def message(role, context_id, data):
    return {"kind": "message", "role": role, "messageId": str(uuid4()), "contextId": context_id,
            "parts": [{"kind": "data", "data": data}]}


@contextmanager
def serve(name, worker):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, payload, status=200):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/.well-known/agent-card.json":
                self.send_error(404)
                return
            self.reply({
                "name": name, "description": f"{name} role in the study team",
                "url": endpoint, "version": "1.0", "protocolVersion": "0.3.0",
                "preferredTransport": "JSONRPC", "capabilities": {},
                "defaultInputModes": ["application/json"],
                "defaultOutputModes": ["application/json"],
                "skills": [{"id": name, "name": name, "description": f"Execute {name}", "tags": [name]}],
            })

        def do_POST(self):
            if self.path != "/":
                self.send_error(404)
                return
            request_id = None
            response = {"jsonrpc": "2.0"}
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    raise ValueError("Invalid request size")
                request = json.loads(self.rfile.read(size))
                request_id = request.get("id")
                if request.get("method") != "message/send":
                    response["error"] = {"code": -32601, "message": "Method not found"}
                else:
                    msg = request["params"]["message"]
                    result = worker(msg["parts"][0]["data"])
                    response["result"] = message("agent", msg["contextId"], result)
            except (ValueError, AttributeError, KeyError, TypeError, IndexError):
                response["error"] = {"code": -32602, "message": "Invalid params"}
            self.reply({**response, "id": request_id})

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        endpoint = f"http://127.0.0.1:{server.server_port}/"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield endpoint
        finally:
            server.shutdown()
            thread.join()


def send(endpoint, context_id, data):
    with urlopen(endpoint + ".well-known/agent-card.json", timeout=5) as response:
        card = json.load(response)
    assert card["url"] == endpoint and card["protocolVersion"] == "0.3.0"
    req_id = str(uuid4())
    body = {"jsonrpc": "2.0", "id": req_id, "method": "message/send",
            "params": {"message": message("user", context_id, data)}}
    request = Request(endpoint, data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=5) as response:
        reply = json.load(response)
    if "error" in reply:
        raise RuntimeError(reply["error"])
    result = reply["result"]
    assert reply["id"] == req_id and result["contextId"] == context_id
    return result["parts"][0]["data"]


def demo():
    trace = str(uuid4())
    with ExitStack() as stack:
        researcher = stack.enter_context(serve("researcher", research))
        writer = stack.enter_context(serve("writer", write))
        reviewer = stack.enter_context(serve("reviewer", review))
        evidence = send(researcher, trace, {"topic": "样例组的任务完成率"})
        draft = send(writer, trace, {"research": evidence})
        decision = send(reviewer, trace, {"draft": draft})
        assert decision["accept"] is False
        print("第一轮 → " + "、".join(decision["issues"]))
        draft = send(writer, trace, {"research": evidence, "review": decision})
        decision = send(reviewer, trace, {"draft": draft})
        assert decision["accept"] is True
        print("第二轮 → 通过")
        print(json.dumps(draft, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    demo()
