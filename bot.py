"""
Точка входа: запуск Telegram-бота для записи клиентов на услуги.

Запуск:  python bot.py
Перед запуском создайте файл .env с BOT_TOKEN (см. README.md).
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import config
import database as db
from handlers import booking, menu


async def main() -> None:
    # Проверяем, что токен задан — иначе понятная ошибка вместо непонятной
    config.validate_config()

    # Готовим базу данных (создаём таблицу при первом запуске)
    db.init_db()

    # parse_mode=HTML позволяет использовать <b>жирный</b> и т.п. в текстах
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()

    # Подключаем наши роутеры с обработчиками
    dispatcher.include_router(menu.router)
    dispatcher.include_router(booking.router)

    logging.info("Бот запущен. Ожидаю сообщения...")
    # Удаляем накопившиеся апдейты и начинаем опрос серверов Telegram
    await bot.delete_webhook(drop_pending_updates=True)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    # Простое логирование в консоль, чтобы видеть, что бот работает
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен.")
