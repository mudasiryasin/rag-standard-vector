import os
from types import SimpleNamespace

import groq
import httpx
import pytest

from rag_standard import llm
from rag_standard.config import load_config, read_key
from rag_standard.llm import GenerationError, GroqProvider, MissingKey, backoff, make_provider
from rag_standard.prompt import INSUFFICIENT, SYSTEM, build_messages, cited_numbers, is_insufficient

FAKE_KEY = "not-a-real-key-123"


# --- prompt ---

def test_prompt_contains_numbered_context_sources_and_question():
    chunks = [{"url": "https://e.org/a", "text": "Alpha text"}, {"url": "https://e.org/b", "text": "Beta text"}]
    system, user = build_messages("What is alpha?", chunks)
    assert system == {"role": "system", "content": SYSTEM}
    assert "[1] Source: https://e.org/a\nAlpha text" in user["content"]
    assert "[2] Source: https://e.org/b\nBeta text" in user["content"]
    assert user["content"].endswith("Question: What is alpha?")


def test_prompt_rules():
    assert "only facts stated in the context" in SYSTEM
    assert "cite" in SYSTEM and INSUFFICIENT in SYSTEM


@pytest.mark.parametrize("answer, expected", [
    ("A [2]. B [1][2].", [2, 1]), ("A [1, 3].", [1, 3]), ("A 【4】.", [4]), ("None.", []),
    ("Use `a[0]` as shown [2].\n```\nx[7]\n```", [2])])
def test_citations_are_read_but_code_is_ignored(answer, expected):
    assert cited_numbers(answer) == expected


def test_insufficient_answer_is_recognised():
    assert is_insufficient(INSUFFICIENT) and not is_insufficient("It caches results [1].")


# --- configuration and key ---

def test_generation_settings_are_fixed_in_config():
    g = load_config()["generation"]
    assert (g["provider"], g["model"], g["temperature"]) == ("groq", "openai/gpt-oss-120b", 0)


def test_unknown_provider_is_a_clear_error():
    cfg = load_config()
    cfg["generation"]["provider"] = "nope"
    with pytest.raises(GenerationError, match="Unknown provider 'nope'.*Available: groq"):
        make_provider(cfg, FAKE_KEY)


def test_provider_can_be_switched(monkeypatch):
    class Other:
        key_name = "OTHER_KEY"

        def __init__(self, gen, retry, key):
            self.key = key

    monkeypatch.setitem(llm.PROVIDERS, "other", Other)
    cfg = load_config()
    cfg["generation"]["provider"] = "other"
    assert isinstance(make_provider(cfg, FAKE_KEY), Other)


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(llm, "read_key", lambda name: None)
    with pytest.raises(MissingKey, match="GROQ_API_KEY is not set.*--retrieve-only"):
        make_provider(load_config())


def test_key_is_read_from_repo_then_parent(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    assert read_key("GROQ_API_KEY", [repo, tmp_path]) is None
    (tmp_path / ".env").write_text("GROQ_API_KEY=parent\n")
    assert read_key("GROQ_API_KEY", [repo, tmp_path]) == "parent"
    (repo / ".env").write_text("GROQ_API_KEY=repo\n")
    assert read_key("GROQ_API_KEY", [repo, tmp_path]) == "repo"


# --- Groq client, with a mocked SDK client ---

def api_error(cls, status, headers=None, message="refused"):
    request = httpx.Request("POST", "https://api.example.org")
    return cls(message, response=httpx.Response(status, headers=headers, request=request), body=None)


def rate_limit(headers=None):
    return api_error(groq.RateLimitError, 429, headers)


def success(text="Answer [1]."):
    reply = SimpleNamespace(
        model="openai/gpt-oss-120b", usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason="stop")])
    return SimpleNamespace(parse=lambda: reply, headers={"x-ratelimit-remaining-requests": "98", "date": "today"})


