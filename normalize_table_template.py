from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime


ALLOWED_CURRENCIES = {"USD", "EUR", "KZT", "UZS", "BYN", "RUB"}

# B..P window offsets (0-based inside window)
# B=0, C=1, D=2, E=3, F=4, G=5, H=6, I=7, J=8, K=9, L=10, M=11, N=12, O=13, P=14
FALLBACK_OFFSETS = {
    "ad_system": 0,      # B
    "format": 1,         # C (user)
    "goal": 2,           # D
    "audience": 3,       # E
    "geo": 4,            # F
    "start_date": 5,     # G
    "end_date": 6,       # H
    "extra_notes": 7,    # I (user)
    "id_1": 8,           # J (app)
    "id_2": 9,           # K (app)
    "currency": 13,      # O
    "budget": 14,        # P
}

HEADER_SYNONYMS: Dict[str, List[str]] = {
    "ad_system": [
        "инструмент", "сайт/инструмент", "площадка", "канал", "рекламная система",
        "ad system", "platform", "channel"
    ],
    "format": [
        "формат", "форматы", "размещение", "тип размещения", "placement format", "format"
    ],
    "goal": [
        "цель", "цель кампании", "цель рк", "kpi", "задача", "campaign goal", "objective"
    ],
    "audience": [
        "ца", "целевая аудитория", "аудитория", "таргетинг", "target audience", "audience"
    ],
    "geo": [
        "гео", "география", "регион", "страна", "география показов", "location", "geo"
    ],
    "start_date": [
        "дата начала", "начало", "старт", "start date", "campaign start"
    ],
    "end_date": [
        "дата окончания", "окончание", "конец", "end date", "campaign end"
    ],
    "extra_notes": [
        "доп. вводные", "доп вводные", "дополнительные вводные", "примечания", "комментарий",
        "notes", "comment"
    ],
    "id_1": [
        "id_1", "id 1", "ид 1", "ид_1", "identifier 1", "идентификатор 1"
    ],
    "id_2": [
        "id_2", "id 2", "ид 2", "ид_2", "identifier 2", "идентификатор 2"
    ],
    "currency": [
        "валюта", "currency"
    ],
    "budget": [
        "бюджет", "рекламный бюджет", "итоговый бюджет", "total budget", "budget"
    ],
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


def _pad_to_len(row: List[str], n: int) -> List[str]:
    if len(row) >= n:
        return row[:n]
    return row + [""] * (n - len(row))


def _norm_header(s: str) -> str:
    s = _clean_cell(s).lower()
    s = re.sub(r"[^\w]+", " ", s, flags=re.UNICODE)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _build_header_index_map(headers: List[str]) -> Dict[str, int]:
    norm_headers = [_norm_header(h) for h in headers]
    field_to_idx: Dict[str, int] = {}

    for field, synonyms in HEADER_SYNONYMS.items():
        syn_norm = {_norm_header(x) for x in synonyms}

        for i, h in enumerate(norm_headers):
            if h in syn_norm:
                field_to_idx[field] = i
                break

        if field not in field_to_idx:
            for i, h in enumerate(norm_headers):
                for sn in syn_norm:
                    if sn and sn in h:
                        field_to_idx[field] = i
                        break
                if field in field_to_idx:
                    break

    return field_to_idx


def _canon_currency(s: str) -> Optional[str]:
    t = _clean_cell(s).upper()
    if t in ALLOWED_CURRENCIES:
        return t
    return None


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
    start_row_1based: int = 7,
    start_col_letter: str = "B",
    end_col_letter: str = "P",
) -> Dict[str, Any]:
    """
    Template-based deterministic extractor for B7..P.

    Notes:
      - ad_system is not validated against a whitelist; row is taken if ad_system is non-empty.
      - goal is extracted as-is (no dictionary validation).
      - Additional columns for app/debug: J->id_1, K->id_2.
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

    start_col = col_to_idx(start_col_letter)
    end_col = col_to_idx(end_col_letter)

    header_row_idx = start_row_1based - 1
    if header_row_idx >= len(raw_rows):
        return {
            "items": [],
            "meta": {"reason": "header_row_out_of_range", "header_row_idx": header_row_idx},
            "warnings": [f"Строка заголовков {start_row_1based} отсутствует во входных данных."],
        }

    window_rows: List[List[str]] = []
    for r in raw_rows[header_row_idx:]:
        r_clean = [_clean_cell(x) for x in r]
        if len(r_clean) <= end_col:
            r_clean = r_clean + [""] * (end_col + 1 - len(r_clean))
        window_rows.append(r_clean[start_col : end_col + 1])

    headers = _pad_to_len(window_rows[0], end_col - start_col + 1)
    meta["header_row_1based"] = start_row_1based
    meta["window_cols"] = f"{start_col_letter}:{end_col_letter}"
    meta["headers_preview"] = headers[:12]

    header_map = _build_header_index_map(headers)
    meta["header_map"] = header_map

    def idx_for(field: str) -> int:
        if field in header_map:
            return header_map[field]
        return FALLBACK_OFFSETS[field]

    data_rows = window_rows[1:]
    meta["raw_data_row_count"] = len(data_rows)

    items: List[Dict[str, Any]] = []
    skipped_rows = 0

    for i, row in enumerate(data_rows):
        row = _pad_to_len(row, len(headers))

        raw_ad = row[idx_for("ad_system")] if idx_for("ad_system") < len(row) else ""
        ad_system = _clean_cell(raw_ad)
        if not ad_system:
            skipped_rows += 1
            continue

        row_warnings: List[str] = []

        raw_format = row[idx_for("format")] if idx_for("format") < len(row) else ""
        fmt = _clean_cell(raw_format) or None

        raw_goal = row[idx_for("goal")] if idx_for("goal") < len(row) else ""
        goal = _clean_cell(raw_goal) or None

        audience = _clean_cell(row[idx_for("audience")]) if idx_for("audience") < len(row) else ""
        geo = _clean_cell(row[idx_for("geo")]) if idx_for("geo") < len(row) else ""

        raw_start = row[idx_for("start_date")] if idx_for("start_date") < len(row) else ""
        start_date, w1 = _parse_date_to_iso(raw_start)
        if w1:
            row_warnings.append(w1)

        raw_end = row[idx_for("end_date")] if idx_for("end_date") < len(row) else ""
        end_date, w2 = _parse_date_to_iso(raw_end)
        if w2:
            row_warnings.append(w2)

        raw_extra = row[idx_for("extra_notes")] if idx_for("extra_notes") < len(row) else ""
        extra_notes = _clean_cell(raw_extra) or None

        raw_id1 = row[idx_for("id_1")] if idx_for("id_1") < len(row) else ""
        id_1 = _clean_cell(raw_id1) or None

        raw_id2 = row[idx_for("id_2")] if idx_for("id_2") < len(row) else ""
        id_2 = _clean_cell(raw_id2) or None

        raw_currency = row[idx_for("currency")] if idx_for("currency") < len(row) else ""
        currency = _canon_currency(raw_currency)
        if raw_currency and not currency:
            row_warnings.append(f"Неизвестная валюта: '{raw_currency}'.")

        raw_budget = row[idx_for("budget")] if idx_for("budget") < len(row) else ""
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
                "extra_notes": extra_notes,
                "id_1": id_1,
                "id_2": id_2,
                "warnings": row_warnings,
                "source": {
                    "row_1based": start_row_1based + 1 + i,
                    "raw_ad_system": raw_ad,
                    "raw_goal": raw_goal,
                    "raw_start_date": raw_start,
                    "raw_end_date": raw_end,
                    "raw_audience": row[idx_for("audience")] if idx_for("audience") < len(row) else "",
                    "raw_geo": row[idx_for("geo")] if idx_for("geo") < len(row) else "",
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
        warnings.append("Не удалось извлечь ни одной строки (проверь, что в столбце B заполнены рекламные системы).")

    return {"items": items, "meta": meta, "warnings": warnings}
