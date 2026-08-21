from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import List, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build


@dataclass(frozen=True)
class GoogleSheetsConfig:
    service_account_file: str
    drive_folder_id: Optional[str] = None


class GoogleSheetsStorage:
    def __init__(self, cfg: GoogleSheetsConfig) -> None:
        self._cfg = cfg

    def _build_creds(self):
        scopes = [
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/spreadsheets",
        ]
        return service_account.Credentials.from_service_account_file(
            self._cfg.service_account_file,
            scopes=scopes,
        )

    async def create_public_sheet(self, *, title: str, values: List[List[str]]) -> str:
        def _sync_create() -> str:
            creds = self._build_creds()
            sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
            drive = build("drive", "v3", credentials=creds, cache_discovery=False)

            body = {"properties": {"title": title}}

            spreadsheet = (
                sheets.spreadsheets()
                .create(body=body, fields="spreadsheetId")
                .execute()
            )
            spreadsheet_id = spreadsheet["spreadsheetId"]

            if self._cfg.drive_folder_id:
                drive.files().update(
                    fileId=spreadsheet_id,
                    addParents=self._cfg.drive_folder_id,
                    fields="id, parents",
                ).execute()

            drive.permissions().create(
                fileId=spreadsheet_id,
                body={"type": "anyone", "role": "reader"},
                fields="id",
            ).execute()

            sheets.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range="A1",
                valueInputOption="RAW",
                body={"values": values},
            ).execute()

            return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"

        return await asyncio.to_thread(_sync_create)


class NullGoogleSheetsStorage(GoogleSheetsStorage):
    def __init__(self) -> None:
        pass

    async def create_public_sheet(self, *, title: str, values: List[List[str]]) -> str:
        raise RuntimeError(
            "Google Sheets не налаштовано. Додай GOOGLE_SERVICE_ACCOUNT_FILE в .env і увімкни Sheets/Drive API."
        )
