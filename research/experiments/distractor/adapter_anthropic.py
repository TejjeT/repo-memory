"""Claude API adapter for ``collect.py`` (issue #43). One request per process.

    pip install anthropic
    ANTHROPIC_API_KEY=... python collect.py prepare OUT --cases CASES.jsonl \\
        --model claude-sonnet-5-6 --settings '{"effort": "medium", "max_tokens": 2048}' \\
        --worker-command '["/abs/python", "/abs/adapter_anthropic.py"]'

Model and settings come from the collector's frozen manifest, never from this
file. The credential is read from the environment by the SDK and is not echoed;
only request and response bodies are returned, not headers.

Automatic retries are off, so one case is at most one billed request. Refusal
fallbacks are deliberately not requested: they would answer with another model.
``temperature`` is not sent because Claude Sonnet 5.6 rejects it.
"""

from __future__ import annotations

import json
import sys

import anthropic

SETTINGS = {"effort", "max_tokens"}


def call(request: dict, client: anthropic.Anthropic) -> dict:
    settings = request["settings"]
    if set(settings) != SETTINGS:
        raise ValueError(f"settings must be exactly {sorted(SETTINGS)}")
    result = {
        "answer": None,
        "model": None,
        "usage": None,
        "stop_reason": None,
        "error": None,
        "provider_request": None,
        "provider_response": None,
        "client": f"anthropic-python {anthropic.__version__}",
    }
    try:
        raw = client.messages.with_raw_response.create(
            model=request["model"],
            max_tokens=settings["max_tokens"],
            output_config={"effort": settings["effort"]},
            messages=[{"role": "user", "content": request["prompt"]}],
        )
    except anthropic.APIStatusError as error:
        result["error"] = f"{type(error).__name__}: HTTP {error.status_code}"
        result["provider_request"] = error.request.content.decode()
        result["provider_response"] = error.response.text
        return result
    except anthropic.APIConnectionError as error:
        result["error"] = f"{type(error).__name__}: {error}"
        return result
    result["provider_request"] = raw.http_response.request.content.decode()
    result["provider_response"] = raw.http_response.text
    message = json.loads(result["provider_response"])
    result["model"] = message.get("model")
    result["usage"] = message.get("usage")
    result["stop_reason"] = message.get("stop_reason")
    if result["stop_reason"] == "end_turn":
        result["answer"] = "".join(
            block["text"] for block in message["content"] if block["type"] == "text"
        )
    return result


def main() -> None:
    json.dump(call(json.load(sys.stdin), anthropic.Anthropic(max_retries=0)), sys.stdout)


if __name__ == "__main__":
    main()
