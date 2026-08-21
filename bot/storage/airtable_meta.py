from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import aiohttp


@dataclass(frozen=True)
class AirtableMetaConfig:
    api_key: str
    base_id: str


class AirtableMeta:
    def __init__(self, cfg: AirtableMetaConfig, session: aiohttp.ClientSession) -> None:
        self._cfg = cfg
        self._session = session

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._cfg.api_key}",
            "Content-Type": "application/json",
        }

    def _tables_url(self) -> str:
        return f"https://api.airtable.com/v0/meta/bases/{self._cfg.base_id}/tables"

    async def list_tables(self) -> List[Dict[str, Any]]:
        url = self._tables_url()
        async with self._session.get(url, headers=self._headers()) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable metadata list tables error {resp.status}: {data}")
            return data.get("tables", [])

    async def create_table(self, name: str, fields: List[Dict[str, Any]]) -> Dict[str, Any]:
        url = self._tables_url()
        payload = {"name": name, "fields": fields}
        async with self._session.post(url, headers=self._headers(), json=payload) as resp:
            data = await resp.json()
            if resp.status >= 400:
                raise RuntimeError(f"Airtable metadata create table error {resp.status}: {data}")
            return data


def _field_spec_text(name: str) -> Dict[str, Any]:
    return {"name": name, "type": "singleLineText"}


def _field_spec_long_text(name: str) -> Dict[str, Any]:
    return {"name": name, "type": "multilineText"}


def _field_spec_number(name: str) -> Dict[str, Any]:
    return {"name": name, "type": "number", "options": {"precision": 0}}


def required_schema_variant_b() -> Dict[str, List[Dict[str, Any]]]:
    # Minimal schema for MVP quick profile save
    return {
        "Expert_Core": [
            _field_spec_number("user_id"),
            _field_spec_text("expert_niche"),
            _field_spec_text("expert_product"),
            _field_spec_text("expert_goal"),
            _field_spec_text("expert_superpower"),
        ],
        "Audience_Insights": [
            _field_spec_number("user_id"),
            _field_spec_text("target_segment"),
            _field_spec_long_text("target_pains_text"),
        ],
        "Scenario_Builder": [
            _field_spec_number("user_id"),
            _field_spec_text("topic"),
            _field_spec_long_text("script_text"),
        ],
    }


async def ensure_schema(meta: AirtableMeta) -> None:
    required = required_schema_variant_b()
    tables = await meta.list_tables()
    existing_by_name = {t.get("name"): t for t in tables}

    for table_name, fields in required.items():
        if table_name in existing_by_name:
            continue
        await meta.create_table(table_name, fields)
