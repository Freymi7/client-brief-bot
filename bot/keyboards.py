from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


def main_reply_kb() -> ReplyKeyboardMarkup:
    keyboard = [[KeyboardButton(text="🔄 reset"), KeyboardButton(text="ℹ️ about")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def about_reply_kb() -> ReplyKeyboardMarkup:
    keyboard = [[KeyboardButton(text="🔄 reset"), KeyboardButton(text="▶️ continue")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def main_menu_kb(*, profile_exists: bool = False) -> InlineKeyboardMarkup:
    buttons = []
    if profile_exists:
        buttons.append(
            [InlineKeyboardButton(text="✍️ Редагувати профіль", callback_data="menu:edit_profile")]
        )
    else:
        buttons.append(
            [InlineKeyboardButton(text="🚀 Створити профіль", callback_data="menu:create_profile")]
        )
    buttons.append([InlineKeyboardButton(text="🎬 Згенерувати сценарій", callback_data="menu:generate")])
    buttons.append([InlineKeyboardButton(text="📅 Контент-план (5 днів)", callback_data="menu:content_plan")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def after_profile_saved_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✍️ Редагувати профіль", callback_data="menu:edit_profile")],
            [InlineKeyboardButton(text="💎 Покращити профіль (Deep)", callback_data="profile:mode:deep")],
            [InlineKeyboardButton(text="🎬 Згенерувати сценарій", callback_data="menu:generate")],
            [InlineKeyboardButton(text="📅 Контент-план (5 днів)", callback_data="menu:content_plan")],
        ]
    )


def profile_mode_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚡️ Швидко (до 2 хв)", callback_data="profile:mode:quick")],
            [InlineKeyboardButton(text="💎 Глибоко (5-8 хв)", callback_data="profile:mode:deep")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:back")],
        ]
    )


def confirm_profile_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Все правильно — Зберегти", callback_data="profile:save")],
            [InlineKeyboardButton(text="✍️ Редагувати", callback_data="profile:edit")],
        ]
    )


def edit_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1️⃣ Ніша", callback_data="profile:edit_field:expert_niche"),
                InlineKeyboardButton(
                    text="2️⃣ Продукт", callback_data="profile:edit_field:expert_product"
                ),
            ],
            [
                InlineKeyboardButton(text="3️⃣ Ціль", callback_data="profile:edit_field:expert_goal"),
                InlineKeyboardButton(
                    text="4️⃣ Цільова аудиторія", callback_data="profile:edit_field:target_segment"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="5️⃣ Суперсила", callback_data="profile:edit_field:expert_superpower"
                ),
                InlineKeyboardButton(
                    text="6️⃣ Болі клієнтів", callback_data="profile:edit_field:target_pains_text"
                ),
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile:preview")],
        ]
    )


def deep_method_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✨ Авто-заповнення (швидко)", callback_data="profile:deep:method:auto"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📝 Я напишу сам (найточніше)", callback_data="profile:deep:method:parser"
                )
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:back")],
        ]
    )


def deep_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Все правильно — в Базу", callback_data="profile:deep:save"
                )
            ],
            [InlineKeyboardButton(text="✍️ Підправити", callback_data="profile:deep:edit")],
        ]
    )


def deep_edit_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="1️⃣ Архетип", callback_data="profile:deep:edit_field:expert_archetype"
                ),
                InlineKeyboardButton(
                    text="2️⃣ Tone of Voice", callback_data="profile:deep:edit_field:expert_tov"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="3️⃣ Внутр. діалог",
                    callback_data="profile:deep:edit_field:target_inner_dialogue",
                ),
                InlineKeyboardButton(
                    text="4️⃣ Точка Б",
                    callback_data="profile:deep:edit_field:target_desired_state",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="5️⃣ Страхи", callback_data="profile:deep:edit_field:target_fears"
                ),
                InlineKeyboardButton(
                    text="6️⃣ Пастки", callback_data="profile:deep:edit_field:emotional_traps"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="7️⃣ Тригери", callback_data="profile:deep:edit_field:action_triggers"
                )
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile:deep:preview")],
        ]
    )


def master_parser_done_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📥 Я надіслав усе — аналізуй!",
                    callback_data="profile:parser:analyze",
                )
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:back")],
        ]
    )


def master_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Все вірно — в Базу", callback_data="profile:parser:save")],
            [InlineKeyboardButton(text="✍️ Редагувати", callback_data="profile:parser:edit")],
        ]
    )


def master_edit_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1️⃣ Ніша", callback_data="profile:parser:edit_field:expert_niche"),
                InlineKeyboardButton(text="2️⃣ Продукт", callback_data="profile:parser:edit_field:expert_product"),
            ],
            [
                InlineKeyboardButton(text="3️⃣ Ціль", callback_data="profile:parser:edit_field:expert_goal"),
                InlineKeyboardButton(text="4️⃣ ЦА", callback_data="profile:parser:edit_field:target_segment"),
            ],
            [
                InlineKeyboardButton(text="5️⃣ Суперсила", callback_data="profile:parser:edit_field:expert_superpower"),
                InlineKeyboardButton(text="6️⃣ Болі", callback_data="profile:parser:edit_field:target_pains_text"),
            ],
            [
                InlineKeyboardButton(text="7️⃣ Архетип", callback_data="profile:parser:edit_field:expert_archetype"),
                InlineKeyboardButton(text="8️⃣ ToV", callback_data="profile:parser:edit_field:expert_tov"),
            ],
            [
                InlineKeyboardButton(text="9️⃣ Внутр. діалог", callback_data="profile:parser:edit_field:target_inner_dialogue"),
                InlineKeyboardButton(text="🔟 Точка Б", callback_data="profile:parser:edit_field:target_desired_state"),
            ],
            [
                InlineKeyboardButton(text="1️⃣1️⃣ Страхи", callback_data="profile:parser:edit_field:target_fears"),
                InlineKeyboardButton(text="1️⃣2️⃣ Пастки", callback_data="profile:parser:edit_field:emotional_traps"),
            ],
            [
                InlineKeyboardButton(text="1️⃣3️⃣ Тригери", callback_data="profile:parser:edit_field:action_triggers"),
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile:parser:preview")],
        ]
    )
