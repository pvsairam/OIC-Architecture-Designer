"""XML parsing with entity/DTD attacks rejected up-front (stdlib ElementTree)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

_FORBIDDEN = (b"<!DOCTYPE", b"<!ENTITY", b"<!ELEMENT", b"<!ATTLIST")


class XmlError(Exception):
    pass


def parse_xml(data: bytes, name: str = "xml") -> ET.Element:
    head = data.upper()
    for token in _FORBIDDEN:
        if token in head:
            raise XmlError(f"{name}: DTD/entity declarations are not allowed")
    # UTF-16 payloads would hide the tokens above; accept only ASCII-compatible encodings.
    if data[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in data[:64]:
        raise XmlError(f"{name}: UTF-16/32 XML is not supported")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise XmlError(f"{name}: malformed XML: {e}") from e


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def children(el: ET.Element, name: str | None = None):
    for c in el:
        if name is None or local(c.tag) == name:
            yield c


def child(el: ET.Element, name: str):
    for c in el:
        if local(c.tag) == name:
            return c
    return None


def text(el: ET.Element | None, name: str | None = None) -> str | None:
    if el is None:
        return None
    if name is not None:
        el = child(el, name)
        if el is None:
            return None
    t = (el.text or "").strip()
    return t or None


def descendants(el: ET.Element, name: str):
    for c in el.iter():
        if local(c.tag) == name:
            yield c
