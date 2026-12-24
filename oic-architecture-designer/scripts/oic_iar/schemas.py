"""Mandatory schema validation helpers shared by every CLI."""
from __future__ import annotations

import json
import pathlib

from . import jsonschema_lite as lite

SCHEMA_DIR = pathlib.Path(__file__).resolve().parents[2] / "schemas"


class ValidationFailed(Exception):
    def __init__(self, what: str, errors: list[str]):
        self.what, self.errors = what, errors
        super().__init__("%s failed schema validation (%d error%s)" % (what, len(errors), "" if len(errors) == 1 else "s"))


def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf8"))


def require_valid(instance, schema_name: str, what: str = "document") -> None:
    """Raise ValidationFailed unless `instance` satisfies schemas/<schema_name>. Never skipped."""
    errs = lite.validate(instance, load_schema(schema_name))
    if errs:
        raise ValidationFailed(what, errs)
