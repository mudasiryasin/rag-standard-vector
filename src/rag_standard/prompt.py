"""Build the prompt, and read citations back out of the answer."""
import re

INSUFFICIENT = "The provided context does not contain enough information to answer this question."

SYSTEM = f"""You answer questions about Python using only the numbered context passages in the user's message.

Rules:
- Use only facts stated in the context. Do not use outside knowledge, even if you are sure of it.
- After each statement, cite the passage it came from, like [1] or [2][3].
- If the context does not contain the answer, reply with exactly this sentence and nothing else: {INSUFFICIENT}
- Be concise: one short paragraph, plus a short code example only if it helps."""


def build_messages(question: str, chunks: list[dict]) -> list[dict]:
    passages = "\n\n".join(f"[{i}] Source: {c['url']}\n{c['text']}" for i, c in enumerate(chunks, 1))
    user = f"Context passages:\n\n{passages}\n\n---\nQuestion: {question}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def cited_numbers(answer: str) -> list[int]:
    """Numbers cited as [1], [1, 2] or 【1】, in order of first use. Code is ignored, so a[0] is not a citation."""
    prose = re.sub(r"```.*?```|`[^`]*`", " ", answer, flags=re.DOTALL)
    found = re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]|【(\d+)[^】]*】", prose)
    numbers = [int(n) for plain, wide in found for n in (plain or wide).split(",")]
    return list(dict.fromkeys(numbers))


def is_insufficient(answer: str) -> bool:
    return INSUFFICIENT.rstrip(".").lower() in answer.lower()
