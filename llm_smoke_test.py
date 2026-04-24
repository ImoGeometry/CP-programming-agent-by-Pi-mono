from __future__ import annotations

import json

from tools.llm_client import LLMClient


def main() -> None:
    client = LLMClient.from_env()
    if client is None:
        raise SystemExit(
            "Missing API key. Please set OPENAI_API_KEY or DEEPSEEK_API_KEY before running this test."
        )

    response = client.chat_json(
        system_prompt="You are a connectivity test assistant. Return valid JSON only.",
        user_prompt='Return {"status":"ok","message":"llm connection works"}',
        temperature=0,
    )
    print(
        json.dumps(
            {
                "base_url": client.base_url,
                "model": client.model,
                "response": response,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
