from unittest import TestCase

from api.org.prepare_grant_schema import prepare_grant_schema


class PrepareGrantSchemaTest(TestCase):
    def test_local_refs_in_properties_and_definitions(self):
        schema = {
            "$defs": {
                "Event": {"items": {"$ref": "#/$defs/Person"}},
                "Person": {"type": "object"},
            },
            "oneOf": [
                {"$ref": "#/$defs/Event"},
                {"$ref": "other.json#/$defs/Event"},
            ],
            "description": "See #/$defs/Event",
        }
        result = prepare_grant_schema(schema)

        self.assertNotIn("$defs", result)
        self.assertEqual(result["oneOf"][0]["$ref"], "#/definitions/Event")
        self.assertEqual(
            result["definitions"]["Event"]["items"]["$ref"], "#/definitions/Person"
        )
        self.assertEqual(result["oneOf"][1]["$ref"], "other.json#/$defs/Event")
        self.assertEqual(result["description"], "See #/$defs/Event")

    def test_legacy_definitions(self):
        schema = {"definitions": {"Event": {}}, "$ref": "#/definitions/Event"}
        self.assertEqual(prepare_grant_schema(schema.copy()), schema)

    def test_does_not_overwrite_definitions(self):
        with self.assertRaises(ValueError):
            prepare_grant_schema({"$defs": {"Event": {}}, "definitions": {"A": {}}})
