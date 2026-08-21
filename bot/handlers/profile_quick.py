import json
import asyncio
from pathlib import Path
from typing import Any, Dict, Optional

import aiohttp

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import settings
from bot.keyboards import (
    after_profile_saved_kb,
    confirm_profile_kb,
    deep_confirm_kb,
    deep_edit_menu_kb,
    deep_method_kb,
    edit_menu_kb,
    master_confirm_kb,
    master_edit_menu_kb,
    master_parser_done_kb,
    main_reply_kb,
)
from bot.states import DeepProfileStates, MasterParserStates, QuickProfileStates
from bot.storage.airtable import AirtableStorage
from bot.storage.redis_kv import RedisKV


router = Router()


QUESTIONS = {
    "expert_niche": "Ніша: (Приклад: Автоматизація бізнесу та ШІ)",
    "expert_product": "Основний продукт: (Приклад: Підписка на платформу $30-50)",
    "expert_goal": "Ціль контенту: (Приклад: Продаж підписки)",
    "target_segment": "Цільова аудиторія (ЦА): (Приклад: Експерти та соло-кріейтори, які виснажені рутиною)",
    "expert_superpower": "Суперсила: (Приклад: Запуск контент-машини за 1 годину)",
    "target_pains_text": "Основні болі (напиши 2-3): (Приклад: Злив грошей на маркетологів, хаос, брак часу)",
}

ORDER = [
    "expert_niche",
    "expert_product",
    "expert_goal",
    "target_segment",
    "expert_superpower",
    "target_pains_text",
]


def _summary_text(data: Dict[str, str]) -> str:
    return (
        "Круто! Я зібрав твій базовий профіль. Перевір, чи все правильно, щоб сценарії не були \"водою\":\n\n"
        f"📌 Ніша: {data.get('expert_niche','')}\n"
        f"📌 Продукт: {data.get('expert_product','')}\n"
        f"📌 Ціль: {data.get('expert_goal','')}\n"
        f"📌 Твоя ЦА: {data.get('target_segment','')}\n"
        f"📌 Суперсила: {data.get('expert_superpower','')}\n"
        f"📌 Болі клієнтів: {data.get('target_pains_text','')}"
    )


DEEP_FIELDS_ORDER = [
    "expert_archetype",
    "expert_tov",
    "target_inner_dialogue",
    "target_desired_state",
    "target_fears",
    "emotional_traps",
    "action_triggers",
]

DEEP_FIELD_LABELS = {
    "expert_archetype": "🎭 Архетип",
    "expert_tov": "📢 Tone of Voice",
    "target_inner_dialogue": "💬 Внутрішній діалог",
    "target_desired_state": "🌈 Точка Б (бажаний стан)",
    "target_fears": "😨 Страхи",
    "emotional_traps": "⛓️ Пастки поведінки",
    "action_triggers": "⚡️ Тригери до дії",
}


def _deep_summary_text(data: Dict[str, str]) -> str:
    lines = [
        "Ось як я бачу твій бренд (діп-аналіз) 👇\n",
    ]
    for idx, key in enumerate(DEEP_FIELDS_ORDER, start=1):
        label = DEEP_FIELD_LABELS.get(key, key)
        val = (data.get(key) or "").strip()
        lines.append(f"{idx}. {label}: {val}")
    return "\n".join(lines)


def _merge_profile_cache(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in updates.items():
        merged[k] = v
    return merged


def _load_deep_autofill_prompt() -> str:
    path = Path(__file__).resolve().parents[2] / "prompts" / "02_deep_autofill.json.md"
    return path.read_text(encoding="utf-8")


_DEEP_PROMPT_CACHE: Optional[str] = None


def _load_master_parser_prompt() -> str:
    path = Path(__file__).resolve().parents[2] / "prompts" / "03_master_parser.json.md"
    return path.read_text(encoding="utf-8")


_MASTER_PARSER_PROMPT_CACHE: Optional[str] = None


async def _openai_chat_json(
    session: aiohttp.ClientSession,
    *,
    api_key: str,
    model: str,
    user_content: str,
) -> Dict[str, Any]:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with session.post(url, headers=headers, json=payload) as resp:
        data = await resp.json()
        if resp.status >= 400:
            raise RuntimeError(f"OpenAI error {resp.status}: {data}")

    content = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not content:
        raise RuntimeError("OpenAI returned empty content")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"OpenAI returned non-JSON: {content[:200]}") from e
    if not isinstance(parsed, dict):
        raise RuntimeError("OpenAI returned non-object JSON")
    return parsed


