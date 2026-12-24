"""Minimal JSON Schema (draft 2020-12 subset) validator, standard library only.

Validation is MANDATORY in this project and must not depend on an optional package.
Supported: type, enum, const, required, properties, additionalProperties, items,
$ref (local '#/...'), allOf, anyOf, oneOf, not, if/then/else, pattern, minLength,
maxLength, minimum, maximum, minItems, maxItems, uniqueItems, format(date-time only).
Unsupported keywords raise SchemaError instead of being silently ignored.
"""
from __future__ import annotations

import json
import re

_IGNORED = {"$schema", "$id", "$comment", "title", "description", "default", "examples", "$defs", "definitions", "format"}
_KNOWN = {"type", "enum", "const", "required", "properties", "additionalProperties", "items", "$ref", "allOf", "anyOf", "oneOf", "not",
          "if", "then", "else", "pattern", "minLength", "maxLength", "minimum", "maximum", "minItems", "maxItems", "uniqueItems", "propertyNames"}
_DT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


class SchemaError(Exception):
    pass


def _type_ok(v, t):
    if t == "object": return isinstance(v, dict)
    if t == "array": return isinstance(v, list)
    if t == "string": return isinstance(v, str)
    if t == "boolean": return isinstance(v, bool)
    if t == "null": return v is None
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    raise SchemaError("unknown type %r" % t)


def _resolve(root, ref):
    if not ref.startswith("#/"):
        raise SchemaError("only local $ref supported: %s" % ref)
    node = root
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def _eq(a, b):
    return type(a) is type(b) and a == b if isinstance(a, bool) or isinstance(b, bool) else a == b


def validate(instance, schema, root=None, path="") -> list[str]:
    """Return a list of 'path: message' errors (empty list = valid)."""
    root = root if root is not None else schema
    errs: list[str] = []
    if schema is True or schema == {}:
        return errs
    if schema is False:
        return ["%s: schema is false" % (path or "/")]
    for k in schema:
        if k not in _KNOWN and k not in _IGNORED:
            raise SchemaError("unsupported schema keyword %r at %s" % (k, path or "/"))
    here = path or "/"
    if "$ref" in schema:
        errs += validate(instance, _resolve(root, schema["$ref"]), root, path)
    if "type" in schema:
        ts = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in ts):
            return errs + ["%s: expected %s, got %s" % (here, "/".join(ts), type(instance).__name__)]
    if "const" in schema and not _eq(instance, schema["const"]):
        errs.append("%s: must equal %r" % (here, schema["const"]))
    if "enum" in schema and not any(_eq(instance, e) for e in schema["enum"]):
        errs.append("%s: %r is not one of %s" % (here, instance, schema["enum"]))
    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errs.append("%s: %r does not match %s" % (here, instance, schema["pattern"]))
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errs.append("%s: shorter than %d" % (here, schema["minLength"]))
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errs.append("%s: longer than %d" % (here, schema["maxLength"]))
        if schema.get("format") == "date-time" and not _DT.match(instance):
            errs.append("%s: not an RFC 3339 date-time" % here)
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errs.append("%s: below minimum %s" % (here, schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errs.append("%s: above maximum %s" % (here, schema["maximum"]))
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errs.append("%s: fewer than %d items" % (here, schema["minItems"]))
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errs.append("%s: more than %d items" % (here, schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = [json.dumps(i, sort_keys=True) for i in instance]
            if len(seen) != len(set(seen)):
                errs.append("%s: items are not unique" % here)
        if "items" in schema:
            for i, it in enumerate(instance):
                errs += validate(it, schema["items"], root, "%s/%d" % (path, i))
    if isinstance(instance, dict):
        for r in schema.get("required", []):
            if r not in instance:
                errs.append("%s: missing required property %r" % (here, r))
        props = schema.get("properties", {})
        for k, v in instance.items():
            if k in props:
                errs += validate(v, props[k], root, "%s/%s" % (path, k))
            elif "additionalProperties" in schema:
                ap = schema["additionalProperties"]
                if ap is False:
                    errs.append("%s: unexpected property %r" % (here, k))
                elif isinstance(ap, dict):
                    errs += validate(v, ap, root, "%s/%s" % (path, k))
        if "propertyNames" in schema:
            for k in instance:
                errs += validate(k, schema["propertyNames"], root, "%s/<name %s>" % (path, k))
    for sub in schema.get("allOf", []):
        errs += validate(instance, sub, root, path)
    if "anyOf" in schema and not any(not validate(instance, s, root, path) for s in schema["anyOf"]):
        errs.append("%s: matches none of anyOf" % here)
    if "oneOf" in schema and sum(1 for s in schema["oneOf"] if not validate(instance, s, root, path)) != 1:
        errs.append("%s: must match exactly one of oneOf" % here)
    if "not" in schema and not validate(instance, schema["not"], root, path):
        errs.append("%s: matches a forbidden schema" % here)
    if "if" in schema:
        if not validate(instance, schema["if"], root, path):
            if "then" in schema:
                errs += validate(instance, schema["then"], root, path)
        elif "else" in schema:
            errs += validate(instance, schema["else"], root, path)
    return errs
