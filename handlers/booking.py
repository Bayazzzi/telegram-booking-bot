"""
Пошаговый сценарий записи на услугу.

Используем FSM (машину состояний) aiogram: услуга → дата → время →
подтверждение. На каждом шаге сохраняем выбор пользователя в state.
"""

from datetime import date, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

import database as db
import keyboards as kb
from config import ADMIN_CHAT_ID, SERVICES, TIME_SLOTS
from states import BookingStates

router = Router()

# Красивое отображение даты для клиента: "22.07 (Пн)"
WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def format_date(iso_date: str) -> str:
    """Преобразуем '2026-07-22' в '22.07 (Вт)' для читаемости."""
    d = date.fromisoformat(iso_date)
    return f"{d.strftime('%d.%m')} ({WEEKDAYS_RU[d.weekday()]})"


# --- Шаг 1: старт записи, выбор услуги -------------------------------------


@router.callback_query(F.data == "book")
async def start_booking(callback: CallbackQuery, state: FSMContext) -> None:
    """Начало сценария записи — показываем список услуг."""
    await state.set_state(BookingStates.choosing_service)
    await callback.message.edit_text(
        "Выберите услугу:", reply_markup=kb.services_keyboard()
    )
    await callback.answer()


@router.callback_query(
    BookingStates.choosing_service, F.data.startswith("service:")
)
async def choose_service(callback: CallbackQuery, state: FSMContext) -> None:
    """Услуга выбрана — сохраняем и переходим к выбору даты."""
    service_id = callback.data.split(":")[1]
    service_name = SERVICES[service_id]

    # Сохраняем выбор в память состояния
    await state.update_data(service=service_name)
    await state.set_state(BookingStates.choosing_date)

    await callback.message.edit_text(
        f"Услуга: <b>{service_name}</b>\n\nТеперь выберите удобную дату:",
        reply_markup=kb.dates_keyboard(),
    )
    await callback.answer()


# --- Шаг 2: выбор даты ------------------------------------------------------


@router.callback_query(BookingStates.choosing_date, F.data.startswith("date:"))
async def choose_date(callback: CallbackQuery, state: FSMContext) -> None:
    """Дата выбрана — показываем свободные слоты времени."""
    iso_date = callback.data.split(":", 1)[1]
    await state.update_data(date=iso_date)
    await state.set_state(BookingStates.choosing_time)

    # Определяем, какие слоты на эту дату уже заняты
    taken = {slot for slot in TIME_SLOTS if db.is_slot_taken(iso_date, slot)}

    data = await state.get_data()
    await callback.message.edit_text(
        f"Услуга: <b>{data['service']}</b>\n"
        f"Дата: <b>{format_date(iso_date)}</b>\n\n"
        "Выберите время (🟢 — свободно, 🔴 — занято):",
        reply_markup=kb.time_slots_keyboard(taken),
    )
    await callback.answer()


@router.callback_query(BookingStates.choosing_time, F.data == "back_to_dates")
async def back_to_dates(callback: CallbackQuery, state: FSMContext) -> None:
    """Вернуться с шага времени обратно к выбору даты."""
    await state.set_state(BookingStates.choosing_date)
    data = await state.get_data()
    await callback.message.edit_text(
        f"Услуга: <b>{data['service']}</b>\n\nВыберите удобную дату:",
        reply_markup=kb.dates_keyboard(),
    )
    await callback.answer()


# --- Шаг 3: выбор времени ---------------------------------------------------


@router.callback_query(BookingStates.choosing_time, F.data.startswith("time:"))
async def choose_time(callback: CallbackQuery, state: FSMContext) -> None:
    """Время выбрано — показываем экран подтверждения."""
    time = callback.data.split(":", 1)[1]
    await state.update_data(time=time)
    await state.set_state(BookingStates.confirming)

    data = await state.get_data()
    await callback.message.edit_text(
        "Проверьте данные записи:\n\n"
        f"Услуга: <b>{data['service']}</b>\n"
        f"Дата: <b>{format_date(data['date'])}</b>\n"
        f"Время: <b>{data['time']}</b>\n\n"
        "Всё верно?",
        reply_markup=kb.confirm_keyboard(),
    )
    await callback.answer()


# --- Шаг 4: подтверждение и сохранение --------------------------------------


@router.callback_query(BookingStates.confirming, F.data == "confirm")
async def confirm_booking(callback: CallbackQuery, state: FSMContext) -> None:
    """Сохраняем запись в БД и уведомляем администратора."""
    data = await state.get_data()

    # Защита от гонки: пока клиент подтверждал, слот мог занять кто-то другой
    if db.is_slot_taken(data["date"], data["time"]):
        await state.clear()
        await callback.message.edit_text(
            "К сожалению, это время только что заняли. "
            "Пожалуйста, начните запись заново.",
            reply_markup=kb.main_menu_keyboard(),
        )
        await callback.answer()
        return

    user = callback.from_user
    # Имя для отображения: полное имя или @username
    user_name = user.full_name or (f"@{user.username}" if user.username else "—")

    db.add_booking(
        user_id=user.id,
        user_name=user_name,
        service=data["service"],
        date=data["date"],
        time=data["time"],
    )

    await state.clear()
    await callback.message.edit_text(
        "✅ Готово! Вы записаны.\n\n"
        f"Услуга: <b>{data['service']}</b>\n"
        f"Дата: <b>{format_date(data['date'])}</b>\n"
        f"Время: <b>{data['time']}</b>\n\n"
        "Спасибо! Ждём вас 💐",
        reply_markup=kb.main_menu_keyboard(),
    )
    await callback.answer("Запись создана!")

    # Уведомляем администратора (мастера) о новой записи
    await notify_admin(callback, data, user_name)


async def notify_admin(callback: CallbackQuery, data: dict, user_name: str) -> None:
    """
    Отправляем мастеру уведомление о новой записи.
    Если ADMIN_CHAT_ID не задан — тихо пропускаем.
    """
    if not ADMIN_CHAT_ID:
        return

    text = (
        "🔔 <b>Новая запись!</b>\n\n"
        f"Клиент: {user_name}\n"
        f"Услуга: {data['service']}\n"
        f"Дата: {format_date(data['date'])}\n"
        f"Время: {data['time']}"
    )
    # callback.bot — экземпляр бота, через него шлём сообщение админу
    await callback.bot.send_message(chat_id=ADMIN_CHAT_ID, text=text)
