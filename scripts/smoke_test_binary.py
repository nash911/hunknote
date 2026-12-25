#!/usr/bin/env python3
"""Smoke test a built hunknote binary before it is released.

Usage:
    python scripts/smoke_test_binary.py dist/hunknote

``hunknote --version`` works even when the binary cannot load litellm, so this
runs the real binary end to end: it must read a staged diff, send a request and
print the generated commit message. The LLM API is replaced by a local server
and git by a stand-in with fixed output, so no API key, network access or git
repository is needed. Only the standard library is used.
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TITLE = "Smoke test commit title"
DIFF_MARKER = "smoke_test_marker"
TIMEOUT_SECONDS = 120  # the first launch of a one-file binary can be slow

# provider -> (model, API key variable, base URL variable, base URL suffix)
PROVIDERS = {
    "openai": ("gpt-6-luna", "OPENAI_API_KEY", "OPENAI_BASE_URL", "/v1"),
    "anthropic": ("claude-haiku-5-5", "ANTHROPIC_API_KEY", "ANTHROPIC_API_BASE", ""),
}

FAKE_GIT = f"""#!/bin/sh
case "$*" in
    "rev-parse --show-toplevel") pwd ;;
    "status "*) printf '## main\\nM  calc.py\\n' ;;
    "diff --staged --name-only"*) echo "calc.py" ;;
    "diff --staged"*) printf '%s\\n' \\
        "diff --git a/calc.py b/calc.py" "--- a/calc.py" "+++ b/calc.py" \\
        "@@ -1 +1,2 @@" " x = 1" "+{DIFF_MARKER} = 2" ;;
    "branch --show-current") echo "main" ;;
    "log "*) echo "Initial commit" ;;
esac
"""


class StubAPI(BaseHTTPRequestHandler):
    """Answers OpenAI and Anthropic requests with a fixed commit message."""

    requests: list[tuple[str, str]] = []

    def do_POST(self) -> None:
        """Record the request and return a minimal valid response."""
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self.requests.append((self.path, body))
        model = json.loads(body)["model"]
        text = json.dumps({"title": TITLE, "body_bullets": ["Add a value"]})
        if self.path.endswith("/messages"):
            reply = {
                "id": "msg_1", "type": "message", "role": "assistant", "model": model,
                "content": [{"type": "text", "text": text}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }
        else:
            reply = {
                "id": "chatcmpl-1", "object": "chat.completion", "created": 0,
                "model": model,
                "choices": [{
                    "index": 0, "finish_reason": "stop",
                    "message": {"role": "assistant", "content": text},
                }],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
        payload = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args: object) -> None:
        """Silence per-request logging."""


def check_provider(binary: Path, provider: str, server_url: str) -> str | None:
    """Generate a commit message with the binary.

    Args:
        binary: Path to the hunknote binary.
        provider: Key into PROVIDERS.
        server_url: Address of the stub API.

    Returns:
        None on success, otherwise a description of the failure.
    """
    model, key_var, url_var, suffix = PROVIDERS[provider]
    StubAPI.requests.clear()

    with tempfile.TemporaryDirectory() as tmp:
        home, repo, bin_dir = (Path(tmp) / name for name in ("home", "repo", "bin"))
        for directory in (home / ".hunknote", repo, bin_dir):
            directory.mkdir(parents=True)
        (home / ".hunknote" / "config.yaml").write_text(
            f"provider: {provider}\nmodel: {model}\n"
        )
        fake_git = bin_dir / "git"
        fake_git.write_text(FAKE_GIT)
        fake_git.chmod(0o755)

        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
            "NO_PROXY": "127.0.0.1",
            key_var: "dummy-key",
            url_var: server_url + suffix,
        }
        try:
            result = subprocess.run(
                [str(binary)], cwd=repo, env=env, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return f"timed out after {TIMEOUT_SECONDS}s"

    output = f"{result.stdout}\n{result.stderr}".strip()[-3000:]
    if result.returncode != 0:
        return f"exit code {result.returncode}\n{output}"
    if not any(DIFF_MARKER in body for _, body in StubAPI.requests):
        return f"no request containing the staged diff was sent\n{output}"
    if TITLE not in result.stdout:
        return f"the generated message was not printed\n{output}"
    return None


def main() -> int:
    """Run the smoke test and return the process exit code."""
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path-to-binary>", file=sys.stderr)
        return 2
    binary = Path(sys.argv[1]).resolve()

    server = ThreadingHTTPServer(("127.0.0.1", 0), StubAPI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server_url = f"http://127.0.0.1:{server.server_port}"

    failed = False
    for provider in PROVIDERS:
        error = check_provider(binary, provider, server_url)
        failed = failed or error is not None
        print(f"{provider}: {'ok' if error is None else 'FAILED: ' + error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
