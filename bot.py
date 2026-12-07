)юimport asyncio
import logging
import os
import threading
import sqlite3
from datetime import datetime
from flask import Flask
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

TOKEN = os.getenv("9109915306:AAGsKzeh2ET9V-zI2aBXdpsCwuhIZz1KPqo")
app = Flask(__name__)

@app.route('/')
def health():
    return "OK"

def run_flask():
    port = int(os.getenv("PORT", 8000))
    app.run(host='0.0.0.0', port=port)

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- БАЗА ДАННЫХ (SQLite) ---
def init_db():
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    # Таблица юзеров (ник, ранг, премиум)
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (chat_id INTEGER, user_id INTEGER, rank INTEGER DEFAULT 0, premium INTEGER DEFAULT 0, nickname TEXT)''')
    # Варны
    c.execute('''CREATE TABLE IF NOT EXISTS warns
                 (chat_id INTEGER, user_id INTEGER, reason TEXT, date TEXT)''')
    # Кастомные РП
    c.execute('''CREATE TABLE IF NOT EXISTS custom_rp
                 (chat_id INTEGER, trigger TEXT, action_text TEXT)''')
    conn.commit()
    conn.close()

def get_user(chat_id, user_id):
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    c.execute("SELECT rank, premium, nickname FROM users WHERE chat_id=? AND user_id=?", (chat_id, user_id))
    res = c.fetchone()
    if not res:
        c.execute("INSERT INTO users (chat_id, user_id) VALUES (?, ?)", (chat_id, user_id))
        conn.commit()
        res = (0, 0, None)
    conn.close()
    return res

def update_user(chat_id, user_id, field, value):
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    get_user(chat_id, user_id) # Создаем если нет
    c.execute(f"UPDATE users SET {field}=? WHERE chat_id=? AND user_id=?", (value, chat_id, user_id))
    conn.commit()
    conn.close()

# --- КЛАВИАТУРЫ ---
def get_main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🛡 Модерация", callback_data="mod_menu")
    builder.button(text="👤 Профиль", callback_data="profile_menu")
    builder.button(text="💎 Купить Premium", callback_data="buy_premium")
    builder.button(text="🎭 РП", callback_data="rp_menu")
    builder.button(text="🍻 Выпить", callback_data="drink_invite")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

# --- СТАРТ И МЕНЮ ---
@dp.message(Command("start"))
async def start_handler(message: Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}!\n"
        f"Создатель бота: **TakSebeKola**\n"
        f"Выбери действие:",
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data == "profile_menu")
async def open_profile(callback: CallbackQuery):
    rank, prem, nick = get_user(callback.message.chat.id, callback.from_user.id)
    prem_status = "💎 Premium" if prem else "🆓 Обычный"
    name = nick if nick else callback.from_user.first_name
    
    await callback.message.edit_text(
        f"👤 **Профиль {name}**\n"
        f"Статус: {prem_status}\n"
        f"Ранг: {rank}\n"
        f"ID: `{callback.from_user.id}`",
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.callback_query(F.data == "buy_premium")
async def buy_premium(callback: CallbackQuery):
    update_user(callback.message.chat.id, callback.from_user.id, "premium", 1)
    await callback.message.edit_text("💎 Поздравляем! Вы купили **Premium** статус!", reply_markup=get_main_menu(), parse_mode="Markdown")
    await callback.answer("Premium активирован!")

# --- КОМАНДЫ ПРОФИЛЯ (КТО Я / КТО ТЫ) ---
@dp.message(F.text.lower() == "кто я")
async def who_am_i(message: Message):
    rank, prem, nick = get_user(message.chat.id, message.from_user.id)
    prem_status = "💎 Premium" if prem else "🆓 Обычный"
    name = nick if nick else message.from_user.first_name
    await message.reply(
        f"👤 **Твой профиль:**\n"
        f"Имя: {name}\n"
        f"Статус: {prem_status}\n"
        f"Ранг: {rank}",
        parse_mode="Markdown"
    )

@dp.message(F.text.lower().startswith("кто ты"))
async def who_are_you(message: Message):
    if not message.reply_to_message:
        return await message.reply("Ответь на сообщение человека, чтобы узнать о нем.")
    
    target = message.reply_to_message.from_user
    rank, prem, nick = get_user(message.chat.id, target.id)
    prem_status = "💎 Premium" if prem else "🆓 Обычный"
    name = nick if nick else target.first_name
    
    await message.reply(
        f"👤 **Профиль {name}:**\n"
        f"Статус: {prem_status}\n"
        f"Ранг: {rank}\n"
        f"ID: `{target.id}`",
        parse_mode="Markdown"
    )

# --- СМЕНА НИКА (+НИК / -НИК) ---
@dp.message(F.text.lower().startswith("+ник "))
async def set_nick(message: Message):
    new_nick = message.text[5:].strip()
    if len(new_nick) > 20:
        return await message.reply("❌ Ник слишком длинный (макс 20 символов).")
    
    update_user(message.chat.id, message.from_user.id, "nickname", new_nick)
    await message.reply(f"✅ Твой ник в этом чате изменен на: **{new_nick}**", parse_mode="Markdown")

@dp.message(F.text.lower() == "-ник")
async def reset_nick(message: Message):
    update_user(message.chat.id, message.from_user.id, "nickname", None)
    await message.reply("✅ Ник сброшен на стандартный.")

# --- МОДЕРАЦИЯ ---
@dp.message(F.text.lower().startswith("бан"))
async def cmd_ban(message: Message):
    if not message.reply_to_message: return await message.reply("Ответьте на сообщение.")
    target_id = message.reply_to_message.from_user.id
    try:
        await message.chat.ban(target_id)
        await message.reply(f"🔨 Пользователь забанен.")
    except: await message.reply("Не могу забанить (проверь права бота).")

@dp.message(F.text.lower().startswith("мут"))
async def cmd_mute(message: Message):
    if not message.reply_to_message: return await message.reply("Ответьте на сообщение.")
    target_id = message.reply_to_message.from_user.id
    try:
        await message.chat.restrict(target_id, can_send_messages=False)
        await message.reply(f"🔇 Пользователь замучен.")
    except: await message.reply("Не могу замутить.")

@dp.message(F.text.lower().startswith("варн"))
async def cmd_warn(message: Message):
    if not message.reply_to_message: return await message.reply("Ответьте на сообщение.")
    target_id = message.reply_to_message.from_user.id
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    c.execute("INSERT INTO warns (chat_id, user_id, reason, date) VALUES (?, ?, ?, ?)", (message.chat.id, target_id, message.text, datetime.now().isoformat()))
    conn.commit()
    c.execute("SELECT COUNT(*) FROM warns WHERE chat_id=? AND user_id=?", (message.chat.id, target_id))
    count = c.fetchone()[0]
    conn.close()
    await message.reply(f"⚠️ Варн выдан. Всего: {count}/3")
    if count >= 3:
        await message.chat.ban(target_id)
        await message.reply("🔨 Лимит варнов, бан.")

# --- РП И ВЫПИТЬ ---
@dp.message(F.text.lower().startswith("+рп "))
async def add_custom_rp(message: Message):
    try:
        parts = message.text.split(maxsplit=2)
        trigger = parts[1].lower()
        action = parts[2]
        conn = sqlite3.connect('iris_clone.db')
        c = conn.cursor()
        c.execute("INSERT INTO custom_rp (chat_id, trigger, action_text) VALUES (?, ?, ?)", (message.chat.id, trigger, action))
        conn.commit()
        conn.close()
        await message.reply(f"✅ РП `{trigger}` добавлено!")
    except: await message.reply("Формат: `+рп [название] [действие]`")

@dp.message(F.text.lower().startswith("-рп "))
async def del_custom_rp(message: Message):
    trigger = message.text.split()[1].lower()
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    c.execute("DELETE FROM custom_rp WHERE chat_id=? AND trigger=?", (message.chat.id, trigger))
    conn.commit()
    conn.close()
    await message.reply(f"🗑 РП `{trigger}` удалено.")

@dp.message()
async def handle_custom_rp(message: Message):
    if not message.text: return
    trigger = message.text.lower()
    conn = sqlite3.connect('iris_clone.db')
    c = conn.cursor()
    c.execute("SELECT action_text FROM custom_rp WHERE chat_id=? AND trigger=?", (message.chat.id, trigger))
    res = c.fetchone()
    conn.close()
    if res:
        action = res[0]
        if message.reply_to_message:
            target = message.reply_to_message.from_user.first_name
            sender = message.from_user.first_name
            await message.reply(f"{sender} {action} {target} ✨")

@dp.callback_query(F.data == "drink_invite")
async def drink_callback(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="🍻 Я в деле!", callback_data="drink_join")
    await callback.message.edit_text(f"🍻 **{callback.from_user.first_name}** зовет всех выпить!\n\nКто с нами?", reply_markup=builder.as_markup(), parse_mode="Markdown")
    await callback.answer()

@dp.callback_query(F.data == "drink_join")
async def drink_join(callback: CallbackQuery):
    current_text = callback.message.text
    user_name = callback.from_user.first_name
    if user_name in current_text: return await callback.answer("Ты уже в списке! 🍻")
    builder = InlineKeyboardBuilder()
    builder.button(text="🍻 Я в деле!", callback_data="drink_join")
    await callback.message.edit_text(current_text + f"\n✅ {user_name} присоединился!", reply_markup=builder.as_markup(), parse_mode="Markdown")
    await callback.answer("Ты в списке!")

@dp.message(Command("setrank"))
async def cmd_setrank(message: Message):
    try:
        args = message.text.split()
        target_id = int(args[1])
        rank = int(args[2])
        update_user(message.chat.id, target_id, "rank", rank)
        await message.reply(f"Ранг {rank} выдан пользователю {target_id}")
    except: await message.reply("Формат: /setrank ID РАНГ")

async def main():
    init_db()
    threading.Thread(target=run_flask, daemon=True).start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
    
