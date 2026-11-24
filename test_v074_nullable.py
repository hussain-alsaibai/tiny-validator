"""Regression tests for 0.7.4 -- nullability had no API and no import path.

The library could express "optional" (the key may be absent) but not
"nullable" (the key may be present with value ``null``). ``Field.allow_none``
existed as a read-only class property that only ``Any`` overrode, and nothing
public could set it:

  * ``fields.String(allow_none=True)``  -> TypeError, unexpected keyword
  * ``fields.String(required=False, default=None)`` -> a schema that rejects
    ``{}`` with "value is null", because the ``None`` default is validated as a
    value *before* the field is allowed to be absent.

The JSON Schema bridge had the mirror-image defect: ``from_json_schema``
silently dropped ``"null"`` out of ``{"type": ["string", "null"]}`` and built a
non-nullable field, so a schema imported from a real OpenAPI/MCP contract
rejected the nulls that contract permits. ``"nullable": true`` was not in the
accepted keyword set and raised.
"""

import pytest

from tiny_validator import (
    Any as AnyField,
    Schema,
    ValidationError,
    fields,
    from_json_schema,
    to_json_schema,
)


class TestNullableKeyword:
    def test_string_nullable_accepts_none(self):
        s = Schema({"nick": fields.String(nullable=True)})
        assert s.validate({"nick": None}) == []

    def test_string_not_nullable_rejects_none(self):
        s = Schema({"nick": fields.String()})
        errors = s.validate({"nick": None})
        assert errors and errors[0]["message"] == "value is null"

    def test_nullable_still_validates_a_present_value(self):
        s = Schema({"nick": fields.String(max_length=3, nullable=True)})
        assert s.validate({"nick": "ab"}) == []
        errors = s.validate({"nick": "abcd"})
        assert errors and "at most 3" in errors[0]["message"]

    def test_nullable_is_independent_of_required(self):
        # nullable + required: the key must be present, and may be null.
        s = Schema({"nick": fields.String(nullable=True)})
        errors = s.validate({})
        assert errors and errors[0]["message"] == "missing required field"
        assert s.validate({"nick": None}) == []

    def test_optional_nullable_accepts_absent_and_null(self):
        s = Schema({"nick": fields.String(required=False, nullable=True)})
        assert s.validate({}) == []
        assert s.validate({"nick": None}) == []

    def test_nullable_on_integer_and_list(self):
        s = Schema({
            "n": fields.Integer(nullable=True),
            "xs": fields.List(fields.String(), nullable=True),
        })
        assert s.validate({"n": None, "xs": None}) == []

    def test_required_false_default_none_is_nullable(self):
        # The idiomatic "optional, null by default" must not brick the schema.
        s = Schema({
            "tags": fields.List(fields.String(), required=False, default=None),
        })
        assert s.validate({}) == []
        assert s({}) == {"tags": None}

    def test_nullable_property_reflects_keyword(self):
        assert fields.String(nullable=True).allow_none is True
        assert fields.String().allow_none is False


class TestJsonSchemaNullableRoundTrip:
    def test_export_marks_nullable(self):
        s = Schema({"nick": fields.String(nullable=True)})
        js = to_json_schema(s)
        assert js["properties"]["nick"].get("nullable") is True

    def test_export_omits_nullable_when_false(self):
        s = Schema({"nick": fields.String()})
        js = to_json_schema(s)
        assert "nullable" not in js["properties"]["nick"]

    def test_import_type_list_with_null(self):
        js = {
            "type": "object",
            "properties": {"nick": {"type": ["string", "null"]}},
        }
        s = from_json_schema(js)
        assert s.validate({"nick": None}) == []
        assert s.validate({"nick": "x"}) == []
        assert s.validate({"nick": 5})  # still a string field

    def test_import_nullable_keyword(self):
        js = {
            "type": "object",
            "properties": {"nick": {"type": "string", "nullable": True}},
        }
        s = from_json_schema(js)
        assert s.validate({"nick": None}) == []

    def test_import_plain_string_still_rejects_null(self):
        js = {"type": "object", "properties": {"nick": {"type": "string"}}}
        s = from_json_schema(js)
        assert s.validate({"nick": None})  # non-null import unchanged

    def test_roundtrip_preserves_nullability(self):
        original = Schema({"nick": fields.String(nullable=True)})
        js = to_json_schema(original)
        rebuilt = from_json_schema(js)
        assert rebuilt.validate({"nick": None}) == []
