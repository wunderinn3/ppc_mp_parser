import argparse
import json
from dotenv import load_dotenv

from gsheets_url import parse_gsheets_url
from sheets_loader import load_sheet_values, get_sheet_title_by_gid
from normalize_table_template import normalize_table_template


def _title_case_ru(s: str | None) -> str | None:
    if not s:
        return None
    t = s.strip()
    if not t:
        return None
    return t[:1].upper() + t[1:]


def _format_budget(value, currency) -> str:
    v = "null" if value is None else str(value)
    c = "null" if currency is None else str(currency)
    return f"{v} {c}".strip()


def format_items_as_user_text(items: list[dict]) -> str:
    lines: list[str] = []
    for it in items:
        ad_system = it.get("ad_system")
        fmt = it.get("format")
        goal = _title_case_ru(it.get("goal"))
        start_date = it.get("start_date")
        end_date = it.get("end_date")
        audience = it.get("audience")
        geo = it.get("geo")
        budget = it.get("budget") or {}
        budget_text = _format_budget(budget.get("value"), budget.get("currency"))

        lines.append(f"▻ Рекламная система: {ad_system if ad_system else 'null'}")
        lines.append(f"  • Формат: {fmt if fmt else 'null'}")
        lines.append(f"  • Цель: {goal if goal else 'null'}")
        lines.append(f"  • Дата старта: {start_date if start_date else 'null'}")
        lines.append(f"  • Дата окончания: {end_date if end_date else 'null'}")
        lines.append(f"  • Настройки: {audience if audience else 'null'}")
        lines.append(f"  • Гео: {geo if geo else 'null'}")
        lines.append(f"  • Бюджет: {budget_text}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def to_user_items(full_out: dict) -> list[dict]:
    items = full_out.get("items", [])
    out: list[dict] = []
    for it in items:
        out.append(
            {
                "ad_system": it.get("ad_system"),
                "format": it.get("format"),
                "goal": it.get("goal"),
                "start_date": it.get("start_date"),
                "end_date": it.get("end_date"),
                "audience": it.get("audience"),
                "geo": it.get("geo"),
                "budget": {
                    "value": (it.get("budget") or {}).get("value"),
                    "currency": (it.get("budget") or {}).get("currency"),
                },
            }
        )
    return out


def to_app_items(full_out: dict) -> list[dict]:
    """
    Application projection: only primary fields per ad system.
    """
    items = full_out.get("items", [])
    out: list[dict] = []
    for it in items:
        budget = it.get("budget") or {}
        out.append(
            {
                "ad_system": it.get("ad_system"),
                "goal": it.get("goal"),
                "start_date": it.get("start_date"),
                "end_date": it.get("end_date"),
                "audience": it.get("audience"),
                "geo": it.get("geo"),
                "budget": {
                    "value": budget.get("value"),
                    "currency": budget.get("currency"),
                },
                "id_1": it.get("id_1"),
                "id_2": it.get("id_2"),
            }
        )
    return out


def to_log_items(full_out: dict) -> list[dict]:
    """
    Technical projection: required columns + debug (warnings/source).
    """
    items = full_out.get("items", [])
    out: list[dict] = []
    for it in items:
        budget = it.get("budget") or {}
        src = it.get("source") or {}

        out.append(
            {
                "ad_system": it.get("ad_system"),
                "goal": it.get("goal"),
                "start_date": it.get("start_date"),
                "end_date": it.get("end_date"),
                "audience": it.get("audience"),
                "geo": it.get("geo"),
                "budget": {
                    "value": budget.get("value"),
                    "currency": budget.get("currency"),
                },
                "id_1": it.get("id_1"),
                "id_2": it.get("id_2"),
                "warnings": it.get("warnings", []),
                "source": {
                    "row_1based": src.get("row_1based"),
                    "raw_ad_system": src.get("raw_ad_system"),
                    "raw_goal": src.get("raw_goal"),
                    "raw_start_date": src.get("raw_start_date"),
                    "raw_end_date": src.get("raw_end_date"),
                    "raw_audience": src.get("raw_audience"),
                    "raw_geo": src.get("raw_geo"),
                    "raw_budget": src.get("raw_budget"),
                    "raw_currency": src.get("raw_currency"),
                    "raw_id_1": src.get("raw_id_1"),
                    "raw_id_2": src.get("raw_id_2"),
                },
            }
        )
    return out


def run_user(url: str) -> None:
    spreadsheet_id, gid = parse_gsheets_url(url)
    sheet_title = get_sheet_title_by_gid(spreadsheet_id, gid)

    data = load_sheet_values(spreadsheet_id, sheet_title, "A1:ZZ200")
    full_out = normalize_table_template(data["values"])

    user_items = to_user_items(full_out)
    print(format_items_as_user_text(user_items))


def run_app(url: str) -> None:
    spreadsheet_id, gid = parse_gsheets_url(url)
    sheet_title = get_sheet_title_by_gid(spreadsheet_id, gid)

    data = load_sheet_values(spreadsheet_id, sheet_title, "A1:ZZ200")
    full_out = normalize_table_template(data["values"])

    app = {"items": to_app_items(full_out)}
    print(json.dumps(app, ensure_ascii=False, indent=2))


def run_log(url: str) -> None:
    spreadsheet_id, gid = parse_gsheets_url(url)
    sheet_title = get_sheet_title_by_gid(spreadsheet_id, gid)

    data = load_sheet_values(spreadsheet_id, sheet_title, "A1:ZZ200")
    full_out = normalize_table_template(data["values"])

    tech = {
        "input": {
            "url": url,
            "spreadsheet_id": spreadsheet_id,
            "gid": gid,
            "sheet_name": sheet_title,
        },
        "items": to_log_items(full_out),
        "meta": full_out.get("meta", {}),
        "warnings": full_out.get("warnings", []),
    }
    print(json.dumps(tech, ensure_ascii=False, indent=2))


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Mediaplan parser (URL-based)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_user = sub.add_parser("user", help="Human-friendly output for specialists")
    p_user.add_argument("--url", required=True, help="Google Sheets URL with gid")

    p_app = sub.add_parser("app", help="Simplified JSON output for application")
    p_app.add_argument("--url", required=True, help="Google Sheets URL with gid")

    p_log = sub.add_parser("log", help="Technical JSON output for debugging/logging")
    p_log.add_argument("--url", required=True, help="Google Sheets URL with gid")

    args = parser.parse_args()

    if args.cmd == "user":
        run_user(args.url)
    elif args.cmd == "app":
        run_app(args.url)
    elif args.cmd == "log":
        run_log(args.url)
    else:
        raise RuntimeError("Unknown command")


if __name__ == "__main__":
    main()
