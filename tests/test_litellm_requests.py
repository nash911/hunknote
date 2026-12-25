"""Build real litellm requests for every listed model against a local stub.

The other provider tests mock ``litellm.completion``, so they cannot notice
litellm itself refusing a parameter for a model. These tests run the real
function and only replace the remote API. No external network access is needed.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import litellm
import pytest

from hunknote.config import AVAILABLE_MODELS
from hunknote.llm.base import LLMError
from hunknote.llm.litellm_provider import LiteLLMProvider, _supports_temperature

ALL_MODELS = [
    pytest.param(provider, model, id=f"{provider.value}:{model}")
    for provider, models in AVAILABLE_MODELS.items()
    for model in models
]


@pytest.fixture(scope="module")
def stub_api():
    """Run a local HTTP server that records request bodies and returns 400."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, json.loads(body)))
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error": {"message": "stub"}}')

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", requests
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("method", ["generate", "generate_raw"])
@pytest.mark.parametrize("provider,model", ALL_MODELS)
def test_request_is_sent(provider, model, method, stub_api, monkeypatch):
    """litellm accepts our parameters and sends a request for the model."""
    url, requests = stub_api
    requests.clear()
    real_completion = litellm.completion

    def local_completion(**kwargs):
        return real_completion(**kwargs, api_base=url, num_retries=0, max_retries=0)

    monkeypatch.setattr(litellm, "completion", local_completion)
    monkeypatch.setattr(LiteLLMProvider, "get_api_key", lambda self: "dummy")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")  # restored after the test
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")

    llm = LiteLLMProvider(provider, model)
    args = ("context",) if method == "generate" else ("system", "user")
    with pytest.raises(LLMError) as exc_info:  # the stub always returns 400
        getattr(llm, method)(*args)

    assert requests, f"request was never sent: {exc_info.value}"
    path, body = requests[0]
    assert model in path or body.get("model") == model
    if not _supports_temperature(model):
        assert "temperature" not in body
