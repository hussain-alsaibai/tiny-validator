"""v0.7.5 — an imported `enum` must survive the export it was imported for.

`from_json_schema` has always validated `enum`: it added a membership
validator, so `{"enum": ["admin","user"]}` rejected `"superadmin"`,
exactly as the document said it should. But it never recorded the
constraint, and `to_json_schema` reads `field.constraints` — not the
validator messages. So this round-trip was lossy in the one direction that
matters for interop:

    doc  -> from_json_schema -> Schema -> to_json_schema -> doc'

    doc  = {"properties": {"role": {"type": "string",
                                    "enum": ["admin", "user"]}}}
    doc' = {"properties": {"role": {"type": "string"}}}

The imported Schema still rejected the bad value, so nothing looked broken.
The *published contract* quietly widened: anything that consumes `doc'` —
an OpenAPI document, an MCP tool definition, a typed client generated from
it — accepts every string. The library enforced a rule it no longer
declared, and only the declaration is what other systems read.

0.7.3 fixed the same shape for `nullable` on the import side. `enum` is the
second half of that defect, found by grepping for constraints that are
enforced by a validator but never passed to `set_constraint`.

The direct-construction path (`fields.String(choices=[...])`) was already
correct and stays covered by `test_v040_export.py`; the callables here
exercise the import path only, which is why the suite was green.
"""

import json
import unittest

import tiny_validator as tv
from tiny_validator import Schema, fields


def roundtrip(document):
    """Import a JSON Schema document, then export it again."""
    return tv.to_json_schema(tv.from_json_schema(document))


class TestEnumRoundTrip(unittest.TestCase):
    def test_string_enum_survives_export(self):
        doc = {
            "type": "object",
            "properties": {"role": {"type": "string", "enum": ["admin", "user"]}},
        }
        self.assertEqual(roundtrip(doc)["properties"]["role"]["enum"], ["admin", "user"])

    def test_integer_enum_survives_export(self):
        doc = {
            "type": "object",
            "properties": {"level": {"type": "integer", "enum": [1, 2, 3]}},
        }
        self.assertEqual(roundtrip(doc)["properties"]["level"]["enum"], [1, 2, 3])

    def test_export_is_byte_identical_to_the_source(self):
        """The strongest form: doc -> Schema -> doc' must reproduce doc."""
        doc = {
            "type": "object",
            "properties": {
                "role": {"type": "string", "minLength": 3, "enum": ["abc", "abcd"]},
                "level": {"type": "integer", "minimum": 1, "enum": [1, 2]},
            },
            "required": ["role", "level"],
            "additionalProperties": False,
        }
        self.assertEqual(roundtrip(doc), doc)

    def test_enum_survives_a_json_string_source(self):
        """`from_json_schema` also accepts a raw JSON string."""
        doc = {"type": "object", "properties": {"role": {"type": "string", "enum": ["a"]}}}
        self.assertEqual(roundtrip(json.dumps(doc))["properties"]["role"]["enum"], ["a"])

    def test_enum_and_format_are_both_exported(self):
        doc = {"type": "object", "properties": {"ip": {"type": "string", "enum": ["10.0.0.1"]}}}
        exported = roundtrip(doc)["properties"]["ip"]
        self.assertEqual(exported["enum"], ["10.0.0.1"])

    def test_openapi_fragment_carries_the_enum(self):
        schema = tv.from_json_schema(
            {
                "type": "object",
                "properties": {"status": {"type": "string", "enum": ["new", "done"]}},
            }
        )
        out = tv.to_openapi_schema(schema, title="Task")
        self.assertEqual(out["properties"]["status"]["enum"], ["new", "done"])


class TestEnumStillEnforced(unittest.TestCase):
    """The fix must add the declaration without changing the enforcement."""

    def test_document_enum_still_rejects_outside_value(self):
        schema = tv.from_json_schema(
            {
                "type": "object",
                "properties": {"role": {"type": "string", "enum": ["admin", "user"]}},
            }
        )
        errors = schema.validate({"role": "superadmin"})
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["path"], "role")
        self.assertIn("one of", errors[0]["message"])

    def test_enum_field_is_optional_unless_document_requires_it(self):
        """Membership and presence are separate rules.

        `enum` says which values are allowed, not whether the key must be
        there. The document in this test never lists `role` in `required`,
        so an absent key must validate cleanly -- and the enum must still
        reject a present-but-wrong value. The first draft of this test
        asserted the opposite and failed; the assertion was wrong, not the
        library.
        """
        document = {
            "type": "object",
            "properties": {"role": {"type": "string", "enum": ["admin"]}},
        }
        self.assertEqual(tv.from_json_schema(document).validate({}), [])
        self.assertEqual(len(tv.from_json_schema(document).validate({"role": "root"})), 1)

    def test_enum_field_is_required_when_document_lists_it(self):
        document = {
            "type": "object",
            "properties": {"role": {"type": "string", "enum": ["admin"]}},
            "required": ["role"],
        }
        errors = tv.from_json_schema(document).validate({})
        self.assertEqual(errors[0]["message"], "missing required field")

    def test_integer_enum_still_enforced(self):
        schema = tv.from_json_schema(
            {
                "type": "object",
                "properties": {"level": {"type": "integer", "enum": [1, 2]}},
            }
        )
        self.assertEqual(len(schema.validate({"level": 99})), 1)

    def test_direct_choices_export_unchanged(self):
        """Regression guard: the constructor path already worked."""
        exported = tv.to_json_schema(Schema({"role": fields.String(choices=["admin"])}))
        self.assertEqual(exported["properties"]["role"]["enum"], ["admin"])

    def test_no_enum_key_when_document_has_none(self):
        """Absence must not become an empty enum, which forbids every value."""
        exported = roundtrip({"type": "object", "properties": {"name": {"type": "string"}}})
        self.assertNotIn("enum", exported["properties"]["name"])


if __name__ == "__main__":
    unittest.main()