def _format_prompt(prompt_template: str, base: Dict[str, str]) -> str:
    text = prompt_template
    for k, v in base.items():
        text = text.replace("{{" + k + "}}", v or "")
    return text


def _profile_cache_key(user_id: int) -> str:
    return f"profile:cache:{user_id}"


def _display(v: Any) -> str:
    s = str(v or "").strip()
    return s if s else "—"


def _master_summary_text(data: Dict[str, Any]) -> str:
    order = [
        ("expert_niche", "📌 Ніша"),
        ("expert_product", "📌 Продукт"),
        ("expert_goal", "📌 Ціль"),
        ("target_segment", "📌 Твоя ЦА"),
        ("expert_superpower", "📌 Суперсила"),
        ("target_pains_text", "📌 Болі клієнтів"),
        ("expert_archetype", "🎭 Архетип"),
        ("expert_tov", "📢 Tone of Voice"),
        ("target_inner_dialogue", "💬 Внутрішній діалог"),
        ("target_desired_state", "🌈 Точка Б"),
        ("target_fears", "😨 Страхи"),
        ("emotional_traps", "⛓️ Пастки поведінки"),
        ("action_triggers", "⚡️ Тригери до дії"),
    ]
    lines = ["Ось що я зібрав з твоєї розпаковки 👇\n"]
    for k, label in order:
        lines.append(f"{label}: {_display(data.get(k))}")
    return "\n".join(lines)


async def _stale_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer(
        "Цей вибір вже не актуальний ✅\n\nДай відповідь на поточне питання нижче або натисни ▶️ continue.",
        show_alert=True,
    )


def _ui_msg_key(user_id: int, name: str) -> str:
    return f"ui:last_msg:{name}:{user_id}"


def _last_bot_msg_key(user_id: int) -> str:
    return f"ui:last_bot_msg:{user_id}"


async def _is_stale_ui(callback: CallbackQuery, redis_kv: RedisKV, name: str) -> bool:
    expected = await redis_kv.get_int(_last_bot_msg_key(callback.from_user.id))
    current = callback.message.message_id if callback.message else None
    if expected is None or current is None:
        return False
    if current != expected:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nВикористай актуальний екран нижче.",
            show_alert=True,
        )
        return True
    return False


