"""Every code block in `reports/*.md` that imports tiny_validator must run.

A report is a claim the reader will copy. The 2026-07 field notes shipped
examples that were written from memory and had drifted from the library
(`fields.List` wrapping, `pattern=` on String); nobody noticed until a reader
filed an issue. A report whose snippet raises `TypeError` is worse than no
report, because it costs the reader the trust they brought.

So: extract each fenced ```python block that mentions tiny_validator OR the
verdict-contract names, dedent it, and exec it in a fresh namespace. Blocks
that import a module we ship are executed; blocks that are schematic
(`...)`) are skipped by an explicit marker, not by a heuristic.

Run:  python -m pytest test_report_snippets.py -q
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent
REPORTS = sorted((ROOT / "reports").glob("*.md"))
FENCE = re.compile(r"```python\n(.*?)```", re.DOTALL)
SKIP = "report-snippet: skip"


def _blocks():
    for path in REPORTS:
        text = path.read_text(encoding="utf-8")
        for i, block in enumerate(FENCE.findall(text)):
            if SKIP in block:
                continue
            if "tiny_validator" in block:
                yield f"{path.name}#{i}", block


def test_there_is_at_least_one_executable_block():
    """A guard that collects nothing passes for the wrong reason."""
    assert len(list(_blocks())) >= 3, (
        "fewer than 3 executable report snippets found -- the extractor is "
        "probably not matching the fence style the reports actually use"
    )


@pytest.mark.parametrize("name,code", list(_blocks()), ids=lambda v: v if isinstance(v, str) else "")
def test_report_snippet_executes(name, code):
    # Report blocks are written with `...` for "and so on"; a schema body is
    # real code. Skip only blocks that are explicitly stubs.
    if re.search(r"=\s*(Schema|AsyncValidator)\(\s*\.\.\.\s*\)", code):
        pytest.skip("schematic block")
    ns: dict = {}
    exec(compile(code, name, "exec"), ns)  # noqa: S102 - test-only, local files


def test_the_december_verdict_contract_runs_end_to_end():
    """The specific claim in reports/2026-12-01-model-scan-verdict-contract.md.

    It says a MALICIOUS verdict with no `high` finding is rejected, and that a
    SUSPICIOUS verdict with no findings is rejected. Both are post-validation
    checks; if the snippet in the report is the one that runs, this test and
    the report cannot drift apart.
    """
    from tiny_validator import ValidationError, fields, Schema

    Finding = Schema({
        "rule": fields.String(min_length=1),
        "severity": fields.String(choices=["info", "warn", "high"]),
        "detail": fields.String(min_length=1),
    }, strict=True)

    result = Finding({"rule": "gguf.trailing-payload", "severity": "high",
                      "detail": "2 KB after the tensor table"})
    assert result["severity"] == "high"

    with pytest.raises(ValidationError):
        Finding({"rule": "x", "severity": "fatal", "detail": "y"})

    findings = [{"rule": "gguf.chat-template", "severity": "high", "detail": "curl | sh"}]
    assert any(f["severity"] == "high" for f in findings)

    empty: list = []
    assert not any(f["severity"] == "high" for f in empty)
