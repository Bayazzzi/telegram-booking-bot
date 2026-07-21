"""
Обработчики главного меню: команда /start, «Мои записи», «Отменить запись».

Сам сценарий пошаговой записи вынесен в отдельный файл booking.py.
"""

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import database as db
import keyboards as kb

# Router — способ группировать обработчики. Потом подключим его к диспетчеру.
router = Router()

WELCOME_TEXT = (
    "👋 Здравствуйте! Это бот для записи к мастеру.\n\n"
    "Здесь вы можете записаться на услугу, посмотреть свои записи "
    "или отменить их.\n\n"
    "Выберите действие:"
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Приветствие и главное меню по команде /start."""
    # Сбрасываем возможное незавершённое состояние записи
    await state.clear()
    await message.answer(WELCOME_TEXT, reply_markup=kb.main_menu_keyboard())


@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """Возврат в главное меню из любого шага."""
    await state.clear()
    await callback.message.edit_text(
        WELCOME_TEXT, reply_markup=kb.main_menu_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "my_bookings")
async def show_my_bookings(callback: CallbackQuery) -> None:
    """Показываем список активных записей пользователя."""
    bookings = db.get_user_bookings(callback.from_user.id)

    if not bookings:
        text = "У вас пока нет записей. Нажмите «Записаться», чтобы создать."
    else:
        lines = ["📋 <b>Ваши записи:</b>\n"]
        for b in bookings:
            lines.append(f"• {b['service']} — {b['date']} в {b['time']}")
        text = "\n".join(lines)

    # Кнопка возврата в меню
    await callback.message.edit_text(
        text, reply_markup=kb.main_menu_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_menu")
async def cancel_menu(callback: CallbackQuery) -> None:
    """Показываем записи с кнопками для их отмены."""
    bookings = db.get_user_bookings(callback.from_user.id)

    if not bookings:
        await callback.message.edit_text(
            "У вас нет записей, которые можно отменить.",
            reply_markup=kb.main_menu_keyboard(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        "Выберите запись, которую хотите отменить:",
        reply_markup=kb.cancel_bookings_keyboard(bookings),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("del:"))
async def delete_booking(callback: CallbackQuery) -> None:
    """Отменяем (удаляем) выбранную запись."""
    # callback.data выглядит как "del:5" — извлекаем id
    booking_id = int(callback.data.split(":")[1])
    deleted = db.delete_booking(booking_id, callback.from_user.id)

    text = (
        "✅ Запись отменена."
        if deleted
        else "Не удалось найти эту запись (возможно, она уже отменена)."
    )
    await callback.message.edit_text(text, reply_markup=kb.main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "busy")
async def slot_busy(callback: CallbackQuery) -> None:
    """Клиент нажал на занятый слот — показываем всплывающую подсказку."""
    await callback.answer("Это время уже занято, выберите другое.", show_alert=True)