@router.callback_query(lambda c: c.data == "profile:mode:quick")
async def start_quick(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    current = await state.get_state()
    if current:
        await _stale_callback(callback, state)
        return

    if await _is_stale_ui(callback, redis_kv, "profile_mode"):
        return

    await state.clear()
    await state.set_state(QuickProfileStates.expert_niche)
    await callback.message.answer("✅ Обрано: ⚡️ Швидко")
    q_msg = await callback.message.answer(QUESTIONS["expert_niche"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), q_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:edit_profile")
async def menu_edit_profile(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
    airtable: AirtableStorage,
) -> None:
    current = await state.get_state()
    if current:
        await _stale_callback(callback, state)
        return

    if await _is_stale_ui(callback, redis_kv, "main_menu"):
        return

    user_id = callback.from_user.id

    cached: Dict[str, Any] = {}
    try:
        raw = await redis_kv.get_str(_profile_cache_key(user_id))
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                cached = parsed
    except Exception:
        cached = {}

    if not cached:
        core = await airtable.get_expert_core_fields(user_id) or {}
        aud = await airtable.get_audience_insights_fields(user_id) or {}
        cached = {
            "expert_niche": str(core.get("expert_niche", "") or ""),
            "expert_product": str(core.get("expert_product", "") or ""),
            "expert_goal": str(core.get("expert_goal", "") or ""),
            "expert_superpower": str(core.get("expert_superpower", "") or ""),
            "expert_archetype": str(core.get("expert_archetype", "") or ""),
            "expert_tov": str(core.get("expert_tov", "") or ""),
            "target_segment": str(aud.get("target_segment", "") or ""),
            "target_pains_text": str(aud.get("target_pains_text", "") or ""),
            "target_inner_dialogue": str(aud.get("target_inner_dialogue", "") or ""),
            "target_desired_state": str(aud.get("target_desired_state", "") or ""),
            "target_fears": str(aud.get("target_fears", "") or ""),
            "emotional_traps": str(aud.get("emotional_traps", "") or ""),
            "action_triggers": str(aud.get("action_triggers", "") or ""),
        }

    # Open the same preview/edit/save cycle as Master-Parser for full profile editing
    await state.clear()
    await state.update_data(master_profile=cached)
    await state.set_state(MasterParserStates.preview)

    preview_msg = await callback.message.answer(
        _master_summary_text(cached),
        reply_markup=master_confirm_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "parser_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:deep:method:parser")
async def deep_master_parser_entry(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "profile_mode"):
        return

    current = await state.get_state()
    if current != DeepProfileStates.method_select.state:
        await _stale_callback(callback, state)
        return

    await state.clear()
    await state.update_data(parser_buffer=[])
    await state.set_state(MasterParserStates.collecting)

    msg = await callback.message.answer(
        "Кидай сюди всю інформацію про себе, свій продукт та клієнтів.\n"
        "Можеш писати текстом кількома повідомленнями.\n\n"
        "Коли закінчиш — натисни кнопку нижче 👇",
        reply_markup=master_parser_done_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "parser_collect"), msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.message(MasterParserStates.collecting)
async def master_parser_collect(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    buf = data.get("parser_buffer")
    if not isinstance(buf, list):
        buf = []
    text = (message.text or "").strip()
    if text:
        buf.append(text)
        await state.update_data(parser_buffer=buf)


@router.callback_query(lambda c: c.data == "profile:parser:analyze")
async def master_parser_analyze(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
    session: aiohttp.ClientSession,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "parser_collect"):
        return

    current = await state.get_state()
    if current != MasterParserStates.collecting.state:
        await _stale_callback(callback, state)
        return

    if settings.openai_api_key is None:
        await callback.answer("OpenAI ключ не налаштовано", show_alert=True)
        return

    data = await state.get_data()
    buf = data.get("parser_buffer")
    if not isinstance(buf, list):
        buf = []
    raw_text = "\n\n".join(str(x) for x in buf if str(x).strip())
    if not raw_text.strip():
        await callback.answer("Надішли текст для аналізу.", show_alert=True)
        return

    global _MASTER_PARSER_PROMPT_CACHE
    if _MASTER_PARSER_PROMPT_CACHE is None:
        _MASTER_PARSER_PROMPT_CACHE = _load_master_parser_prompt()

    prompt = _MASTER_PARSER_PROMPT_CACHE.replace("{{raw_text}}", raw_text)
    try:
        parsed = await _openai_chat_json(
            session,
            api_key=settings.openai_api_key,
            model=settings.openai_model_mini,
            user_content=prompt,
        )
    except Exception:
        await callback.answer("Не вийшло проаналізувати. Спробуй ще раз.", show_alert=True)
        return

    profile: Dict[str, Any] = {}
    allowed = {
        "expert_niche",
        "expert_product",
        "expert_goal",
        "target_segment",
        "expert_superpower",
        "target_pains_text",
        "expert_archetype",
        "expert_tov",
        "target_inner_dialogue",
        "target_desired_state",
        "target_fears",
        "emotional_traps",
        "action_triggers",
    }
    for k in allowed:
        profile[k] = str(parsed.get(k, "") or "").strip()

    await state.update_data(master_profile=profile)
    await state.set_state(MasterParserStates.preview)

    preview_msg = await callback.message.answer(_master_summary_text(profile), reply_markup=master_confirm_kb())
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "parser_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:parser:preview")
async def master_parser_preview(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "parser_edit_menu"):
        return

    current = await state.get_state()
    if current and current != MasterParserStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    profile = data.get("master_profile")
    if not isinstance(profile, dict):
        profile = {}

    await state.set_state(MasterParserStates.preview)
    preview_msg = await callback.message.answer(
        _master_summary_text(profile),
        reply_markup=master_confirm_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "parser_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:parser:edit")
async def master_parser_edit_menu(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "parser_preview"):
        return

    current = await state.get_state()
    if current != MasterParserStates.preview.state:
        await _stale_callback(callback, state)
        return

    await state.set_state(MasterParserStates.edit_menu)
    edit_msg = await callback.message.answer(
        "Який пункт уточнимо? Натисни кнопку:",
        reply_markup=master_edit_menu_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "parser_edit_menu"), edit_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), edit_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("profile:parser:edit_field:"))
