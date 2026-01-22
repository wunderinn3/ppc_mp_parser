from __future__ import annotations

import re
from typing import Optional, Tuple
from urllib.parse import urlparse, parse_qs


_SHEETS_ID_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9-_]+)")


def parse_gsheets_url(url: str) -> Tuple[str, int]:
    """
    Input: https://docs.google.com/spreadsheets/d/<ID>/edit?gid=123#gid=123
    Returns: (spreadsheet_id, gid_int)
    Assumption: gid is always present (query or fragment).
    """
    if not url or "spreadsheets" not in url:
        raise ValueError("URL не похож на ссылку Google Sheets.")

    m = _SHEETS_ID_RE.search(url)
    if not m:
        raise ValueError("Не удалось извлечь spreadsheet_id из URL (ожидается /spreadsheets/d/<ID>/...).")
    spreadsheet_id = m.group(1)

    parsed = urlparse(url)

    # Prefer query ?gid=
    q = parse_qs(parsed.query)
    gid_q = q.get("gid", [None])[0]

    gid: Optional[str] = gid_q

    # Fallback: fragment #gid=...
    if gid is None and parsed.fragment:
        f = parse_qs(parsed.fragment)
        gid = f.get("gid", [None])[0]

    if gid is None:
        raise ValueError("В URL не найден gid (ожидается ?gid=... или #gid=...).")

    try:
        gid_int = int(gid)
    except ValueError as e:
        raise ValueError(f"gid должен быть числом, получено: {gid}") from e

    return spreadsheet_id, gid_int
