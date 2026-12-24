#!/usr/bin/env python3
"""Query the Oracle knowledge base.  kb_query.py [--tag T ...] [--text WORDS] [--id ID] [--oic-version 26.01] [--gaps]"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.kb import KnowledgeBase  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--tag", action="append", default=[]); ap.add_argument("--text"); ap.add_argument("--id")
ap.add_argument("--oic-version"); ap.add_argument("--gaps", action="store_true")
a = ap.parse_args(); kb = KnowledgeBase()
if a.gaps:
    print(json.dumps(kb.gaps, indent=2)); sys.exit(0)
res = [kb.get(a.id)] if a.id else kb.search(*a.tag, text=a.text)
if a.id and res == [None]:
    print("not in knowledge base - do not answer from memory; mark as unverified", file=sys.stderr); sys.exit(1)
for e in res:
    e = dict(e, applicability=kb.applicability(e["id"], a.oic_version))
    print(json.dumps(e, indent=2, ensure_ascii=False))