async def master_parser_choose_edit_field(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "parser_edit_menu"):
        return

    current = await state.get_state()
    if current != MasterParserStates.edit_menu.state:
        await _stale_callback(callback, state)
        return

    field = callback.data.split(":", maxsplit=3)[3]
    data = await state.get_data()
    profile = data.get("master_profile")
    if not isinstance(profile, dict):
        profile = {}

    current_val = str(profile.get(field, "") or "")
    await state.update_data(_master_editing_field=field)
    await state.set_state(MasterParserStates.edit_field)

    msg = await callback.message.answer(
        f"Зараз: {current_val}\n\nНапиши нове значення:",
        reply_markup=main_reply_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.message(MasterParserStates.edit_field)
async def master_parser_apply_edit(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    data = await state.get_data()
    field = data.get("_master_editing_field")
    profile = data.get("master_profile")
    if not isinstance(profile, dict):
        profile = {}

    if not field:
        await state.set_state(MasterParserStates.preview)
        preview = await message.answer(_master_summary_text(profile), reply_markup=master_confirm_kb())
        try:
            await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), preview.message_id)
        except Exception:
            pass
        return

    profile[str(field)] = (message.text or "").strip()
    await state.update_data(master_profile=profile)
    await state.set_state(MasterParserStates.preview)
    preview = await message.answer(_master_summary_text(profile), reply_markup=master_confirm_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), preview.message_id)
    except Exception:
        pass


@router.callback_query(lambda c: c.data == "profile:parser:save")
async def master_parser_save(
    callback: CallbackQuery,
    state: FSMContext,
    airtable: AirtableStorage,
    redis_kv: RedisKV,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "parser_preview"):
        return

    current = await state.get_state()
    if current != MasterParserStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    profile = data.get("master_profile")
    if not isinstance(profile, dict):
        profile = {}

    user_id = callback.from_user.id

    expert_core_fields = {
        "expert_niche": str(profile.get("expert_niche", "") or ""),
        "expert_product": str(profile.get("expert_product", "") or ""),
        "expert_goal": str(profile.get("expert_goal", "") or ""),
        "expert_superpower": str(profile.get("expert_superpower", "") or ""),
        "expert_archetype": str(profile.get("expert_archetype", "") or ""),
        "expert_tov": str(profile.get("expert_tov", "") or ""),
    }
    audience_fields = {
        "target_segment": str(profile.get("target_segment", "") or ""),
        "target_pains_text": str(profile.get("target_pains_text", "") or ""),
        "target_inner_dialogue": str(profile.get("target_inner_dialogue", "") or ""),
        "target_desired_state": str(profile.get("target_desired_state", "") or ""),
        "target_fears": str(profile.get("target_fears", "") or ""),
        "emotional_traps": str(profile.get("emotional_traps", "") or ""),
        "action_triggers": str(profile.get("action_triggers", "") or ""),
    }

    await airtable.upsert_expert_core(user_id=user_id, fields=expert_core_fields)
    await airtable.upsert_audience_insights(user_id=user_id, fields=audience_fields)

    try:
        await redis_kv.set_bool(f"profile_exists:{user_id}", True)
        await redis_kv.set_str(_profile_cache_key(user_id), json.dumps(profile, ensure_ascii=False))
    except Exception:
        pass

    await state.clear()
    done_msg = await callback.message.answer(
        "✅ Готово! Профіль збережено в базу 💾",
        reply_markup=main_reply_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), done_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:mode:deep")
