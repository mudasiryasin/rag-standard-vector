# Sources

All 30 documents are pages of the official **Python 3.13.18** documentation, fetched on 2026-12-16 from the frozen release copy at <https://docs.python.org/release/3.13.18/>.

**Copyright:** Copyright © 2001-2024 Python Software Foundation; All Rights Reserved (wording from the licence).

**Licence:** Python Software Foundation License Version 2. Code examples are also available under the Zero-Clause BSD licence. The full text is in `LICENSE-PYTHON-DOCS.txt`, copied from <https://docs.python.org/release/3.13.18/license.html>.

**Changes made:** navigation, scripts, styling, heading link marks and images were removed. The remaining text was converted to plain text blocks and split into chunks. The wording was not changed. Two images were dropped: one each in the Logging HOWTO and `pathlib`.

This project is not affiliated with or endorsed by the Python Software Foundation.

| # | Page | Title | Version | URL |
|---|---|---|---|---|
| 1 | `tutorial/interpreter` | 2. Using the Python Interpreter | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/interpreter.html> |
| 2 | `tutorial/introduction` | 3. An Informal Introduction to Python | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/introduction.html> |
| 3 | `tutorial/controlflow` | 4. More Control Flow Tools | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/controlflow.html> |
| 4 | `tutorial/datastructures` | 5. Data Structures | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/datastructures.html> |
| 5 | `tutorial/modules` | 6. Modules | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/modules.html> |
| 6 | `tutorial/inputoutput` | 7. Input and Output | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/inputoutput.html> |
| 7 | `tutorial/errors` | 8. Errors and Exceptions | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/errors.html> |
| 8 | `tutorial/classes` | 9. Classes | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/classes.html> |
| 9 | `tutorial/stdlib` | 10. Brief tour of the standard library | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/stdlib.html> |
| 10 | `tutorial/stdlib2` | 11. Brief tour of the standard library — part II | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/stdlib2.html> |
| 11 | `tutorial/venv` | 12. Virtual Environments and Packages | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/venv.html> |
| 12 | `tutorial/floatingpoint` | 15. Floating-Point Arithmetic: Issues and Limitations | 3.13.18 | <https://docs.python.org/release/3.13.18/tutorial/floatingpoint.html> |
| 13 | `howto/argparse` | Argparse Tutorial | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/argparse.html> |
| 14 | `howto/descriptor` | Descriptor Guide | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/descriptor.html> |
| 15 | `howto/enum` | Enum HOWTO | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/enum.html> |
| 16 | `howto/functional` | Functional Programming HOWTO | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/functional.html> |
| 17 | `howto/logging` | Logging HOWTO | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/logging.html> |
| 18 | `howto/regex` | Regular expression HOWTO | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/regex.html> |
| 19 | `howto/sorting` | Sorting Techniques | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/sorting.html> |
| 20 | `howto/unicode` | Unicode HOWTO | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/unicode.html> |
| 21 | `howto/a-conceptual-overview-of-asyncio` | A Conceptual Overview of asyncio | 3.13.18 | <https://docs.python.org/release/3.13.18/howto/a-conceptual-overview-of-asyncio.html> |
| 22 | `library/json` | json — JSON encoder and decoder | 3.13.18 | <https://docs.python.org/release/3.13.18/library/json.html> |
| 23 | `library/csv` | csv — CSV File Reading and Writing | 3.13.18 | <https://docs.python.org/release/3.13.18/library/csv.html> |
| 24 | `library/pathlib` | pathlib — Object-oriented filesystem paths | 3.13.18 | <https://docs.python.org/release/3.13.18/library/pathlib.html> |
| 25 | `library/contextlib` | contextlib — Utilities for with-statement contexts | 3.13.18 | <https://docs.python.org/release/3.13.18/library/contextlib.html> |
| 26 | `library/dataclasses` | dataclasses — Data Classes | 3.13.18 | <https://docs.python.org/release/3.13.18/library/dataclasses.html> |
| 27 | `library/functools` | functools — Higher-order functions and operations on callable objects | 3.13.18 | <https://docs.python.org/release/3.13.18/library/functools.html> |
| 28 | `library/itertools` | itertools — Functions creating iterators for efficient looping | 3.13.18 | <https://docs.python.org/release/3.13.18/library/itertools.html> |
| 29 | `library/collections` | collections — Container datatypes | 3.13.18 | <https://docs.python.org/release/3.13.18/library/collections.html> |
| 30 | `library/concurrent.futures` | concurrent.futures — Launching parallel tasks | 3.13.18 | <https://docs.python.org/release/3.13.18/library/concurrent.futures.html> |

## Where the files are

| File | Content |
|---|---|
| `corpus/raw/` | Pages as downloaded |
| `corpus/clean/` | The same pages as readable text |
| `corpus/blocks.jsonl` | Clean text blocks, the input to chunking |
| `corpus/chunks.jsonl` | 874 chunks with page and section metadata |
| `corpus/manifest.json` | URL, version, licence and SHA-256 checksums for every page |

To repeat the download and cleaning, then check that no text was lost:

```text
uv sync --group corpus
uv run python corpus/scripts/fetch_clean.py
uv run python corpus/scripts/verify.py
```
