import asyncio
import logging
import asyncpg
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from datetime import datetime


DB_DSN = "postgresql://postgres:root@localhost/persondb"
BOT_TOKEN = "6734757548:AAHDkIQvnXMAvTN0f9f_MX9N4d3kIPlEm98"


logging.basicConfig(level=logging.INFO)


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
pool = None


# --- ИНИЦИАЛИЗАЦИЯ БД ---
async def init_db():
    global pool
    pool = await asyncpg.create_pool(DB_DSN, min_size=1, max_size=5)
    logging.info("База данных подключена!")


# --- ХЕНДЛЕРЫ ---

# 1. Регистрация пользователя (/start)
@dp.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or "NoUsername"
    full_name = message.from_user.full_name or "Unknown"

    async with pool.acquire() as conn:

        query = """
            INSERT INTO users (user_id, username, full_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (user_id) DO NOTHING
        """
        await conn.execute(query, user_id, username, full_name)

        row = await conn.fetchrow('SELECT created_at FROM users WHERE user_id = $1', user_id)

        if row:
            await message.answer(f"С возвращением, {full_name}! 👋")
        else:
            await message.answer(f"Привет, {full_name}! Я тебя зарегистрировал. 🎉")


@dp.message(Command("add"))
async def cmd_add_note(message: Message):
    user_id = message.from_user.id
    note_text = message.text.split(maxsplit=1)

    if len(note_text) < 2:
        await message.answer(" Пожалуйста, напиши текст заметки после команды.\nПример: /add Купить хлеб")
        return

    text = note_text[1]

    async with pool.acquire() as conn:

        user_exists = await conn.fetchval('SELECT 1 FROM users WHERE user_id = $1', user_id)
        if not user_exists:
            await message.answer("️ Сначала нажми /start, чтобы зарегистрироваться.")
            return


        await conn.execute(
            'INSERT INTO notes (user_id, text) VALUES ($1, $2)',
            user_id, text
        )

    await message.answer(f"✅ Заметка добавлена: \"{text}\"")


# 3. Список заметок (/list)
@dp.message(Command("list"))
async def cmd_list_notes(message: Message):
    user_id = message.from_user.id

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT id, text, created_at FROM notes WHERE user_id = $1 ORDER BY created_at DESC',
            user_id
        )

    if not rows:
        await message.answer(" У тебя пока нет заметок. Добавь первую через /add")
        return

    response = "📝 Твои заметки:\n"
    for i, row in enumerate(rows, 1):
        date_str = row['created_at'].strftime('%d.%m %H:%M')
        response += f"{i}. {row['text']} ({date_str})\n"

    await message.answer(response)


# --- ЗАПУСК ---
async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")