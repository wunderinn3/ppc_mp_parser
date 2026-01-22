import os
from typing import Dict, Any, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]


def _build_service():
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path:
        raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS is not set in .env")

    credentials = service_account.Credentials.from_service_account_file(
        creds_path, scopes=SCOPES
    )
    return build("sheets", "v4", credentials=credentials)


def get_sheet_title_by_gid(spreadsheet_id: str, gid: int) -> str:
    """
    Resolve sheet tab title by gid (sheetId in Sheets API).
    """
    service = _build_service()
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()

    for s in meta.get("sheets", []):
        props = s.get("properties", {})
        if props.get("sheetId") == gid:
            return props.get("title")

    available = [
        (s.get("properties", {}).get("title"), s.get("properties", {}).get("sheetId"))
        for s in meta.get("sheets", [])
    ]
    raise RuntimeError(f"Не найдена вкладка с gid={gid}. Доступные вкладки: {available}")


def load_sheet_values(
    spreadsheet_id: str,
    sheet_name: Optional[str] = None,
    cell_range: str = "A1:ZZ200",
) -> Dict[str, Any]:
    """
    Returns:
      {
        "sheet_name": str,
        "values": List[List[str]]
      }
    """
    service = _build_service()

    if sheet_name is None:
        meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheet_name = meta["sheets"][0]["properties"]["title"]

    range_name = f"{sheet_name}!{cell_range}"
    resp = (
        service.spreadsheets()
        .values()
        .get(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueRenderOption="FORMATTED_VALUE",
        )
        .execute()
    )

    values = resp.get("values", [])
    return {"sheet_name": sheet_name, "values": values}
