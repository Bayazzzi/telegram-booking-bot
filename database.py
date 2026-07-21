"""
Работа с базой данных SQLite.

Здесь всё, что связано с хранением записей: создание таблицы,
добавление, получение и отмена записей. Используем встроенный модуль
sqlite3 — никаких тяжёлых зависимостей для MVP не нужно.
"""

import os
import sqlite3
from datetime import datetime

from config import DB_PATH


def _connect() -> sqlite3.Connection:
    """Открываем соединение с БД. Папку создаём, если её ещё нет."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    # row_factory позволяет обращаться к колонкам по имени (row["name"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Создаём таблицу записей, если её ещё нет.
    Вызывается один раз при старте бота.
    """
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,   -- Telegram ID клиента
                user_name    TEXT,               -- Имя/username для удобства
                service      TEXT NOT NULL,       -- Название услуги
                date         TEXT NOT NULL,       -- Дата в формате ГГГГ-ММ-ДД
                time         TEXT NOT NULL,       -- Время, например "14:30"
                created_at   TEXT NOT NULL        -- Когда создана запись
            )
            """
        )


def add_booking(
    user_id: int, user_name: str, service: str, date: str, time: str
) -> int:
    """
    Добавляем новую запись и возвращаем её id.
    """
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO bookings (user_id, user_name, service, date, time, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, user_name, service, date, time, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def get_user_bookings(user_id: int) -> list[sqlite3.Row]:
    """
    Возвращаем список активных записей пользователя,
    отсортированных по дате и времени.
    """
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM bookings
            WHERE user_id = ?
            ORDER BY date, time
            """,
            (user_id,),
        ).fetchall()
        return rows


def is_slot_taken(date: str, time: str) -> bool:
    """
    Проверяем, занят ли конкретный слот (дата + время) кем-либо.
    Помогает избежать двойной записи на одно и то же время.
    """
    with _connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM bookings WHERE date = ? AND time = ? LIMIT 1",
            (date, time),
        ).fetchone()
        return row is not None


def delete_booking(booking_id: int, user_id: int) -> bool:
    """
    Удаляем запись по её id.
    Дополнительно проверяем user_id, чтобы пользователь мог отменять
    только свои записи. Возвращаем True, если что-то было удалено.
    """
    with _connect() as conn:
        cursor = conn.execute(
            "DELETE FROM bookings WHERE id = ? AND user_id = ?",
            (booking_id, user_id),
        )
        return cursor.rowcount > 0
