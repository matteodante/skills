#!/usr/bin/env python3
"""Minimal stdlib client for any local tunneled OpenAI-compatible Colab endpoint."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_BASE_URL = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:18100/v1")
DEFAULT_API_KEY = os.environ.get("OPENAI_API_KEY", "sk-local")
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL")


def fetch_models(base_url: str, api_key: str, timeout: float) -> list[str]:
    url = f"{base_url.rstrip('/')}/models"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Unhealthy HTTP {resp.status} from {url}")
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return [m["id"] for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]


def check_health(base_url: str, api_key: str, timeout: float) -> int:
    url = f"{base_url.rstrip('/')}/models"
    try:
        models = fetch_models(base_url, api_key, timeout)
        print(f"200 OK {url}")
        if models:
            print("Models:", ", ".join(models))
        return 0
    except urllib.error.URLError as exc:
        print(f"Endpoint unreachable at {url}: {exc.reason}", file=sys.stderr)
        return 1
    except (RuntimeError, json.JSONDecodeError) as exc:
        print(f"Health check failed for {url}: {exc}", file=sys.stderr)
        return 1


def send_prompt(
    base_url: str,
    api_key: str,
    model: str | None,
    prompt: str,
    system_prompt: str | None,
    max_tokens: int,
    temperature: float,
    timeout: float,
) -> int:
    resolved_model = model
    if not resolved_model:
        try:
            models = fetch_models(base_url, api_key, timeout=min(timeout, 10.0))
            if not models:
                print("No models returned by /v1/models; pass --model explicitly.", file=sys.stderr)
                return 1
            resolved_model = models[0]
        except Exception as exc:
            print(f"Could not auto-detect model from /v1/models: {exc}", file=sys.stderr)
            return 1

    url = f"{base_url.rstrip('/')}/chat/completions"
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": resolved_model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code} from {url}: {err_body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"Request failed for {url}: {exc.reason}", file=sys.stderr)
        return 1

    choices = data.get("choices") or []
    if not choices:
        print(json.dumps(data, indent=2))
        return 0
    message = choices[0].get("message") or {}
    print(message.get("content", ""))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check health or query a local tunneled Colab OpenAI-compatible server."
    )
    parser.add_argument("--health", action="store_true", help="Probe /v1/models and exit.")
    parser.add_argument("--prompt", help="Prompt text, or '-' to read from stdin.")
    parser.add_argument("--system", default=None, help="Optional system prompt.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Model ID (auto-detected if omitted).")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Base URL (default: {DEFAULT_BASE_URL}).")
    parser.add_argument("--api-key", default=DEFAULT_API_KEY, help="Bearer token (default: sk-local).")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Max completion tokens (default: 2048).")
    parser.add_argument("--temperature", type=float, default=0.7, help="Sampling temperature (default: 0.7).")
    parser.add_argument("--timeout", type=float, default=120.0, help="HTTP timeout in seconds (default: 120).")
    args = parser.parse_args()

    if args.health:
        return check_health(args.base_url, args.api_key, timeout=min(args.timeout, 10.0))

    if args.prompt is None:
        parser.error("Specify --health or --prompt.")

    prompt_text = sys.stdin.read() if args.prompt == "-" else args.prompt
    if not prompt_text.strip():
        parser.error("Prompt cannot be empty.")

    return send_prompt(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model,
        prompt=prompt_text,
        system_prompt=args.system,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        timeout=args.timeout,
    )


if __name__ == "__main__":
    raise SystemExit(main())
