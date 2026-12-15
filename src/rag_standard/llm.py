"""Answer generation behind a small provider interface. Add a provider by registering it in PROVIDERS."""
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from .config import read_key


class GenerationError(RuntimeError):
    """A clear message for the user that never contains the API key."""


class MissingKey(GenerationError):
    pass


@dataclass
class Generation:
    text: str
    model: str
    latency_s: float  # the successful request only, without waiting time
    requests: int     # HTTP requests made, including retries
    usage: dict = field(default_factory=dict)
    limits: dict = field(default_factory=dict)


class Provider(Protocol):
    def generate(self, messages: list[dict]) -> Generation: ...


def backoff(attempt: int, retry: dict, rng: Callable[[], float] = random.random) -> float:
    """Exponential wait with jitter: between half and all of min(cap, base * 2^attempt)."""
    return min(retry["cap_s"], retry["base_s"] * 2 ** attempt) * (0.5 + rng() / 2)


def retry_after(headers) -> float | None:
    try:
        return max(0.0, float(headers.get("retry-after")))
    except (TypeError, ValueError):
        return None


class GroqProvider:
    key_name = "GROQ_API_KEY"

    def __init__(self, gen: dict, retry: dict, key: str | None, client=None, sleep=time.sleep):
        if not key:
            raise MissingKey(f"{self.key_name} is not set. Copy .env.example to .env and add your key, "
                             "or use --retrieve-only.")
        import groq
        self.groq, self.gen, self.retry, self._key, self.sleep = groq, gen, retry, key, sleep
        # The SDK's own retries are off, so that every request is counted and waits follow our rules.
        self.client = client or groq.Groq(api_key=key, max_retries=0, timeout=gen["timeout_s"])

    def _clean(self, error: Exception) -> str:
        return str(getattr(error, "message", error)).replace(self._key, "[REDACTED]")

    def generate(self, messages: list[dict]) -> Generation:
        g, attempt = self.gen, 0
        while True:
            start = time.perf_counter()
            try:
                raw = self.client.chat.completions.with_raw_response.create(
                    model=g["model"], messages=messages, temperature=g["temperature"], seed=g["seed"],
                    reasoning_effort=g["reasoning_effort"], max_completion_tokens=g["max_completion_tokens"])
                break
            except self.groq.RateLimitError as e:
                asked = retry_after(e.response.headers)
                if attempt >= self.retry["max_retries"]:
                    raise GenerationError(
                        f"Groq rate limit: still refused after {attempt + 1} requests. {self._clean(e)}") from None
                if asked is not None and asked > self.retry["max_retry_after_s"]:
                    raise GenerationError(
                        f"Groq rate limit: the server asks to wait {asked:.0f} s. Try again later. {self._clean(e)}") from None
                wait = asked if asked is not None else backoff(attempt, self.retry)
                print(f"Rate limited (429). Waiting {wait:.1f} s, then retrying.")
                self.sleep(wait)
                attempt += 1
            except self.groq.AuthenticationError:
                raise GenerationError(f"Groq rejected the API key (401). Check {self.key_name} in .env.") from None
            except self.groq.NotFoundError as e:
                raise GenerationError(f"Groq model '{g['model']}' was not found (404). {self._clean(e)}") from None
            except self.groq.APIStatusError as e:
                raise GenerationError(f"Groq returned HTTP {e.status_code}. {self._clean(e)}") from None
            except self.groq.APIConnectionError as e:
                raise GenerationError(f"Could not reach Groq. {self._clean(e)}") from None
        latency, reply = time.perf_counter() - start, raw.parse()
        choice = reply.choices[0]
        text = (choice.message.content or "").strip()
        if not text:
            raise GenerationError(f"Groq returned no answer text (finish reason: {choice.finish_reason}).")
        usage = {"prompt_tokens": reply.usage.prompt_tokens, "completion_tokens": reply.usage.completion_tokens,
                 "finish_reason": choice.finish_reason}
        limits = {k.lower(): v for k, v in raw.headers.items() if k.lower().startswith("x-ratelimit")}
        return Generation(text, reply.model, latency, attempt + 1, usage, limits)


PROVIDERS = {"groq": GroqProvider}


def make_provider(cfg: dict, key: str | None = None) -> Provider:
    name = cfg["generation"]["provider"]
    if name not in PROVIDERS:
        raise GenerationError(f"Unknown provider '{name}' in config.toml. Available: {', '.join(PROVIDERS)}.")
    cls = PROVIDERS[name]
    return cls(cfg["generation"], cfg["retry"], key or read_key(cls.key_name))
