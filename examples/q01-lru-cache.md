<!-- Output of a real run, 2026-12-16 03:01 -->
# Pipeline trace: RAG A, Standard Vector

Question: **What happens when functools.lru_cache is used with maxsize=None?**

## 1. Processing

```text
30 pages -> 5036 clean blocks -> 874 chunks
chunk tokens: min 57, mean 286.9, max 382
example, library/functools: 148 blocks {'heading': 2, 'text': 105, 'sig': 16, 'code': 25} -> 25 chunks
chunks sha256: 9785e5d9c6ab4bdad436a85090c086c6a6d03496f7885e191e7e15c2ba9c433f
```

## 2. Indexing

```text
embedding model: BAAI/bge-small-en-v1.5 @ aa8f8b06
index: faiss, 874 vectors x 384, inner product on normalised vectors (cosine)
index matches the corpus checksum: yes
```

## 3. Retrieval

```text
question embedding: 384 dimensions, length 1.0000, first values [-0.0484, -0.0237, -0.0272, 0.0296, -0.0152]
embed 49 ms, search 0.29 ms

rank, cosine similarity, chunk, sections
  1. 0.8541  library/functools#005                    functools.lru_cache
  2. 0.8467  library/functools#004                    functools.lru_cache
  3. 0.8334  library/functools#008                    functools.lru_cache
  4. 0.8170  library/functools#007                    functools.lru_cache
  5. 0.8108  library/functools#006                    functools.lru_cache
```

## 4. Prompt

~~~~text
--- system ---
You answer questions about Python using only the numbered context passages in the user's message.

Rules:
- Use only facts stated in the context. Do not use outside knowledge, even if you are sure of it.
- After each statement, cite the passage it came from, like [1] or [2][3].
- If the context does not contain the answer, reply with exactly this sentence and nothing else: The provided context does not contain enough information to answer this question.
- Be concise: one short paragraph, plus a short code example only if it helps.

--- user ---
Context passages:

[1] Source: https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
functools — Higher-order functions and operations on callable objects > functools.lru_cache

If maxsize is set to None, the LRU feature is disabled and the cache can grow without bound.

If typed is set to true, function arguments of different types will be cached separately. If typed is false, the implementation will usually regard them as equivalent calls and only cache a single result. (Some types such as str and int may be cached separately even when typed is false.)

Note, type specificity applies only to the function’s immediate arguments rather than their contents. The scalar arguments, Decimal(42) and Fraction(42) are treated as distinct calls with distinct results. In contrast, the tuple arguments ('answer', Decimal(42)) and ('answer', Fraction(42)) are treated as equivalent.

The wrapped function is instrumented with a cache_parameters() function that returns a new dict showing the values for maxsize and typed. This is for information purposes only. Mutating the values has no effect.

To help measure the effectiveness of the cache and tune the maxsize parameter, the wrapped function is instrumented with a cache_info() function that returns a named tuple showing hits, misses, maxsize and currsize.

The decorator also provides a cache_clear() function for clearing or invalidating the cache.

The original underlying function is accessible through the __wrapped__ attribute. This is useful for introspection, for bypassing the cache, or for rewrapping the function with a different cache.

The cache keeps references to the arguments and return values until they age out of the cache or until the cache is cleared.

[2] Source: https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
functools — Higher-order functions and operations on callable objects > functools.lru_cache

@functools.lru_cache(user_function)

@functools.lru_cache(maxsize=128, typed=False)

Decorator to wrap a function with a memoizing callable that saves up to the maxsize most recent calls. It can save time when an expensive or I/O bound function is periodically called with the same arguments.

The cache is threadsafe so that the wrapped function can be used in multiple threads. This means that the underlying data structure will remain coherent during concurrent updates.

It is possible for the wrapped function to be called more than once if another thread makes an additional call before the initial call has been completed and cached.

Since a dictionary is used to cache results, the positional and keyword arguments to the function must be hashable.

Distinct argument patterns may be considered to be distinct calls with separate cache entries. For example, f(a=1, b=2) and f(b=2, a=1) differ in their keyword argument order and may have two separate cache entries.

If user_function is specified, it must be a callable. This allows the lru_cache decorator to be applied directly to a user function, leaving the maxsize at its default value of 128:

```
@lru_cache
def count_vowels(sentence):
    return sum(sentence.count(vowel) for vowel in 'AEIOUaeiou')
```

If maxsize is set to None, the LRU feature is disabled and the cache can grow without bound.

[3] Source: https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
functools — Higher-order functions and operations on callable objects > functools.lru_cache

Example of efficiently computing Fibonacci numbers using a cache to implement a dynamic programming technique:

```
@lru_cache(maxsize=None)
def fib(n):
    if n < 2:
        return n
    return fib(n-1) + fib(n-2)

>>> [fib(n) for n in range(16)]
[0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610]

>>> fib.cache_info()
CacheInfo(hits=28, misses=16, maxsize=None, currsize=16)
```

Added in version 3.2.

Changed in version 3.3: Added the typed option.

Changed in version 3.8: Added the user_function option.

Changed in version 3.9: Added the function cache_parameters()

[4] Source: https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
functools — Higher-order functions and operations on callable objects > functools.lru_cache

Example of an LRU cache for static web content:

```
@lru_cache(maxsize=32)
def get_pep(num):
    'Retrieve text of a Python Enhancement Proposal'
    resource = f'https://peps.python.org/pep-{num:04d}'
    try:
        with urllib.request.urlopen(resource) as s:
            return s.read()
    except urllib.error.HTTPError:
        return 'Not Found'

>>> for n in 8, 290, 308, 320, 8, 218, 320, 279, 289, 320, 9991:
...     pep = get_pep(n)
...     print(n, len(pep))

>>> get_pep.cache_info()
CacheInfo(hits=3, misses=8, maxsize=32, currsize=8)
```

Example of efficiently computing Fibonacci numbers using a cache to implement a dynamic programming technique:

[5] Source: https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
functools — Higher-order functions and operations on callable objects > functools.lru_cache

The cache keeps references to the arguments and return values until they age out of the cache or until the cache is cleared.

If a method is cached, the self instance argument is included in the cache. See How do I cache method calls?

An LRU (least recently used) cache works best when the most recent calls are the best predictors of upcoming calls (for example, the most popular articles on a news server tend to change each day). The cache’s size limit assures that the cache does not grow without bound on long-running processes such as web servers.

In general, the LRU cache should only be used when you want to reuse previously computed values. Accordingly, it doesn’t make sense to cache functions with side-effects, functions that need to create distinct mutable objects on each call (such as generators and async functions), or impure functions such as time() or random().

Example of an LRU cache for static web content:

---
Question: What happens when functools.lru_cache is used with maxsize=None?

~~~~

## 5. Answer

~~~~text
When `maxsize=None` is passed to `functools.lru_cache`, the LRU eviction policy is turned off, so the cache no longer discards old entries and can grow without any size limit. [1][2]

Sources cited:
  [1] functools — Higher-order functions and operations on callable objects > functools.lru_cache
      https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
  [2] functools — Higher-order functions and operations on callable objects > functools.lru_cache
      https://docs.python.org/release/3.13.18/library/functools.html#functools.lru_cache
~~~~

```text
model openai/gpt-oss-120b, temperature 0, seed 42, reasoning effort low
latency 1.21 s, requests 1, tokens 1620 in / 84 out, finish: stop
requests left today: 99
```
