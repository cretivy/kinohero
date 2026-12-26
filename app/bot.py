from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy import func, select

from app.config import settings
from app.database import async_session_maker
from app.models import AIResult, Referral, SelfQuiz, User

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    async with async_session_maker() as db:
        users_count = int((await db.execute(select(func.count(User.id)))).scalar_one() or 0)
        quizzes_count = int((await db.execute(select(func.count(SelfQuiz.id)))).scalar_one() or 0)
        referrals_count = int((await db.execute(select(func.count(Referral.id)))).scalar_one() or 0)
        results_count = int((await db.execute(select(func.count(AIResult.id)))).scalar_one() or 0)

    await message.answer(
        "📊 <b>KinoHero Jonli Statistika</b>\n\n"
        f"👤 Jami o‘yinchilar: <b>{users_count}</b> ta\n"
        f"📝 Test topshirganlar: <b>{quizzes_count}</b> ta\n"
        f"🤝 Taklif orqali kirganlar: <b>{referrals_count}</b> ta\n"
        f"🎬 Ochilgan AI natijalar: <b>{results_count}</b> ta"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    payload = (command.args or "").strip()
    base_url = settings.webapp_url.rstrip("/")

    webapp_url = f"{base_url}/"
    if payload.isdigit() and int(payload) != (message.from_user.id if message.from_user else 0):
        webapp_url = f"{base_url}/?ref={payload}"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎬 O‘yinni boshlash",
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        ]
    )
    await message.answer(
        "🎭 <b>Qaysi mashhur kino qahramonisan?</b>\n\n"
        "1️⃣ Ismingni kirit va o‘zing haqingda <b>7 ta qiziqarli savolga</b> javob ber.\n"
        "2️⃣ Havolangni <b>4 ta do‘stingga</b> yubor (ular ham o‘z testini o‘ynashadi).\n"
        "3️⃣ 4 ta do‘sting o‘yinga qo‘shilgach, AI seni qaysi kino qahramoni ekaningni va "
        "<b>Kino Afishangni</b> ochib beradi!\n\n"
        "👇 Tayyormisan? Unda boshladik:",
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