async def deep_entry(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
    airtable: AirtableStorage,
) -> None:
    current = await state.get_state()
    if current:
        await _stale_callback(callback, state)
        return

    if await _is_stale_ui(callback, redis_kv, "profile_mode"):
        return

    user_id = callback.from_user.id

    cached_profile: Dict[str, Any] = {}
    try:
        raw = await redis_kv.get_str(_profile_cache_key(user_id))
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                cached_profile = parsed
    except Exception:
        cached_profile = {}

    if cached_profile:
        base = {
            "expert_niche": str(cached_profile.get("expert_niche", "") or ""),
            "expert_product": str(cached_profile.get("expert_product", "") or ""),
            "expert_goal": str(cached_profile.get("expert_goal", "") or ""),
            "target_segment": str(cached_profile.get("target_segment", "") or ""),
            "expert_superpower": str(cached_profile.get("expert_superpower", "") or ""),
            "target_pains_text": str(cached_profile.get("target_pains_text", "") or ""),
        }
    else:
        core, aud = await asyncio.gather(
            airtable.get_expert_core_fields(user_id),
            airtable.get_audience_insights_fields(user_id),
        )
        base = {
            "expert_niche": str((core or {}).get("expert_niche", "") or ""),
            "expert_product": str((core or {}).get("expert_product", "") or ""),
            "expert_goal": str((core or {}).get("expert_goal", "") or ""),
            "target_segment": str((aud or {}).get("target_segment", "") or ""),
            "expert_superpower": str((core or {}).get("expert_superpower", "") or ""),
            "target_pains_text": str((aud or {}).get("target_pains_text", "") or ""),
        }

    has_base = all((base[k] or "").strip() for k in base)
    if not has_base:
        await callback.message.answer(
            "Для 💎 глибокої розпаковки мені спочатку потрібна база. Пройдемо 6 коротких питань 👇"
        )
        await state.clear()
        await state.set_state(QuickProfileStates.expert_niche)
        q_msg = await callback.message.answer(QUESTIONS["expert_niche"], reply_markup=main_reply_kb())
        try:
            await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), q_msg.message_id)
        except Exception:
            pass
        await callback.answer()
        return

    await state.clear()
    await state.update_data(base_profile=base)
    await state.set_state(DeepProfileStates.method_select)

    value_msg = await callback.message.answer(
        "Зараз ми докрутимо профіль до ТОП-рівня: додамо архетип, Tone of Voice, внутрішній діалог клієнта, страхи, пастки й тригери.\n\n"
        "Обери формат — я підкажу по ходу 👇",
        reply_markup=deep_method_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), value_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:deep:method:auto")
async def deep_auto_method(
    callback: CallbackQuery,
    state: FSMContext,
    redis_kv: RedisKV,
    airtable: AirtableStorage,
    session: aiohttp.ClientSession,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "profile_mode"):
        return

    current = await state.get_state()
    if current != DeepProfileStates.method_select.state:
        await _stale_callback(callback, state)
        return

    if settings.openai_api_key is None:
        await callback.answer("OpenAI ключ не налаштовано", show_alert=True)
        return

    data = await state.get_data()
    base = data.get("base_profile") or {}
    if not isinstance(base, dict):
        base = {}

    # Fallback: load base from Airtable if state lost
    if not base:
        user_id = callback.from_user.id
        core = await airtable.get_expert_core_fields(user_id)
        aud = await airtable.get_audience_insights_fields(user_id)
        base = {
            "expert_niche": str((core or {}).get("expert_niche", "") or ""),
            "expert_product": str((core or {}).get("expert_product", "") or ""),
            "expert_goal": str((core or {}).get("expert_goal", "") or ""),
            "target_segment": str((aud or {}).get("target_segment", "") or ""),
            "expert_superpower": str((core or {}).get("expert_superpower", "") or ""),
            "target_pains_text": str((aud or {}).get("target_pains_text", "") or ""),
        }

    global _DEEP_PROMPT_CACHE
    if _DEEP_PROMPT_CACHE is None:
        _DEEP_PROMPT_CACHE = _load_deep_autofill_prompt()

    prompt = _format_prompt(_DEEP_PROMPT_CACHE, base)
    try:
        result = await _openai_chat_json(
            session,
            api_key=settings.openai_api_key,
            model=settings.openai_model_mini,
            user_content=prompt,
        )
    except Exception:
        await callback.answer("Не вийшло згенерувати. Спробуй ще раз.", show_alert=True)
        return

    deep_data: Dict[str, str] = {}
    for k in DEEP_FIELDS_ORDER:
        deep_data[k] = str(result.get(k, "") or "").strip()

    await state.update_data(deep_profile=deep_data)
    await state.set_state(DeepProfileStates.preview)

    preview_msg = await callback.message.answer(_deep_summary_text(deep_data), reply_markup=deep_confirm_kb())
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "deep_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:deep:preview")
async def deep_show_preview(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "deep_edit_menu"):
        return

    current = await state.get_state()
    if current and current != DeepProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    deep_data = data.get("deep_profile") or {}
    if not isinstance(deep_data, dict):
        deep_data = {}

    await state.set_state(DeepProfileStates.preview)
    preview_msg = await callback.message.answer(
        _deep_summary_text({k: str(deep_data.get(k, "") or "") for k in DEEP_FIELDS_ORDER}),
        reply_markup=deep_confirm_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "deep_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:deep:edit")
