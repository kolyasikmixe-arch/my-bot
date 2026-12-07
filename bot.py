import asyncio
import logging
import os
import threading
from flask import Flask
from aiogram import Bot, Dispatcher
from aiogram.filters import Command

# --- Берем токен из переменных окружения Koyeb ---
TOKEN = os.getenv("9109915306:AAGsKzeh2ET9V-zI2aBXdpsCwuhIZz1KPqo")

# --- Flask для проверки Koyeb ---
app = Flask(__name__)

@app.route('/')
def health():
    return "OK"

def run_flask():
    port = int(os.getenv("PORT", 8000))
    app.run(host='0.0.0.0', port=port)

# --- Логика бота ---
bot = Bot(token=9109915306:AAGsKzeh2ET9V-zI2aBXdpsCwuhIZz1KPqo)
dp = Dispatcher()

@dp.message(Command("start"))
async def start_handler(message):
    await message.answer("Привет. Я хуесос.")

async def main():
    # Запускаем Flask в фоне
    threading.Thread(target=run_flask, daemon=True).start()
    # Запускаем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
    