def provider(*outcomes):
    """A GroqProvider whose client returns or raises each outcome in turn. Waits are recorded, not slept."""
    queue, calls, waits = list(outcomes), [], []

    def create(**kwargs):
        calls.append(kwargs)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        with_raw_response=SimpleNamespace(create=create))))
    cfg = load_config()
    return GroqProvider(cfg["generation"], cfg["retry"], FAKE_KEY, client, waits.append), calls, waits


def test_success_sends_the_configured_settings():
    p, calls, waits = provider(success())
    r = p.generate([{"role": "user", "content": "hi"}])
    assert (r.text, r.requests, waits) == ("Answer [1].", 1, [])
    assert r.limits == {"x-ratelimit-remaining-requests": "98"}
    assert calls[0]["model"] == "openai/gpt-oss-120b" and calls[0]["temperature"] == 0 and calls[0]["seed"] == 42


def test_429_waits_for_retry_after_then_succeeds():
    p, calls, waits = provider(rate_limit({"retry-after": "7"}), success())
    r = p.generate([])
    assert waits == [7.0]
    assert r.requests == len(calls) == 2


def test_429_without_retry_after_backs_off_exponentially():
    p, _, waits = provider(rate_limit(), rate_limit({"retry-after": "soon"}), rate_limit(), success())
    p.generate([])
    for wait, full in zip(waits, (2, 4, 8), strict=True):
        assert full / 2 <= wait <= full


def test_backoff_is_capped():
    retry = load_config()["retry"]
    assert backoff(20, retry, rng=lambda: 1.0) == retry["cap_s"]
    assert backoff(20, retry, rng=lambda: 0.0) == retry["cap_s"] / 2


def test_429_gives_up_after_max_retries():
    p, calls, waits = provider(*[rate_limit({"retry-after": "1"})] * 6)
    with pytest.raises(GenerationError, match="still refused after 6 requests"):
        p.generate([])
    assert len(calls) == 6 and len(waits) == 5


def test_very_long_retry_after_stops_instead_of_waiting():
    p, calls, waits = provider(rate_limit({"retry-after": "864"}))
    with pytest.raises(GenerationError, match="wait 864 s"):
        p.generate([])
    assert len(calls) == 1 and waits == []


@pytest.mark.parametrize("error, message", [
    (api_error(groq.AuthenticationError, 401), "rejected the API key"),
    (api_error(groq.NotFoundError, 404), "was not found"),
    (api_error(groq.InternalServerError, 500), "HTTP 500"),
    (groq.APIConnectionError(request=httpx.Request("POST", "https://api.example.org")), "Could not reach Groq")])
def test_other_errors_are_clear_and_not_retried(error, message):
    p, calls, _ = provider(error)
    with pytest.raises(GenerationError, match=message):
        p.generate([])
    assert len(calls) == 1


def test_empty_answer_is_an_error():
    p, _, _ = provider(success(""))
    with pytest.raises(GenerationError, match="no answer text"):
        p.generate([])


def test_key_never_appears_in_errors_or_output(capsys):
    p, _, _ = provider(rate_limit({"retry-after": "1"}), api_error(groq.BadRequestError, 400, message=f"bad key {FAKE_KEY}"))
    with pytest.raises(GenerationError) as e:
        p.generate([])
    out = capsys.readouterr()
    assert FAKE_KEY not in str(e.value) + out.out + out.err
    assert "[REDACTED]" in str(e.value)


# --- real API ---

@pytest.mark.api
@pytest.mark.skipif(os.getenv("RUN_API_TESTS") != "1", reason="real Groq request; set RUN_API_TESTS=1 to run it")
def test_real_groq_request():
    chunks = [{"url": "https://e.org/sky", "text": "On planet Zog the sky is green."}]
    r = make_provider(load_config()).generate(build_messages("What colour is the sky on Zog?", chunks))
    assert "green" in r.text.lower() and cited_numbers(r.text) == [1]
