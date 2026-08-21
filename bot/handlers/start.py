from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import about_reply_kb, main_menu_kb, main_reply_kb, profile_mode_kb
from bot.handlers.profile_quick import QUESTIONS
from bot.states import QuickProfileStates
from bot.storage.google_sheets import GoogleSheetsStorage
from bot.storage.redis_kv import RedisKV


router = Router()


def _menu_msg_key(user_id: int, name: str) -> str:
    return f"ui:last_msg:{name}:{user_id}"


def _last_bot_msg_key(user_id: int) -> str:
    return f"ui:last_bot_msg:{user_id}"


async def _is_stale(callback: CallbackQuery, redis_kv: RedisKV, name: str) -> bool:
    user_id = callback.from_user.id
    expected = await redis_kv.get_int(_last_bot_msg_key(user_id))
    current = callback.message.message_id if callback.message else None
    if expected is None or current is None:
        return False
    if current != expected:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nВикористай актуальне меню нижче.",
            show_alert=True,
        )
        return True
    return False


@router.message(CommandStart())
async def start(message: Message, redis_kv: RedisKV, state: FSMContext) -> None:
    user_id = message.from_user.id
    try:
        seen = await redis_kv.get_bool(f"onboarding_seen:{user_id}")
        is_first = not bool(seen)
    except Exception:
        is_first = True

    if is_first:
        await about(message)
        try:
            await redis_kv.set_bool(f"onboarding_seen:{user_id}", True)
        except Exception:
            pass

    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{user_id}"))
    except Exception:
        profile_exists = False

    if not profile_exists:
        await state.clear()
        await state.set_state(QuickProfileStates.expert_niche)
        await message.answer(
            "Давай швидко зберемо базу профілю (6 коротких питань) — і потім зможеш покращити Deep та генерувати сценарії 👇",
            reply_markup=main_reply_kb(),
        )
        q_msg = await message.answer(QUESTIONS["expert_niche"], reply_markup=main_reply_kb())
        try:
            await redis_kv.set_int(_last_bot_msg_key(user_id), q_msg.message_id)
        except Exception:
            pass
        return

    await message.answer(
        "Що хочеш зробити далі? 👇",
        reply_markup=main_reply_kb(),
    )
    menu_msg = await message.answer("Обери дію:", reply_markup=main_menu_kb(profile_exists=True))
    try:
        await redis_kv.set_int(_menu_msg_key(user_id, "main_menu"), menu_msg.message_id)
        await redis_kv.set_int(_last_bot_msg_key(user_id), menu_msg.message_id)
    except Exception:
        pass


@router.message(Command("about"))
async def about(message: Message) -> None:
    text = (
        "Привіт! Я — *Content Director* 🤝\n"
        "Мій сенс простий: допомогти тобі швидко зібрати профіль експерта і на його основі генерувати сильні сценарії 🎬\n\n"
        "*Як це працює:*\n"
        "1) Ти створюєш профіль (ніша / продукт / ціль / ЦА / суперсила / болі). 🧩\n"
        "2) Я використовую профіль, щоб робити сценарії, які звучать по-людськи і б'ють в ціль. 🔥\n"
        "3) За потреби — проганяємо через модифікатори (human/loop/b-roll) і доводимо до ідеалу. ✨\n\n"
        "*Швидкі команди:*\n"
        "- /start — меню 🏠\n"
        "- /reset — скинути крок 🔄\n"
        "- /continue — продовжити ▶️"
    )
    await message.answer(text, reply_markup=about_reply_kb(), parse_mode="Markdown")


@router.message(Command("continue"))
async def continue_cmd(message: Message, redis_kv: RedisKV) -> None:
    await message.answer("🏠 Головне меню", reply_markup=main_reply_kb())
    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{message.from_user.id}"))
    except Exception:
        profile_exists = False
    menu_msg = await message.answer("Обери дію:", reply_markup=main_menu_kb(profile_exists=profile_exists))
    try:
        await redis_kv.set_int(
            _menu_msg_key(message.from_user.id, "main_menu"),
            menu_msg.message_id,
        )
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), menu_msg.message_id)
    except Exception:
        pass


