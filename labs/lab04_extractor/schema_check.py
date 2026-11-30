"""A tiny JSON-schema-ish validator (standard library only). Given to you.

It understands: type (string, number, integer, boolean, array, object, null,
or a list of these for nullable fields), enum, required, properties, items.

validate_against_schema(data, schema) returns a list of error dicts:
    {"field": "vendor", "kind": "missing" | "format", "message": "..."}

This catches SYNTAX-level problems (wrong type, missing field, value not in the
enum). It cannot catch SEMANTIC problems such as line items that do not add up.
That is what you write in the lab.
"""


def _is_type(value, name):
    if name == "string":
        return isinstance(value, str)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    if name == "null":
        return value is None
    return True


def _type_name(value):
    if value is None:
        return "null"
    return type(value).__name__


def validate_against_schema(data, schema, path=""):
    errors = []
    label = path or "(root)"
    declared = schema.get("type")
    types = declared if isinstance(declared, list) else ([declared] if declared else [])

    if types and not any(_is_type(data, t) for t in types):
        if data is None:
            errors.append({"field": label, "kind": "missing",
                           "message": "%s: value is null but this field cannot be null" % label})
        else:
            errors.append({"field": label, "kind": "format",
                           "message": "%s: expected %s but got %s" % (label, " or ".join(types), _type_name(data))})
        return errors

    if "enum" in schema and data not in schema["enum"]:
        errors.append({"field": label, "kind": "format",
                       "message": "%s: %r is not one of %s" % (label, data, schema["enum"])})

    if isinstance(data, dict):
        for name in schema.get("required", []):
            if name not in data:
                field = (path + "." + name) if path else name
                errors.append({"field": field, "kind": "missing",
                               "message": "%s: required field is missing" % field})
        for name, sub in schema.get("properties", {}).items():
            if name in data:
                field = (path + "." + name) if path else name
                errors.extend(validate_against_schema(data[name], sub, field))

    if isinstance(data, list) and "items" in schema:
        for i, item in enumerate(data):
            errors.extend(validate_against_schema(item, schema["items"], "%s[%d]" % (label if path else "", i)))

    return errors
