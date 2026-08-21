from aiogram.fsm.state import State, StatesGroup


class QuickProfileStates(StatesGroup):
    expert_niche = State()
    expert_product = State()
    expert_goal = State()
    target_segment = State()
    expert_superpower = State()
    target_pains_text = State()

    preview = State()
    edit_menu = State()
    edit_field = State()


class DeepProfileStates(StatesGroup):
    method_select = State()
    preview = State()
    edit_menu = State()
    edit_field = State()


class MasterParserStates(StatesGroup):
    collecting = State()
    preview = State()
    edit_menu = State()
    edit_field = State()
