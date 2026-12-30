from aiogram.fsm.state import State, StatesGroup


class CreateVideoStates(StatesGroup):
    waiting_video = State()
    choose_profile = State()
    choose_template = State()
    choose_variants = State()
    confirm = State()