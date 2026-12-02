"""The DeepSeek provider's client, built against whichever openai SDK resolves."""

from __future__ import annotations

from theogony.agents.llm_deepseek import DeepSeekLLMProvider


def test_the_client_keeps_its_per_phase_timeout() -> None:
    # openai 3.61 refused the httpx.Timeout this client was built with; a fix
    # that passed a single float instead would cut the 300 s read window that
    # long structured extraction calls need.
    timeout = DeepSeekLLMProvider(api_key="sk-test")._client.timeout
    assert (timeout.connect, timeout.read, timeout.write, timeout.pool) == (60.0, 300.0, 60.0, 60.0)
