from __future__ import annotations

import re

_URL_RE = re.compile(r"""https?://[^\s<>'"`)\]]+""", re.IGNORECASE)
_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}\b"
)
_PATH_RE = re.compile(
    r"""(?:[A-Za-z]:\\|%[A-Za-z0-9_]+%\\)[^\s<>'"|*?\r\n]+"""
)
_TICKET_RE = re.compile(r"\b[A-Z]{2,6}-\d{2,}(?:-[A-Z0-9]{2,})?\b")
_UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_IP_PORT_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d{1,5})?\b")


def _valid_ip_port(val: str) -> bool:
    host, _, port_str = val.partition(":")
    parts = host.split(".")
    if len(parts) != 4:
        return False
    try:
        if any(int(p) > 255 for p in parts):
            return False
        if port_str and not (1 <= int(port_str) <= 65535):
            return False
    except ValueError:
        return False
    return True


def extract_entities(text: str, max_items: int = 10) -> list[dict[str, str]]:
    if not text:
        return []

    items: list[dict[str, str]] = []
    seen_lower: set[str] = set()
    urls_lower: list[str] = []
    paths_emails_lower: list[str] = []

    def _add(kind: str, raw: str) -> None:
        if len(items) >= max_items:
            return
        key = raw.lower()
        if key in seen_lower:
            return
        seen_lower.add(key)
        items.append({"kind": kind, "value": raw})

    for m in _URL_RE.finditer(text):
        val = m.group(0).rstrip(".,;:!?)")
        if val:
            _add("url", val)
            urls_lower.append(val.lower())

    if "@" in text:
        for m in _EMAIL_RE.finditer(text):
            val = m.group(0)
            low = val.lower()
            if any(low in u for u in urls_lower):
                continue
            _add("email", val)
            paths_emails_lower.append(low)

    for m in _PATH_RE.finditer(text):
        val = m.group(0).rstrip(".,;:)]")
        if val:
            _add("path", val)
            paths_emails_lower.append(val.lower())

    containers = urls_lower + paths_emails_lower

    for pattern in (_TICKET_RE, _UUID_RE, _IP_PORT_RE):
        for m in pattern.finditer(text):
            val = m.group(0)
            if pattern is _IP_PORT_RE:
                if not _valid_ip_port(val):
                    continue
                low = val.lower()
                if any(low in parent for parent in containers):
                    continue
            _add("code", val)

    return items[:max_items]
