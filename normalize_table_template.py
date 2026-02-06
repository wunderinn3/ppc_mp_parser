from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime


ALLOWED_AD_SYSTEMS = {
    "DV360",
    "Meta",
    "Threads",
    "Google",
    "TikTok",
    "Yandex.Direct",
    "Yandex.Media",
    "Yandex.Projects",
    "VK",
    "Telegram",
    "Programmatic",
    "Media_Placement",
    "Influence",
    "ASA",
    "LinkedIn",
    "DOOH",
    "ASO",
    "CM360",
    "X",
    "MyTarget",
}


def _clean_cell(v: Any) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    s = s.replace("\u00A0", " ")
    s = re.sub(r"[\r\n\t]+", " ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    if s in {"", "-", "—", "–"}:
        return ""
    return s


def _parse_float(s: str) -> Optional[float]:
    if s is None:
        return None
    t = _clean_cell(s)
    if not t:
        return None

    t = t.replace(" ", "").replace("\u00A0", "")
    if not re.search(r"\d", t):
        return None

    if "," in t and "." not in t:
        t = t.replace(",", ".")
    elif "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")

    t = re.sub(r"[^0-9\.\-]+", "", t)
    try:
        return float(t)
    except ValueError:
        return None


def _parse_date_to_iso(s: str) -> Tuple[Optional[str], Optional[str]]:
    t = _clean_cell(s)
    if not t:
        return None, None

    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%y", "%d/%m/%y"):
        try:
            dt = datetime.strptime(t, fmt).date()
            return dt.isoformat(), None
        except ValueError:
            pass

    m = re.match(r"^(\d{1,2})\.(\d{1,2})$", t)
    if m:
        return None, f"Дата '{t}' без года: не нормализована (ожидается YYYY-MM-DD)."

    return None, f"Не удалось распарсить дату '{t}'."


def normalize_table_template(
    raw_rows: List[List[Any]],
    *,
    geo_cell: str = "D6",
) -> Dict[str, Any]:
    """
    Deterministic extractor based on ad_system list in column C.

    Notes:
      - Row is taken only if ad_system is in ALLOWED_AD_SYSTEMS.
      - goal is extracted as-is (no dictionary validation).
    """
    warnings: List[str] = []
    meta: Dict[str, Any] = {}

    if not raw_rows:
        return {"items": [], "meta": {"reason": "empty_input"}, "warnings": ["Пустой ввод."]}

    def col_to_idx(letter: str) -> int:
        letter = letter.upper().strip()
        idx = 0
        for ch in letter:
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
        return idx - 1

    def cell_value(row_idx_1based: int, col_letter: str) -> str:
        r_idx = row_idx_1based - 1
        c_idx = col_to_idx(col_letter)
        if r_idx < 0 or r_idx >= len(raw_rows):
            return ""
        row = raw_rows[r_idx]
        if c_idx < 0 or c_idx >= len(row):
            return ""
        return _clean_cell(row[c_idx])

    m = re.match(r"^([A-Za-z]+)(\d+)$", geo_cell.strip())
    if m:
        geo_col = m.group(1).upper()
        geo_row = int(m.group(2))
    else:
        geo_col = "D"
        geo_row = 6
        warnings.append(f"Некорректная ссылка на ячейку гео '{geo_cell}', используется D6.")

    geo = cell_value(geo_row, geo_col)
    if not geo:
        warnings.append(f"География ({geo_col}{geo_row}) не заполнена.")

    meta["geo_cell"] = geo_cell
    meta["geo"] = geo or None

    items: List[Dict[str, Any]] = []
    skipped_rows = 0

    for i, row in enumerate(raw_rows):
        raw_ad = row[col_to_idx("C")] if col_to_idx("C") < len(row) else ""
        ad_system = _clean_cell(raw_ad)
        if ad_system not in ALLOWED_AD_SYSTEMS:
            skipped_rows += 1
            continue

        row_warnings: List[str] = []

        raw_format = row[col_to_idx("E")] if col_to_idx("E") < len(row) else ""
        fmt = _clean_cell(raw_format) or None

        raw_goal = row[col_to_idx("BI")] if col_to_idx("BI") < len(row) else ""
        goal = _clean_cell(raw_goal) or None

        audience = _clean_cell(row[col_to_idx("F")]) if col_to_idx("F") < len(row) else ""

        raw_start = row[col_to_idx("BD")] if col_to_idx("BD") < len(row) else ""
        start_date, w1 = _parse_date_to_iso(raw_start)
        if w1:
            row_warnings.append(w1)

        raw_end = row[col_to_idx("BE")] if col_to_idx("BE") < len(row) else ""
        end_date, w2 = _parse_date_to_iso(raw_end)
        if w2:
            row_warnings.append(w2)

        raw_id1 = row[col_to_idx("BF")] if col_to_idx("BF") < len(row) else ""
        id_1 = _clean_cell(raw_id1) or None

        raw_id2 = row[col_to_idx("BG")] if col_to_idx("BG") < len(row) else ""
        id_2 = _clean_cell(raw_id2) or None

        raw_currency = row[col_to_idx("B")] if col_to_idx("B") < len(row) else ""
        currency = _clean_cell(raw_currency) or None

        raw_budget = row[col_to_idx("BC")] if col_to_idx("BC") < len(row) else ""
        budget_value = _parse_float(raw_budget)
        if raw_budget and budget_value is None:
            row_warnings.append(f"Не удалось распарсить бюджет: '{raw_budget}'.")

        items.append(
            {
                "ad_system": ad_system,
                "format": fmt,
                "goal": goal,
                "start_date": start_date,
                "end_date": end_date,
                "audience": audience or None,
                "geo": geo or None,
                "budget": {"value": budget_value, "currency": currency},
                "id_1": id_1,
                "id_2": id_2,
                "warnings": row_warnings,
                "source": {
                    "row_1based": i + 1,
                    "raw_ad_system": raw_ad,
                    "raw_goal": raw_goal,
                    "raw_start_date": raw_start,
                    "raw_end_date": raw_end,
                    "raw_audience": row[col_to_idx("F")] if col_to_idx("F") < len(row) else "",
                    "raw_geo": geo or "",
                    "raw_budget": raw_budget,
                    "raw_currency": raw_currency,
                    "raw_id_1": raw_id1,
                    "raw_id_2": raw_id2,
                },
            }
        )

    meta["skipped_empty_ad_system_rows"] = skipped_rows
    meta["items_count"] = len(items)

    if not items:
        warnings.append(
            "Не удалось извлечь ни одной строки (проверь, что в столбце C заполнены корректные рекламные системы)."
        )

    return {"items": items, "meta": meta, "warnings": warnings}
