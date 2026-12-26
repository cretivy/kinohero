from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, PreCheckoutQuery, WebAppInfo
from sqlalchemy import func, select

from app.config import settings
from app.database import async_session_maker
from app.models import DuelMatch, PendingReferral, PlayerProfile, RevealPurchase

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    if not message.from_user or message.from_user.id not in settings.vip_free_telegram_ids:
        return

    async with async_session_maker() as db:
        players_count = int((await db.execute(select(func.count(PlayerProfile.id)))).scalar_one() or 0)
        pending_count = int((await db.execute(select(func.count(PendingReferral.id)))).scalar_one() or 0)
        duels_count = int((await db.execute(select(func.count(DuelMatch.id)))).scalar_one() or 0)
        reveals_count = int((await db.execute(select(func.count(RevealPurchase.id)))).scalar_one() or 0)

    await message.answer(
        "📊 <b>KinoHero Admin Statistika</b>\n\n"
        f"👤 Test tugatgan o‘yinchilar: <b>{players_count}</b> ta\n"
        f"🔗 Linkdan kirganlar (Pending): <b>{pending_count}</b> ta\n"
        f"⚔️ Yaratilgan duellar: <b>{duels_count}</b> ta\n"
        f"⭐ 5 Stars to‘lovlar: <b>{reveals_count}</b> ta"
    )


@router.pre_checkout_query()
async def handle_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def handle_successful_payment(message: Message) -> None:
    payment = message.successful_payment
    if not payment or not message.from_user:
        return

    duel_id: int | None = None
    parts = (payment.invoice_payload or "").split(":")
    if len(parts) == 3 and parts[2].isdigit():
        duel_id = int(parts[2])

    async with async_session_maker() as db:
        exists = (
            await db.execute(
                select(RevealPurchase.id).where(
                    RevealPurchase.charge_id == payment.telegram_payment_charge_id
                )
            )
        ).scalar_one_or_none()
        if not exists:
            db.add(
                RevealPurchase(
                    telegram_id=message.from_user.id,
                    duel_id=duel_id,
                    charge_id=payment.telegram_payment_charge_id,
                    used=False,
                )
            )
            await db.commit()

    await message.answer(
        "✅ <b>To‘lov muvaffaqiyatli qabul qilindi!</b>\n"
        "Endi Mini App'da do‘stingiz kimligini ochishingiz mumkin 👀"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    payload = (command.args or "").strip()
    base_url = settings.webapp_url.rstrip("/")

    webapp_url = f"{base_url}/"
    user_id = message.from_user.id if message.from_user else 0

    if payload.isdigit() and int(payload) != user_id and user_id:
        inviter_id = int(payload)
        webapp_url = f"{base_url}/?ref={inviter_id}"
        # Link bosilgan zahoti bazada saqlab qo'yamiz (Mini App'ni keyinroq ochsa ham referal yo'qolmasin!)
        async with async_session_maker() as db:
            already_pending = (
                await db.execute(
                    select(PendingReferral.id).where(PendingReferral.invited_telegram_id == user_id)
                )
            ).scalar_one_or_none()
            if not already_pending:
                db.add(PendingReferral(invited_telegram_id=user_id, inviter_telegram_id=inviter_id))
                await db.commit()

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⚔️ O‘yinni boshlash",
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        ]
    )
    await message.answer(
        "🎬 <b>Do‘sting bilan qaysi kino dueliga o‘xshaysiz?</b>\n\n"
        "1️⃣ Ismingni yoz, jinsingni tanla va <b>7 ta qiziqarli savolga</b> javob ber.\n"
        "2️⃣ Havolangni do‘stlaringga yubor.\n"
        "3️⃣ Do‘stlaring ham kirib o‘ynagach, AI sizlarni mashhur kino duellariga "
        "(<i>Tom va Jerri, Janob va Xonim Smit, Temir Odam vs Kapitan Amerika</i>) moslab beradi!\n\n"
        "👇 Tayyormisan? Boshladik:",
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
