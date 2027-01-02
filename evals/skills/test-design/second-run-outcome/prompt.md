---
kind: outcome
runs: 3
max_turns: 12
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill]
---
Review this pytest file before we merge it. It passes in CI, in random order too. List what must change, with the corrected code. Do not edit files.

```python
import sys

import pytest

from shop.checkout import Checkout
from shop.plugins import load_plugin


@pytest.mark.parametrize(
    ("answers", "total"),
    [(["2", "yes"], 20), (["1", "no"], 10)],
)
def test_checkout_asks_for_quantity_and_gift_wrap(answers, total):
    checkout = Checkout(price=10, ask=lambda question: answers.pop(0))
    assert checkout.run() == total


def test_load_plugin_reads_the_name_from_the_package(tmp_path, monkeypatch):
    package = tmp_path / "gift_plugin"
    package.mkdir()
    (package / "__init__.py").write_text(f"NAME = {str(tmp_path)!r}\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert load_plugin("gift_plugin").name == str(tmp_path)
```

`load_plugin` imports the package with `importlib.import_module` and returns an object with its `NAME`.