@router.message(Command("reset"))
async def reset(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await state.clear()
    await message.answer("Прогрес скинуто 🧹", reply_markup=main_reply_kb())
    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{message.from_user.id}"))
    except Exception:
        profile_exists = False
    menu_msg = await message.answer("Обери дію:", reply_markup=main_menu_kb(profile_exists=profile_exists))
    try:
        await redis_kv.set_int(
            _menu_msg_key(message.from_user.id, "main_menu"),
            menu_msg.message_id,
        )
        await redis_kv.set_int(_last_bot_msg_key(message.from_user.id), menu_msg.message_id)
    except Exception:
        pass


@router.message(F.text.contains("about"))
async def about_button(message: Message) -> None:
    await about(message)


@router.message(F.text.contains("continue"))
async def continue_button(message: Message, redis_kv: RedisKV) -> None:
    await continue_cmd(message, redis_kv)


@router.message(F.text.contains("reset"))
async def reset_button(message: Message, state: FSMContext, redis_kv: RedisKV) -> None:
    await reset(message, state, redis_kv)


@router.callback_query(lambda c: c.data == "menu:back")
async def back_to_menu(callback: CallbackQuery, redis_kv: RedisKV, state: FSMContext) -> None:
    current = await state.get_state()
    if current:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nЗакінчи поточний крок або натисни ▶️ continue.",
            show_alert=True,
        )
        return

    if await _is_stale(callback, redis_kv, "profile_mode"):
        return

    await callback.message.answer(
        "Що хочеш зробити далі? 👇",
        reply_markup=main_reply_kb(),
    )
    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{callback.from_user.id}"))
    except Exception:
        profile_exists = False
    menu_msg = await callback.message.answer("Обери дію:", reply_markup=main_menu_kb(profile_exists=profile_exists))
    try:
        await redis_kv.set_int(
            _menu_msg_key(callback.from_user.id, "main_menu"),
            menu_msg.message_id,
        )
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), menu_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:content_plan")
async def content_plan_menu(
    callback: CallbackQuery,
    redis_kv: RedisKV,
    state: FSMContext,
    google_sheets: GoogleSheetsStorage,
) -> None:
    current = await state.get_state()
    if current:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nЗакінчи поточний крок або натисни ▶️ continue.",
            show_alert=True,
        )
        return

    if await _is_stale(callback, redis_kv, "main_menu"):
        return

    user_id = callback.from_user.id

    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{user_id}"))
    except Exception:
        profile_exists = False

    if not profile_exists:
        await callback.message.answer(
            "Щоб зробити контент-план, спочатку створи базовий профіль 👇",
            reply_markup=main_reply_kb(),
        )
        await callback.answer()
        return

    cache_key = f"content_plan:last:{user_id}"
    try:
        cached_url = await redis_kv.get_str(cache_key)
    except Exception:
        cached_url = None

    if cached_url:
        await callback.message.answer(
            f"Ось твій контент-план (таблиця):\n{cached_url}",
            reply_markup=main_reply_kb(),
        )
        await callback.answer()
        return

    values = [
        ["Day", "Фокус", "Тема", "Хук", "CTA", "Нотатки"],
        ["1", "Біль", "", "", "", ""],
        ["2", "Експертність", "", "", "", ""],
        ["3", "Кейс/рішення", "", "", "", ""],
        ["4", "Заперечення", "", "", "", ""],
        ["5", "Офер", "", "", "", ""],
    ]

    try:
        url = await google_sheets.create_public_sheet(
            title=f"Content Plan 5 days — {user_id}",
            values=values,
        )
    except Exception:
        await callback.message.answer(
            "Не вдалося створити Google таблицю. Перевір, що увімкнені Google Sheets API і Google Drive API, а ключ валідний.",
            reply_markup=main_reply_kb(),
        )
        await callback.answer()
        return

    try:
        await redis_kv.set_str(cache_key, url)
    except Exception:
        pass

    await callback.message.answer(
        f"✅ Готово! Ось твій контент-план (таблиця):\n{url}\n\nТаблиця публічна по лінку — можеш шарити.",
        reply_markup=main_reply_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:create_profile")
async def create_profile(callback: CallbackQuery, redis_kv: RedisKV, state: FSMContext) -> None:
    current = await state.get_state()
    if current:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nЗакінчи поточний крок або натисни ▶️ continue.",
            show_alert=True,
        )
        return

    if await _is_stale(callback, redis_kv, "main_menu"):
        return

    await state.clear()
    await state.set_state(QuickProfileStates.expert_niche)
    await callback.message.answer("✅ Ок, починаємо. 6 коротких питань 👇")
    q_msg = await callback.message.answer(QUESTIONS["expert_niche"], reply_markup=main_reply_kb())
    try:
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), q_msg.message_id)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:generate")
async def generate_menu(callback: CallbackQuery, redis_kv: RedisKV, state: FSMContext) -> None:
    current = await state.get_state()
    if current:
        await callback.answer(
            "Цей вибір вже не актуальний ✅\n\nЗакінчи поточний крок або натисни ▶️ continue.",
            show_alert=True,
        )
        return

    if await _is_stale(callback, redis_kv, "main_menu"):
        return

    await callback.message.answer(
        "🎬 Генерація сценарію буде додана наступним кроком.\n\nПоки що натисни 🚀 *Створити профіль* — і я зможу генерувати сценарії точніше.",
        parse_mode="Markdown",
    )
    try:
        profile_exists = bool(await redis_kv.get_bool(f"profile_exists:{callback.from_user.id}"))
    except Exception:
        profile_exists = False
    menu_msg = await callback.message.answer("Обери дію:", reply_markup=main_menu_kb(profile_exists=profile_exists))
    try:
        await redis_kv.set_int(
            _menu_msg_key(callback.from_user.id, "main_menu"),
            menu_msg.message_id,
        )
        await redis_kv.set_int(_last_bot_msg_key(callback.from_user.id), menu_msg.message_id)
    except Exception:
        pass
    await callback.answer()
