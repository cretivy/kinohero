from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    payload = (command.args or "").strip()
    base_url = settings.webapp_url.rstrip("/")

    # Agar do'sti ?start=<user_id> havolasi orqali kirgan bo'lsa
    if payload.isdigit() and int(payload) != (message.from_user.id if message.from_user else 0):
        target_id = payload
        webapp_url = f"{base_url}/?target={target_id}"
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🎬 Do‘stingizga baho berish",
                        web_app=WebAppInfo(url=webapp_url),
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="🎮 O‘zim ham o‘ynayman",
                        web_app=WebAppInfo(url=f"{base_url}/"),
                    )
                ],
            ]
        )
        await message.answer(
            "🍿 <b>Salom! Do‘stingiz sizdan yordam so‘ramoqda!</b>\n\n"
            "U qaysi mashhur kino yoki multfilm qahramoniga o‘xshashini bilmoqchi. "
            "7 ta qiziqarli savolga javob bering — AI natijani chiqarib beradi!\n\n"
            "👇 Boshlash uchun tugmani bosing:",
            reply_markup=keyboard,
        )
        return

    # Asosiy foydalanuvchi uchun oddiy /start
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎬 O‘yinni boshlash",
                    web_app=WebAppInfo(url=f"{base_url}/"),
                )
            ]
        ]
    )
    await message.answer(
        "🎭 <b>Do‘stlaring seni qaysi kino qahramoniga o‘xshatadi?</b>\n\n"
        "1️⃣ Ismingni kirit va unikal havola ol.\n"
        "2️⃣ Havolani kamida 3 ta do‘stingga yubor.\n"
        "3️⃣ Do‘stlaring 7 ta kulgili savolga javob bergach, AI seni qaysi kino qahramoniga "
        "o‘xshashligingni va necha foiz mos kelishingni aytib beradi!\n\n"
        "👇 Tayyormisan? Unda ketdik:",
        reply_markup=keyboard,
    )


def create_bot_and_dispatcher() -> tuple[Bot, Dispatcher]:
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)
    return bot, dp
