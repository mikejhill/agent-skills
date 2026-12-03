import pytest

from evalkit import frontmatter


def test_split_and_parse():
    fm, body = frontmatter.split("---\nkind: trigger\nruns: 3\n---\nHello\n")
    assert body.strip() == "Hello"
    assert frontmatter.parse(fm) == {"kind": "trigger", "runs": 3}


def test_types():
    fm = (
        "a: [Read, 'x, y', 2]\nb: {source: file, path: .gitignore}\nc: true\nd: 1.5\n"
        "e: 'it''s \\s'\nf:\n  - one\n  - two\ng: >-\n  folded\n  text\n"
    )
    assert frontmatter.parse(fm) == {
        "a": ["Read", "x, y", 2], "b": {"source": "file", "path": ".gitignore"}, "c": True,
        "d": 1.5, "e": "it's \\s", "f": ["one", "two"], "g": "folded text",
    }


@pytest.mark.parametrize("bad", ["x: \"\\s\"", "x: &anchor 1", "  x: 1", "x: [a", "x: 1\nx: 2", "x: a: b"])
def test_rejects_unsupported(bad):
    with pytest.raises(frontmatter.FrontmatterError):
        frontmatter.parse(bad)


def test_no_frontmatter():
    assert frontmatter.split("plain") == ("", "plain")