async def deep_edit_menu(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "deep_preview"):
        return

    current = await state.get_state()
    if current != DeepProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    await state.set_state(DeepProfileStates.edit_menu)
    edit_msg = await callback.message.answer(
        "Що саме підправимо? Натисни цифру:",
        reply_markup=deep_edit_menu_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "deep_edit_menu"), edit_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), edit_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("profile:deep:edit_field:"))
async def deep_choose_edit_field(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "deep_edit_menu"):
        return

    current = await state.get_state()
    if current != DeepProfileStates.edit_menu.state:
        await _stale_callback(callback, state)
        return

    field = callback.data.split(":", maxsplit=3)[3]
    if field not in DEEP_FIELDS_ORDER:
        await callback.answer()
        return

    data = await state.get_data()
    deep_data = data.get("deep_profile") or {}
    if not isinstance(deep_data, dict):
        deep_data = {}

    current_val = str(deep_data.get(field, "") or "")
    await state.update_data(_deep_editing_field=field)
    await state.set_state(DeepProfileStates.edit_field)

    label = DEEP_FIELD_LABELS.get(field, field)
    prompt = f"Добре. (Зараз: {current_val})\n\nНапиши нове значення для {label}:"
    msg = await callback.message.answer(prompt, reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.message(DeepProfileStates.edit_field)
async def deep_apply_edit(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    data = await state.get_data()
    field = data.get("_deep_editing_field")
    if field not in DEEP_FIELDS_ORDER:
        await state.set_state(DeepProfileStates.preview)
        data = await state.get_data()
        deep_data = data.get("deep_profile") or {}
        if not isinstance(deep_data, dict):
            deep_data = {}
        preview = await message.answer(
            _deep_summary_text({k: str(deep_data.get(k, "") or "") for k in DEEP_FIELDS_ORDER}),
            reply_markup=deep_confirm_kb(),
        )
        try:
            await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), preview.message_id)
        except Exception:
            pass
        return

    deep_data = data.get("deep_profile") or {}
    if not isinstance(deep_data, dict):
        deep_data = {}

    deep_data[field] = message.text.strip()
    await state.update_data(deep_profile=deep_data)
    await state.set_state(DeepProfileStates.preview)

    preview = await message.answer(
        _deep_summary_text({k: str(deep_data.get(k, "") or "") for k in DEEP_FIELDS_ORDER}),
        reply_markup=deep_confirm_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), preview.message_id)
    except Exception:
        pass


@router.callback_query(lambda c: c.data == "profile:deep:save")
async def deep_save(
    callback: CallbackQuery,
    state: FSMContext,
    airtable: AirtableStorage,
    redis_kv: RedisKV,
) -> None:
    if await _is_stale_ui(callback, redis_kv, "deep_preview"):
        return

    current = await state.get_state()
    if current != DeepProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    deep_data = data.get("deep_profile") or {}
    if not isinstance(deep_data, dict):
        deep_data = {}

    user_id = callback.from_user.id

    expert_core_fields = {
        "expert_archetype": str(deep_data.get("expert_archetype", "") or ""),
        "expert_tov": str(deep_data.get("expert_tov", "") or ""),
    }
    audience_fields = {
        "target_inner_dialogue": str(deep_data.get("target_inner_dialogue", "") or ""),
        "target_desired_state": str(deep_data.get("target_desired_state", "") or ""),
        "target_fears": str(deep_data.get("target_fears", "") or ""),
        "emotional_traps": str(deep_data.get("emotional_traps", "") or ""),
        "action_triggers": str(deep_data.get("action_triggers", "") or ""),
    }

    await airtable.upsert_expert_core(user_id=user_id, fields=expert_core_fields)
    await airtable.upsert_audience_insights(user_id=user_id, fields=audience_fields)

    try:
        cached: Dict[str, Any] = {}
        raw = await redis_kv.get_str(_profile_cache_key(user_id))
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                cached = parsed
        merged = _merge_profile_cache(cached, {**expert_core_fields, **audience_fields})
        await redis_kv.set_bool(f"profile_exists:{user_id}", True)
        await redis_kv.set_str(_profile_cache_key(user_id), json.dumps(merged, ensure_ascii=False))
    except Exception:
        pass

    await state.clear()
    done_msg = await callback.message.answer(
        "✅ Готово! Діп-розпаковку збережено в базу. Тепер сценарії будуть набагато точніші 🎯",
        reply_markup=main_reply_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), done_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("profile:mode:"))
