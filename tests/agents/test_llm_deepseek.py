"""The DeepSeek provider's client, built against whichever openai SDK resolves."""

from __future__ import annotations

from theogony.agents.llm_deepseek import DeepSeekLLMProvider


def test_the_client_builds_with_the_sdks_own_timeout() -> None:
    # httpx2 2.17 (resolved with openai 3.61) refused the httpx.Timeout this
    # client was built with. The four values are the client's defaults only:
    # complete() sends its own timeout with every request.
    timeout = DeepSeekLLMProvider(api_key="sk-test")._client.timeout
    assert (timeout.connect, timeout.read, timeout.write, timeout.pool) == (60.0, 300.0, 60.0, 60.0)
