"""Prepare the grant schema for the draft-04 OpenAPI converter."""

import json
import sys


def prepare_grant_schema(schema):
    if "$defs" not in schema:
        return schema
    if "definitions" in schema:
        raise ValueError("Cannot replace existing definitions with $defs")

    # The converter otherwise emits x-$defs but leaves references at #/$defs/.
    schema["definitions"] = schema.pop("$defs")

    def update_refs(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                node["$ref"] = ref.replace("#/$defs/", "#/definitions/", 1)
            for value in node.values():
                update_refs(value)
        elif isinstance(node, list):
            for value in node:
                update_refs(value)

    update_refs(schema)
    return schema


if __name__ == "__main__":
    json.dump(prepare_grant_schema(json.load(sys.stdin.buffer)), sys.stdout)
