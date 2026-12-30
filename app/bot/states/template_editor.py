from aiogram.fsm.state import State, StatesGroup


class TemplateCreateStates(StatesGroup):
    waiting_name = State()
    waiting_description = State()


class TemplateEditorStates(StatesGroup):
    editing = State()
    waiting_text_value = State()
    waiting_rename = State()
    waiting_srt_file = State()
    waiting_logo_path = State()