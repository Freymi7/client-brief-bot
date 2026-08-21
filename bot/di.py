import aiohttp

from bot.config import settings
from bot.storage.airtable import AirtableConfig, AirtableStorage
from bot.storage.google_sheets import GoogleSheetsConfig, GoogleSheetsStorage, NullGoogleSheetsStorage
from bot.storage.redis_kv import NullRedisKV, RedisKV, RedisKVConfig


async def build_airtable(session: aiohttp.ClientSession) -> AirtableStorage:
    cfg = AirtableConfig(
        api_key=settings.airtable_api_key,
        base_id=settings.airtable_base_id,
        expert_core_table=settings.airtable_table_expert_core,
        audience_insights_table=settings.airtable_table_audience_insights,
    )
    return AirtableStorage(cfg=cfg, session=session)


async def build_redis_kv() -> RedisKV:
    if not settings.upstash_redis_rest_url or not settings.upstash_redis_rest_token:
        return NullRedisKV()

    cfg = RedisKVConfig(
        url=settings.upstash_redis_rest_url,
        token=settings.upstash_redis_rest_token,
        prefix=settings.redis_prefix,
    )
    return RedisKV(cfg=cfg)


async def build_google_sheets() -> GoogleSheetsStorage:
    if not settings.google_service_account_file:
        return NullGoogleSheetsStorage()
    cfg = GoogleSheetsConfig(
        service_account_file=settings.google_service_account_file,
        drive_folder_id=settings.google_drive_folder_id,
    )
    return GoogleSheetsStorage(cfg=cfg)
