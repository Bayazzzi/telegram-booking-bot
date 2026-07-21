"""
Клавиатуры бота (inline-кнопки).

Всё, что связано с формированием кнопок, вынесено в отдельный файл,
чтобы обработчики оставались чистыми и читаемыми.
"""

from datetime import date, timedelta

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SERVICES, TIME_SLOTS

# Сколько ближайших дней предлагать для записи
DAYS_AHEAD = 7

# Русские сокращения дней недели для красивого отображения дат
WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Главное меню, которое показываем по команде /start."""
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Записаться на консультацию", callback_data="book")
    builder.button(text="📋 Мои записи", callback_data="my_bookings")
    builder.button(text="❌ Отменить запись", callback_data="cancel_menu")
    # Каждая кнопка на своей строке (один столбец)
    builder.adjust(1)
    return builder.as_markup()


def services_keyboard() -> InlineKeyboardMarkup:
    """Список услуг для выбора на первом шаге записи."""
    builder = InlineKeyboardBuilder()
    for service_id, service_name in SERVICES.items():
        # callback_data кодирует выбранную услугу: "service:makeup"
        builder.button(text=service_name, callback_data=f"service:{service_id}")
    builder.button(text="⬅️ Назад", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()


def dates_keyboard() -> InlineKeyboardMarkup:
    """
    Простой «календарь»: кнопки на ближайшие несколько дней.
    Для MVP этого достаточно и удобнее, чем вводить дату текстом.
    """
    builder = InlineKeyboardBuilder()
    today = date.today()
    for offset in range(DAYS_AHEAD):
        day = today + timedelta(days=offset)
        weekday = WEEKDAYS_RU[day.weekday()]
        # Показываем клиенту "Пн, 22.07", а в callback кладём ISO-дату
        label = f"{weekday}, {day.strftime('%d.%m')}"
        builder.button(text=label, callback_data=f"date:{day.isoformat()}")
    builder.button(text="⬅️ Назад", callback_data="book")
    builder.adjust(2)  # по две даты в ряд
    return builder.as_markup()


def time_slots_keyboard(taken_slots: set[str]) -> InlineKeyboardMarkup:
    """
    Кнопки с временными слотами. Занятые слоты помечаем и делаем
    некликабельными (callback_data="busy").
    """
    builder = InlineKeyboardBuilder()
    for slot in TIME_SLOTS:
        if slot in taken_slots:
            builder.button(text=f"🔴 {slot}", callback_data="busy")
        else:
            builder.button(text=f"🟢 {slot}", callback_data=f"time:{slot}")
    builder.button(text="⬅️ Назад", callback_data="back_to_dates")
    builder.adjust(3)  # по три слота в ряд
    return builder.as_markup()


def confirm_keyboard() -> InlineKeyboardMarkup:
    """Кнопки подтверждения/отмены на последнем шаге записи."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="confirm")
    builder.button(text="⬅️ Отмена", callback_data="back_to_menu")
    builder.adjust(2)
    return builder.as_markup()


def cancel_bookings_keyboard(bookings: list) -> InlineKeyboardMarkup:
    """
    Клавиатура со списком записей пользователя для их отмены.
    Каждая кнопка удаляет конкретную запись по её id.
    """
    builder = InlineKeyboardBuilder()
    for b in bookings:
        # b — строка из БД (sqlite3.Row)
        label = f"{b['service']} — {b['date']} {b['time']}"
        builder.button(text=f"❌ {label}", callback_data=f"del:{b['id']}")
    builder.button(text="⬅️ Назад", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()
