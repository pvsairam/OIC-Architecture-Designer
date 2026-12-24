"""Version-aware access to the local Oracle documentation knowledge base (references/kb/*.json)."""
from __future__ import annotations

import json
import pathlib

from .schemas import require_valid

KB_DIR = pathlib.Path(__file__).resolve().parents[2] / "references" / "kb"


def _vt(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


class KnowledgeBase:
    def __init__(self, directory: pathlib.Path | None = None):
        self.entries: dict[str, dict] = {}
        self.gaps: list[str] = []
        for f in sorted((directory or KB_DIR).glob("*.json")):
            data = json.loads(f.read_text(encoding="utf8"))
            require_valid(data, "kb.schema.json", "knowledge base file %s" % f.name)
            for e in data["entries"]:
                if e["id"] in self.entries:
                    raise ValueError("duplicate KB id %s" % e["id"])
                e = dict(e, topic=data["topic"])
                self.entries[e["id"]] = e
            self.gaps += data.get("gaps", [])

    def get(self, kb_id: str) -> dict | None:
        return self.entries.get(kb_id)

    def search(self, *tags: str, text: str | None = None) -> list[dict]:
        out = []
        for e in self.entries.values():
            if tags and not set(tags) & set(e.get("tags", [])):
                continue
            if text and text.lower() not in (e["statement"] + " " + e["id"]).lower():
                continue
            out.append(e)
        return out

    def applicability(self, kb_id: str, oic_version: str | None) -> dict:
        """Is this entry safe to apply to the target version? Never claims more than the docs say."""
        e = self.entries[kb_id]
        note = []
        ok = True
        if e.get("appliesFrom"):
            if not oic_version:
                note.append("holds from OIC %s; target version unknown" % e["appliesFrom"])
                ok = None
            elif _vt(oic_version) < _vt(e["appliesFrom"]):
                note.append("documented from OIC %s; target %s is older" % (e["appliesFrom"], oic_version))
                ok = False
        else:
            note.append("documentation does not state a version boundary; it was read in %s and describes the then-current release" % e["source"]["retrieved"][:7])
        if e["verification"] == "search-summary":
            note.append("seen only in search text - re-verify")
        return {"applicable": ok, "notes": note}

    def cite(self, kb_id: str) -> str:
        e = self.entries[kb_id]
        return "[%s](%s)" % (e["source"]["title"], e["source"]["url"])
