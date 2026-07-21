"""
Состояния (FSM — конечный автомат) для пошагового сценария записи.

aiogram запоминает, на каком шаге находится пользователь, и мы можем
последовательно спрашивать услугу → дату → время → подтверждение.
"""

from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    choosing_service = State()  # выбирает услугу
    choosing_date = State()     # выбирает дату
    choosing_time = State()     # выбирает время
    confirming = State()        # подтверждает запись
