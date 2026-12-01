# Model-scan verdicts as a schema: what a `MALICIOUS` file is allowed to say

Field note, 2026-12-01. Companion to `trend-report-2026-12-01.md` §3.

Four independent scanners exist for model artifacts
(`gguf-radar` 566★, `repobeagle` 75★, `model-audit` 12★, `model-sentry` 2★,
counts from 2026-12-01). The category is two months old and nobody has written
down the shape of the answer. That matters more than it sounds, because these
tools are meant to be called by agents, and an agent will read the JSON, not
the table in the README.

This note is the contract, expressed in `tiny-validator`, so that a verdict a
scanner produced can be checked by the consumer that must act on it.

## The four verdicts are ordered, not enumerated

`CLEAN` / `SUSPICIOUS` / `MALICIOUS` is a scale with an "I don't know" end.
Encode it as a choice, and keep `UNSCANNED` out of the choice list — it is not
a verdict a scanner produces, it is a state a file can be in before one runs.
Mixing the two is how a pipeline reports "clean" about a file nobody opened.

```python
from tiny_validator import Schema, fields, ValidationError

VERDICTS = ["CLEAN", "SUSPICIOUS", "MALICIOUS"]

Finding = Schema({
    "rule":     fields.String(min_length=1),      # stable id, e.g. "gguf.trailing-payload"
    "severity": fields.String(choices=["info", "warn", "high"]),
    "detail":   fields.String(min_length=1),
    "offset":   fields.Integer(min_value=0, required=False),  # byte offset, when known
}, strict=True)

ScanResult = Schema({
    "path":     fields.String(min_length=1),
    "verdict":  fields.String(choices=VERDICTS),
    "findings": fields.List(fields.Dict(schema=Finding), required=True),
    "scanner":  fields.String(min_length=1),      # name@version, not just the name
    "digest":   fields.String(pattern=r"^sha256:[0-9a-f]{64}$"),  # what was scanned
}, strict=True)
```

## The three rules this encodes

**1. A verdict must carry the digest of the bytes it judged.** Without it, the
result describes a file that may no longer be the file on disk. A scanner that
reports `CLEAN` and cannot say *which* `CLEAN` is a scanner whose output
expires the moment someone re-downloads the model.

**2. `MALICIOUS` must have at least one `high` finding.** The scale is only
useful if the top of it is reachable by evidence. A schema cannot say "at least
one" across a list, so it becomes a one-line check after validation:

```python
result = ScanResult(payload)
if result["verdict"] == "MALICIOUS" and not any(
    f["severity"] == "high" for f in result["findings"]
):
    raise ValidationError([{"path": "findings",
        "message": "MALICIOUS with no high finding is an opinion, not a verdict"}])
```

A runnable end-to-end version of the whole thing, as validated before this
note was published:

```python
from tiny_validator import Schema, fields, ValidationError

Finding = Schema({
    "rule":     fields.String(min_length=1),
    "severity": fields.String(choices=["info", "warn", "high"]),
    "detail":   fields.String(min_length=1),
}, strict=True)

ScanResult = Schema({
    "path":     fields.String(min_length=1),
    "verdict":  fields.String(choices=["CLEAN", "SUSPICIOUS", "MALICIOUS"]),
    "findings": fields.List(fields.Dict(schema=Finding), required=True),
    "scanner":  fields.String(min_length=1),
    "digest":   fields.String(pattern=r"^sha256:[0-9a-f]{64}$"),
}, strict=True)

good = ScanResult({
    "path": "model.gguf",
    "verdict": "MALICIOUS",
    "findings": [{"rule": "gguf.chat-template", "severity": "high",
                  "detail": "template pipes a download into sh"}],
    "scanner": "gguf-radar@0.1.5",
    "digest": "sha256:" + "0" * 64,
})
assert good["verdict"] == "MALICIOUS"

try:
    ScanResult({**good, "findings": [{"rule": "x", "severity": "fatal", "detail": "y"}]})
except ValidationError as exc:
    # the path names the nested element, not just "findings"
    assert exc.errors[0]["path"].startswith("findings[0]."), exc.errors
```

The three rules below are the part the schema cannot express:

**3. `SUSPICIOUS` must not be empty of findings.** Same shape: the middle of
the scale exists to hand a human something to look at. A `SUSPICIOUS` with
`findings: []` is `CLEAN` wearing a warning label, and it trains the operator
to ignore the word.

Both rules are written as a check *after* validation on purpose. `tiny-validator`
validates shape; these are statements *about* a valid shape, and putting them
in the schema would make the error message a parse error rather than a
disagreement with the verdict.

## What this does NOT do

It does not scan anything, and it is not a replacement for `gguf-radar`. A
schema is a contract between the scanner and the consumer. The point is that
when four scanners disagree about a file, the disagreement is in the findings —
not in one tool returning a string where another returns an object.

## Versions checked

`tiny-validator` 0.7.4 (2026-12-01). `fields.String(choices=...)`, `pattern=`,
`fields.Integer(min_value=)`, `strict=True` on `Schema` are all present at that
version; `fields.List(...)` wraps a dict field for nested objects. Nothing here
needs a feature that does not exist in the installed library — the example was
run against it before this file was written, and `test_report_snippets.py`
re-runs every `python` block in this directory on every CI run. The first draft
of the schema above called `fields.List(Findings_or_dict(), ...)`, a name that
does not exist; the test caught it within the minute it was written.