async def ignore_mode_when_in_flow(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    current = await state.get_state()
    if current:
        await _stale_callback(callback, state)
        return

    if await _is_stale_ui(callback, redis_kv, "profile_mode"):
        return

    await callback.answer()


@router.message(QuickProfileStates.expert_niche)
async def got_niche(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(expert_niche=message.text.strip())
    await state.set_state(QuickProfileStates.expert_product)
    q_msg = await message.answer(QUESTIONS["expert_product"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), q_msg.message_id)
    except Exception:
        pass


@router.message(QuickProfileStates.expert_product)
async def got_product(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(expert_product=message.text.strip())
    await state.set_state(QuickProfileStates.expert_goal)
    q_msg = await message.answer(QUESTIONS["expert_goal"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), q_msg.message_id)
    except Exception:
        pass


@router.message(QuickProfileStates.expert_goal)
async def got_goal(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(expert_goal=message.text.strip())
    await state.set_state(QuickProfileStates.target_segment)
    q_msg = await message.answer(QUESTIONS["target_segment"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), q_msg.message_id)
    except Exception:
        pass


@router.message(QuickProfileStates.target_segment)
async def got_segment(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(target_segment=message.text.strip())
    await state.set_state(QuickProfileStates.expert_superpower)
    q_msg = await message.answer(QUESTIONS["expert_superpower"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), q_msg.message_id)
    except Exception:
        pass


@router.message(QuickProfileStates.expert_superpower)
async def got_superpower(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(expert_superpower=message.text.strip())
    await state.set_state(QuickProfileStates.target_pains_text)
    q_msg = await message.answer(QUESTIONS["target_pains_text"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), q_msg.message_id)
    except Exception:
        pass


@router.message(QuickProfileStates.target_pains_text)
async def got_pains(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.update_data(target_pains_text=message.text.strip())
    data = await state.get_data()
    await state.set_state(QuickProfileStates.preview)
    p_msg = await message.answer(_summary_text(data), reply_markup=confirm_profile_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), p_msg.message_id)
    except Exception:
        pass


@router.message(Command("continue"))
@router.message(F.text.contains("continue"))
async def continue_in_profile(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if not current:
        return

    data = await state.get_data()
    state_to_field = {
        QuickProfileStates.expert_niche.state: "expert_niche",
        QuickProfileStates.expert_product.state: "expert_product",
        QuickProfileStates.expert_goal.state: "expert_goal",
        QuickProfileStates.target_segment.state: "target_segment",
        QuickProfileStates.expert_superpower.state: "expert_superpower",
        QuickProfileStates.target_pains_text.state: "target_pains_text",
    }

    if current in state_to_field:
        field = state_to_field[current]
        await message.answer(QUESTIONS[field], reply_markup=main_reply_kb())
        return

    if current == QuickProfileStates.preview.state:
        await message.answer(_summary_text(data), reply_markup=confirm_profile_kb())
        return

    if current in (QuickProfileStates.edit_menu.state, QuickProfileStates.edit_field.state):
        await message.answer(
            "Продовжуємо редагування. Обери поле або повернись назад:",
            reply_markup=edit_menu_kb(),
        )
        return


@router.callback_query(lambda c: c.data == "profile:preview")
async def show_preview(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "edit_menu"):
        return

    current = await state.get_state()
    if current and current != QuickProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    await state.set_state(QuickProfileStates.preview)
    preview_msg = await callback.message.answer(_summary_text(data), reply_markup=confirm_profile_kb())
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "profile_preview"), preview_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), preview_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "profile:edit")
async def edit_menu(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "profile_preview"):
        return

    current = await state.get_state()
    if current != QuickProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    await state.set_state(QuickProfileStates.edit_menu)
    edit_msg = await callback.message.answer(
        "Який пункт ми уточнимо? Просто натисни на відповідну цифру:",
        reply_markup=edit_menu_kb(),
    )
    try:
        await redis_kv.set_int(_ui_msg_key(callback.from_user.id, "edit_menu"), edit_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), edit_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("profile:edit_field:"))
async def choose_edit_field(callback: CallbackQuery, state: FSMContext, redis_kv: RedisKV) -> None:
    if await _is_stale_ui(callback, redis_kv, "edit_menu"):
        return

    current = await state.get_state()
    if current != QuickProfileStates.edit_menu.state:
        await _stale_callback(callback, state)
        return

    field = callback.data.split(":", maxsplit=2)[2]
    data = await state.get_data()
    current = data.get(field, "")

    await state.update_data(_editing_field=field)
    await state.set_state(QuickProfileStates.edit_field)

    prompt = QUESTIONS.get(field, "Напиши нове значення:")
    await callback.message.answer(
        f"Добре, давай уточнимо. (Зараз вказано: {current})\n\n{prompt}",
        reply_markup=main_reply_kb(),
    )
    await callback.answer()


@router.message(QuickProfileStates.edit_field)
async def apply_edit(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    field = data.get("_editing_field")
    if not field:
        await state.set_state(QuickProfileStates.preview)
        data = await state.get_data()
        await message.answer(_summary_text(data), reply_markup=confirm_profile_kb())
        return

    await state.update_data(**{field: message.text.strip()})
    data = await state.get_data()
    await state.set_state(QuickProfileStates.preview)
    await message.answer(_summary_text(data), reply_markup=confirm_profile_kb())


@router.callback_query(lambda c: c.data == "profile:save")
async def save_profile(
    callback: CallbackQuery, state: FSMContext, airtable: AirtableStorage, redis_kv: RedisKV
) -> None:
    if await _is_stale_ui(callback, redis_kv, "profile_preview"):
        return

    current = await state.get_state()
    if current != QuickProfileStates.preview.state:
        await _stale_callback(callback, state)
        return

    data = await state.get_data()
    user_id = callback.from_user.id

    expert_core_fields = {
        "expert_niche": data.get("expert_niche", ""),
        "expert_product": data.get("expert_product", ""),
        "expert_goal": data.get("expert_goal", ""),
        "expert_superpower": data.get("expert_superpower", ""),
    }

    audience_fields = {
        "target_segment": data.get("target_segment", ""),
        "target_pains_text": data.get("target_pains_text", ""),
    }

    await airtable.upsert_expert_core(user_id=user_id, fields=expert_core_fields)
    await airtable.upsert_audience_insights(user_id=user_id, fields=audience_fields)

    try:
        cached: Dict[str, Any] = {}
        raw = await redis_kv.get_str(_profile_cache_key(user_id))
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                cached = parsed
        merged = _merge_profile_cache(
            cached,
            {
                "expert_niche": expert_core_fields.get("expert_niche", ""),
                "expert_product": expert_core_fields.get("expert_product", ""),
                "expert_goal": expert_core_fields.get("expert_goal", ""),
                "expert_superpower": expert_core_fields.get("expert_superpower", ""),
                "target_segment": audience_fields.get("target_segment", ""),
                "target_pains_text": audience_fields.get("target_pains_text", ""),
            },
        )
        await redis_kv.set_bool(f"profile_exists:{user_id}", True)
        await redis_kv.set_str(_profile_cache_key(user_id), json.dumps(merged, ensure_ascii=False))
    except Exception:
        pass

    await state.clear()
    await callback.message.answer(
        "✅ Готово! Базовий профіль збережено 💾",
        reply_markup=main_reply_kb(),
    )
    next_msg = await callback.message.answer(
        "Що робимо далі? 👇",
        reply_markup=after_profile_saved_kb(),
    )
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), next_msg.message_id)
    except Exception:
        pass
    await callback.answer()
