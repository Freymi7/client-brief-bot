from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import aiohttp


@dataclass(frozen=True)
class AirtableConfig:
    api_key: str
    base_id: str
    expert_core_table: str
    audience_insights_table: str


class AirtableStorage:
    def __init__(self, cfg: AirtableConfig, session: aiohttp.ClientSession) -> None:
        self._cfg = cfg
        self._session = session

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._cfg.api_key}",
            "Content-Type": "application/json",
        }

    def _table_url(self, table_name: str) -> str:
        return f"https://api.airtable.com/v0/{self._cfg.base_id}/{table_name}"

    async def _find_record_id_by_user_id(self, table_name: str, user_id: int) -> Optional[str]:
        url = self._table_url(table_name)
        params = {"filterByFormula": f"{{user_id}}={user_id}", "maxRecords": 1}
        async with self._session.get(url, headers=self._headers(), params=params) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable error {resp.status}: {data}")
            records = data.get("records", [])
            if not records:
                return None
            return records[0]["id"]

    async def get_onboarding_seen(self, user_id: int) -> Optional[bool]:
        record_id = await self._find_record_id_by_user_id(self._cfg.expert_core_table, user_id)
        if record_id is None:
            return None

        url = f"{self._table_url(self._cfg.expert_core_table)}/{record_id}"
        async with self._session.get(url, headers=self._headers()) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable read error {resp.status}: {data}")
            fields = data.get("fields", {})
            if "onboarding_seen" not in fields:
                return None
            return bool(fields.get("onboarding_seen"))

    async def get_expert_core_fields(self, user_id: int) -> Optional[Dict[str, Any]]:
        record_id = await self._find_record_id_by_user_id(self._cfg.expert_core_table, user_id)
        if record_id is None:
            return None

        url = f"{self._table_url(self._cfg.expert_core_table)}/{record_id}"
        async with self._session.get(url, headers=self._headers()) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable read error {resp.status}: {data}")
            return data.get("fields", {})

    async def get_audience_insights_fields(self, user_id: int) -> Optional[Dict[str, Any]]:
        record_id = await self._find_record_id_by_user_id(
            self._cfg.audience_insights_table, user_id
        )
        if record_id is None:
            return None

        url = f"{self._table_url(self._cfg.audience_insights_table)}/{record_id}"
        async with self._session.get(url, headers=self._headers()) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable read error {resp.status}: {data}")
            return data.get("fields", {})

    async def set_onboarding_seen(self, user_id: int) -> None:
        await self.upsert_expert_core(user_id=user_id, fields={"onboarding_seen": True})

    async def upsert_expert_core(self, user_id: int, fields: Dict[str, Any]) -> None:
        await self._upsert(self._cfg.expert_core_table, user_id, fields)

    async def upsert_audience_insights(self, user_id: int, fields: Dict[str, Any]) -> None:
        await self._upsert(self._cfg.audience_insights_table, user_id, fields)

    async def _upsert(self, table_name: str, user_id: int, fields: Dict[str, Any]) -> None:
        record_id = await self._find_record_id_by_user_id(table_name, user_id)
        url = self._table_url(table_name)
        payload = {"fields": {"user_id": user_id, **fields}}

        if record_id is None:
            async with self._session.post(url, headers=self._headers(), json=payload) as resp:
                data = await resp.json()
                if resp.status >= 400:
                    raise RuntimeError(f"Airtable create error {resp.status}: {data}")
                return

        patch_url = f"{url}/{record_id}"
        async with self._session.patch(patch_url, headers=self._headers(), json=payload) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable update error {resp.status}: {data}")
