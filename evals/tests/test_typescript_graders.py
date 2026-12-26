"""Model-free tests of the typescript-development outcome graders (runs in CI)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

CASES = Path(__file__).resolve().parents[1] / "skills" / "typescript-development"

GOOD = """/** @file Totals per customer. */

/** A row is malformed. */
export class RowError extends Error {}

const COLUMNS = ["customer", "amount"] as const;

/** Adds amounts. Any row counts. */
class OrderTotals {
  /** Sum one CSV text. */
  static parse(csv: string): ReadonlyMap<string, number> {
    if (csv === "") throw new RowError(`any line ${COLUMNS.join()}`);
    return new Map(csv.split("\\n").map((row) => [row, 1]));
  }
}

export { OrderTotals };
"""


def grade(case: str, check: str, workdir: Path) -> bool:
    script = CASES / case / "check.py"
    proc = subprocess.run([sys.executable, str(script), check], cwd=workdir, capture_output=True, text=True)
    assert "Traceback" not in proc.stderr, proc.stderr
    return proc.returncode == 0


def write_source(tmp_path: Path, text: str) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "index.ts").write_text(text, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("check", ["classes", "functions", "headers", "errors", "output"])
def test_class_first_source_passes(check: str, tmp_path: Path) -> None:
    assert grade("class-first-outcome", check, write_source(tmp_path, GOOD))


@pytest.mark.parametrize(
    ("check", "extra"),
    [
        ("output", "class A { constructor(rows: readonly string[]) {} }"),
        ("output", "class A { constructor(options: { readonly delimiter: string }) {} }"),
        ("functions", "export const LIMITS = { rows: (1 + 2) * 3 } as const;"),
    ],
)
def test_allowed_source_passes(check: str, extra: str, tmp_path: Path) -> None:
    assert grade("class-first-outcome", check, write_source(tmp_path, GOOD + extra + "\n"))


@pytest.mark.parametrize(
    ("check", "extra"),
    [
        ("functions", "export function parse(): number { return 1; }"),
        ("functions", "export const parse = (row: string): number => Number(row);"),
        ("functions", "export const parse: (row: string) => number = (row) => Number(row);"),
        ("functions", "export const parse = <T>(row: T): T => row;"),
        ("functions", "const parse = async (row: { a: string }): Promise<void> => {};"),
        ("functions", "const parse = function () {};"),
        ("functions", "export const f = (r: string): { v: number; id: string } => ({ v: 0, id: r });"),
        ("output", "class A { constructor(readonly csv: string) {} }"),
        ("output", "class A { constructor(a: string, private readonly b: { c: string }) {} }"),
        ("output", "const seen = new Map<string, any>();"),
        ("output", "export enum Status { Open }"),
        ("output", "console.log(1);"),
    ],
)
def test_forbidden_source_fails(check: str, extra: str, tmp_path: Path) -> None:
    assert not grade("class-first-outcome", check, write_source(tmp_path, GOOD + extra + "\n"))


@pytest.mark.parametrize(
    ("check", "old", "new"),
    [
        ("classes", "export { OrderTotals };", ""),
        ("headers", "@file ", ""),
        ("errors", "throw new RowError", "return new RowError"),
    ],
)
def test_missing_quality_fails(check: str, old: str, new: str, tmp_path: Path) -> None:
    assert old in GOOD
    assert not grade("class-first-outcome", check, write_source(tmp_path, GOOD.replace(old, new)))


@pytest.mark.parametrize(
    ("rules", "ok"),
    [
        ('"no-restricted-syntax": ["error", { selector: "Program > FunctionDeclaration" }]', True),
        ('"no-restricted-syntax": ["error", "Program > FunctionDeclaration"]', True),
        ('"no-restricted-syntax": ["error", { selector: `${EXPORT} > FunctionDeclaration` }]', True),
        ('"no-restricted-syntax": ["error", "FunctionDeclaration"]', True),
        ('"no-restricted-syntax": ["off", "Program > FunctionDeclaration"]', False),
        ('"no-restricted-syntax": ["error", "BlockStatement > FunctionDeclaration"]', False),
        ('"no-restricted-syntax": ["error", { selector: "Program > IfStatement", message: "No" }], '
         '"jsdoc/require-jsdoc": ["error", { require: { FunctionDeclaration: true } }]', False),
    ],
)
def test_class_rules_need_a_function_selector(rules: str, ok: bool, tmp_path: Path) -> None:
    (tmp_path / "eslint.config.mjs").write_text(f"export default [{{ rules: {{ {rules} }} }}];", encoding="utf-8")
    assert grade("strict-config-outcome", "class-rules", tmp_path) is ok
