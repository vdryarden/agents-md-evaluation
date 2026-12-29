"""Keep a Claude subscription token under a share of its usage limits.

    python -m agents_md_bench.usage_guard check --max 85
    python -m agents_md_bench.usage_guard watch --max 85 --every 120 -- python -m agents_md_bench.matrix ...

Reads the token from CLAUDE_CODE_OAUTH_TOKEN and asks the endpoint behind Claude
Code's /usage screen (api.anthropic.com/api/oauth/usage) how much of each window
(5-hour, weekly, per-model weekly) is used. Tokens from `claude setup-token` may
not be allowed to read it; then a 1-token request is sent instead and its
anthropic-ratelimit-unified-*-utilization reply headers are read. That endpoint is not publicly
documented and its shape has changed, so every number labelled utilization or
percent anywhere in the reply is read, and the highest one counts.

check  exits 0 when every window is below --max, 2 when one is at or above it,
       and 3 when usage can't be read (the guard fails closed).
watch  runs the command after --, checks usage every --every seconds, and stops
       the command (SIGINT, then SIGTERM, then SIGKILL) as soon as a window
       reaches --max or usage can't be read twice in a row. A trial that is
       already running when the cap is hit still finishes its current request,
       so leave some room below the real limit.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
MESSAGES_URL = "https://api.anthropic.com/v1/messages"
PROBE_MODEL = os.environ.get("USAGE_GUARD_PROBE_MODEL", "claude-haiku-5-5")
HEADER_PREFIX = "anthropic-ratelimit-unified-"
KEYS = ("utilization", "percent", "used_percent", "percentage")


def fetch_usage(token: str, timeout: float = 20) -> dict:
    req = urllib.request.Request(
        USAGE_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": "agents-md-bench-usage-guard",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def probe_headers(token: str, timeout: float = 30) -> dict[str, float]:
    """Fallback: a 1-token request, then the unified rate-limit headers on its reply.

    Those headers (anthropic-ratelimit-unified-5h-utilization, -7d-utilization, ...)
    carry utilization as a fraction, so they are turned into percent here.
    """
    body = json.dumps({
        "model": PROBE_MODEL,
        "max_tokens": 1,
        "system": "You are Claude Code, Anthropic's official CLI for Claude.",
        "messages": [{"role": "user", "content": "hi"}],
    }).encode()
    req = urllib.request.Request(
        MESSAGES_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-version": "2023-06-01",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": "agents-md-bench-usage-guard",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            headers = resp.headers
    except urllib.error.HTTPError as e:
        headers = e.headers  # a 429 still says which window is full
        if e.code != 429:
            raise
    found: dict[str, float] = {}
    for name, value in headers.items():
        name = name.lower()
        if name.startswith(HEADER_PREFIX) and name.endswith("-utilization"):
            try:
                found["header:" + name[len(HEADER_PREFIX):-len("-utilization")]] = float(value) * 100
            except ValueError:
                pass
    if os.environ.get("USAGE_GUARD_RAW"):
        shown = {k: v for k, v in headers.items() if k.lower().startswith("anthropic-ratelimit")}
        print("usage-guard rate-limit headers: " + json.dumps(shown), flush=True)
    return found


def token_kind(token: str) -> str:
    for prefix, kind in (("sk-ant-oat", "subscription (OAuth) token"), ("sk-ant-api", "API key")):
        if token.startswith(prefix):
            return kind
    return "unrecognised token format"


def windows(data: object, path: str = "") -> dict[str, float]:
    """Every utilization-like number in the reply, keyed by where it was found."""
    found: dict[str, float] = {}
    if isinstance(data, dict):
        label = data.get("kind") or data.get("name") or data.get("type")
        for key, value in data.items():
            if key in KEYS and isinstance(value, (int, float)) and not isinstance(value, bool):
                found[f"{path}{'/' + str(label) if label else ''}" or key] = float(value)
            else:
                found.update(windows(value, f"{path}/{key}" if path else key))
    elif isinstance(data, list):
        for i, item in enumerate(data):
            found.update(windows(item, f"{path}[{i}]"))
    return found


def read(token: str) -> tuple[float | None, dict[str, float], str]:
    try:
        data = fetch_usage(token)
    except Exception as e:  # HTTP error, network, JSON
        err = f"usage endpoint: {describe(e)}"
        try:
            found = probe_headers(token)
        except Exception as e2:
            return None, {}, f"{err}; probe request: {describe(e2)}"
        if not found:
            return None, {}, f"{err}; probe reply had no {HEADER_PREFIX}*-utilization headers"
        return max(found.values()), found, ""
    if os.environ.get("USAGE_GUARD_RAW"):
        print("usage-guard raw reply: " + json.dumps(data)[:2000], flush=True)
    found = windows(data)
    if not found:
        return None, {}, "no utilization fields in reply: " + json.dumps(data)[:500]
    return max(found.values()), found, ""


def describe(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode(errors="replace")[:300]
        except Exception:
            body = ""
        return f"HTTP {e.code} {body}".strip()
    return f"{type(e).__name__}: {e}"


def report(found: dict[str, float]) -> str:
    return ", ".join(f"{k}={v:.0f}%" for k, v in sorted(found.items()))


def summary(line: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write(line + "\n")


def cmd_check(args: argparse.Namespace, token: str) -> int:
    top, found, err = read(token)
    if top is None:
        print(f"usage-guard: can't read usage ({err}); refusing to start", file=sys.stderr)
        summary(f"Usage guard: couldn't read usage ({err}).")
        return 3
    print(f"usage-guard: highest window {top:.0f}% (cap {args.max:.0f}%): {report(found)}")
    summary(f"Usage guard: highest window **{top:.0f}%** of cap {args.max:.0f}% ({report(found)}).")
    if top >= args.max:
        print("usage-guard: at or above the cap", file=sys.stderr)
        return 2
    return 0


def stop(proc: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGINT, 60), (signal.SIGTERM, 30), (signal.SIGKILL, 10)):
        if proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            continue


def cmd_watch(args: argparse.Namespace, token: str) -> int:
    command = [c for c in args.command if c != "--"] if args.command[:1] == ["--"] else args.command
    if not command:
        sys.exit("usage-guard watch: give a command after --")
    rc = cmd_check(args, token)
    if rc:
        return rc
    proc = subprocess.Popen(command, start_new_session=True)
    failures = 0
    while True:
        try:
            proc.wait(timeout=args.every)
            return proc.returncode
        except subprocess.TimeoutExpired:
            pass
        top, found, err = read(token)
        if top is None:
            failures += 1
            print(f"usage-guard: can't read usage ({err}), {failures} in a row", file=sys.stderr)
            if failures < 2:
                continue
            reason = f"usage unreadable twice ({err})"
        else:
            failures = 0
            print(f"usage-guard: highest window {top:.0f}%: {report(found)}", flush=True)
            if top < args.max:
                continue
            reason = f"usage reached {top:.0f}% (cap {args.max:.0f}%)"
        print(f"usage-guard: {reason}; stopping the run", file=sys.stderr)
        summary(f"Usage guard stopped the run: {reason}.")
        stop(proc)
        return 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "watch"):
        p = sub.add_parser(name)
        p.add_argument("--max", type=float, default=85.0, help="cap, percent of each window (default 85)")
        if name == "watch":
            p.add_argument("--every", type=float, default=120.0, help="seconds between checks")
            p.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    token = (os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or "").strip()
    if not token:
        sys.exit("usage-guard: CLAUDE_CODE_OAUTH_TOKEN is not set")
    print(f"usage-guard: secret looks like a {token_kind(token)}", flush=True)
    sys.exit(cmd_check(args, token) if args.cmd == "check" else cmd_watch(args, token))


if __name__ == "__main__":
    main()
