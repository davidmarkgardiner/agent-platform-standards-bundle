"""Rollout test of one secure agent, run in the cluster by the two Jobs in examples/golden/rollout-tests/.

ROLE=allowed   the approved caller completes a task with a fresh nonce over verified HTTPS, and then the same route refuses
               no token, a damaged token and a token for another audience, and does not answer plain HTTP.
ROLE=stranger  a real service account that is not an approved caller, holding a token for the right audience, gets 403.

Refusals are tested only after the route is known to be alive, and only an HTTP refusal from the gateway counts. A
timeout or a connection error is a failure, never a pass. Python standard library only; tokens are never printed.
"""

import json
import os
import secrets
import ssl
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call(url, token, text, ca, timeout=120):
    """(status, body). Raises on anything that is not an HTTP answer."""
    request_id = secrets.token_hex(16)
    body = {"jsonrpc": "2.0", "id": request_id, "method": "SendMessage", "params": {"message": {
        "role": "ROLE_USER", "messageId": request_id, "parts": [{"text": text}]}}}
    headers = {"Content-Type": "application/json", "A2A-Version": "1.0"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    opener = build_opener(NoRedirect(), ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=ca)))
    try:
        with opener.open(Request(url, json.dumps(body).encode(), headers), timeout=timeout) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, None


def completed(body, expected):
    """An HTTP 200 can carry a failed task, so the task state and the nonce both count."""
    if not isinstance(body, dict) or "error" in body:
        return False
    task = (body.get("result") or {}).get("task") or {}
    status = task.get("status") or {}
    if status.get("state") != "TASK_STATE_COMPLETED":
        return False
    results = (task.get("artifacts") or []) + [status.get("message") or {}]
    return any(expected in (part.get("text") or "") for result in results for part in result.get("parts") or [])


def damaged(token):
    head, body, signature = token.split(".")
    swap = "A" if signature[0] != "A" else "B"
    return ".".join((head, body, swap + signature[1:]))


def allowed(url, token, other, ca, wait):
    nonce = secrets.token_hex(16)
    prompt = f"Rollout test. Do not call any tool. Reply with this value in upper case and nothing else: {nonce}"
    deadline, done = time.monotonic() + wait, False
    while not done and time.monotonic() < deadline:
        try:
            status, body = call(url, token, prompt, ca)
            done = status == 200 and completed(body, nonce.upper())
            print(f"waiting: HTTP {status}", flush=True) if not done else None
        except (URLError, OSError, ValueError) as error:
            print("waiting:", type(error).__name__, flush=True)
        if not done:
            time.sleep(5)
    yield "approved caller completes a task over verified HTTPS", done, ""
    if not done:
        return
    yield ("refused: no token", *refusal(url, None, ca, {401}))
    yield ("refused: damaged token", *refusal(url, damaged(token), ca, {401}))
    # The agent route checks the audience in its authorization rule, so this refusal is a 403 there and a 401 elsewhere.
    yield ("refused: token for another audience", *refusal(url, other, ca, {401, 403}))
    parts = urlsplit(url)
    try:
        status, _ = call(urlunsplit(("http", *parts[1:])), token, "plain HTTP", ca, timeout=15)
        # A redirect or 4xx still means the bearer crossed the network in the clear, so only no answer passes.
        yield "plain HTTP gets no answer on the HTTPS port", status == 400, f"HTTP {status}"
    except (URLError, OSError, ValueError) as error:
        yield "plain HTTP gets no answer on the HTTPS port", True, type(error).__name__


def refusal(url, token, ca, codes):
    try:
        status, _ = call(url, token, "must be refused", ca)
    except (URLError, OSError, ValueError) as error:
        return False, f"no HTTP answer ({type(error).__name__}), so nothing is proven"
    return status in codes, f"HTTP {status}"


def stranger(url, token, ca, wait):
    deadline = time.monotonic() + wait
    alive, detail = False, ""
    while not alive and time.monotonic() < deadline:
        alive, detail = refusal(url, None, ca, {401})
        if not alive:
            time.sleep(5)
    yield "the route is alive (no token gets 401)", alive, detail
    if alive:
        yield ("a valid caller that is not approved gets 403", *refusal(url, token, ca, {403}))


def main():
    url, ca = os.environ["AGENT_URL"], os.environ["CA_FILE"]
    if urlsplit(url).scheme != "https":
        print("FAIL AGENT_URL must be https")
        return 1
    read = lambda name: Path("/var/run/rollout", name).read_text(encoding="utf-8").strip()  # noqa: E731
    wait = int(os.environ.get("WAIT_SECONDS", "300"))
    if os.environ["ROLE"] == "allowed":
        results = list(allowed(url, read("token"), read("other-audience"), ca, wait))
    elif os.environ["ROLE"] == "stranger":
        results = list(stranger(url, read("token"), ca, wait))
    else:
        print("FAIL ROLE must be allowed or stranger")
        return 1
    for name, passed, detail in results:
        print("PASS" if passed else "FAIL", name, detail, flush=True)
    expected = 5 if os.environ["ROLE"] == "allowed" else 2
    return 0 if len(results) == expected and all(passed for _, passed, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
