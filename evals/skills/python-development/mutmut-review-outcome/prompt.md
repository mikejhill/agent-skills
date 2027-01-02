---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Review this pull request. CI is green on Linux and Windows. Besides CI we run mutmut every Sunday. Say what must change before we merge, if anything. Do not edit files.

The relevant part of `pyproject.toml`, which the pull request does not change:

```toml
[tool.mutmut]
source_paths = ["src/shop/"]
also_copy = ["scripts/"]
```

The new `tests/test_login.py`:

```python
"""Login prompts, and the example in the documentation."""

import re
from pathlib import Path

import pytest

from shop.config import parse_config
from shop.login import LoginError, login

ROOT = Path(__file__).resolve().parents[1]


def test_the_documented_example_parses() -> None:
    page = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    example = re.search(r"```toml\n(.*?)```", page, re.DOTALL)
    assert example is not None
    assert parse_config(example[1]).login_url == "https://shop.test/login"


@pytest.mark.parametrize(
    ("answers", "message"),
    [
        (["", "secret"], "user name is required"),
        (["mike", ""], "password is required"),
    ],
)
def test_login_errors(answers: list[str], message: str) -> None:
    with pytest.raises(LoginError, match=message):
        login(prompt=lambda label: answers.pop(0))
```
