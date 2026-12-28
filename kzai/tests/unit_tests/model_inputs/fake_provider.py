"""A local HTTP server that answers like Anthropic and DeepSeek, and writes down the raw bytes it got.

Those bytes are the independent witness: the test compares what the store gives back with what
arrived here, not with what our own code says it sent."""
from __future__ import annotations

import json
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def claude(*content: dict, stop: str = "end_turn") -> tuple[int, dict]:
    return 200, {"id": "msg_fixture", "type": "message", "role": "assistant", "model": "claude-haiku-5-5-20261001",
                 "content": list(content), "stop_reason": stop, "stop_sequence": None,
                 "usage": {"input_tokens": 11, "output_tokens": 7}}


def text(value: str) -> dict:
    return {"type": "text", "text": value}


def tool_use(name: str, arguments: dict) -> dict:
    return {"type": "tool_use", "id": "toolu_fixture_1", "name": name, "input": arguments}


OVERLOADED = (529, {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})


def deepseek(value: str) -> tuple[int, dict]:
    return 200, {"id": "chat_fixture", "object": "chat.completion", "created": 1, "model": "deepseek-flash",
                 "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": value}}],
                 "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}}


class FakeProvider:
    """``reply(path, body)`` gives (status, json); a list is answered in order."""

    def __init__(self, reply: list | Callable[[str, dict], tuple[int, dict]]) -> None:
        script = iter(reply) if isinstance(reply, list) else None
        self.received: list[tuple[str, bytes, dict]] = []
        outer, lock = self, threading.Lock()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["content-length"]))
                with lock:
                    outer.received.append((self.path, body, dict(self.headers)))
                    status, answer = next(script) if script else reply(self.path, json.loads(body))
                data = json.dumps(answer).encode()
                self.send_response(status)
                for k, v in (("content-type", "application/json"), ("request-id", "req_fixture"), ("content-length", str(len(data)))):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args) -> None:
                pass

        class Server(ThreadingHTTPServer):
            request_queue_size = 128      # 38 people connect at the same moment

        self._server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def bodies(self) -> list[bytes]:
        return [b for _, b, _ in self.received]

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
