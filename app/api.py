import random
from aiogram.types import LabeledPrice
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_service import generate_duel_match
from app.config import settings
from app.database import get_db
from app.duels_catalog import find_duel_key
from app.models import DuelMatch, PendingReferral, PlayerProfile, RevealPurchase
from app.questions import QUESTIONS
from app.schemas import (
    DuelItemResponse,
    InviterDuelResponse,
    PlayerDashboardResponse,
    RevealDuelRequest,
    RevealInvoiceRequest,
    RevealInvoiceResponse,
    SubmitQuizRequest,
)
from app.telegram_auth import TelegramWebAppUser, get_current_tg_user

router = APIRouter(prefix="/api", tags=["MiniApp API"])


def _build_share_link(telegram_id: int) -> str:
    return f"https://t.me/{settings.bot_username}?start={telegram_id}"


async def _get_invites_count(db: AsyncSession, telegram_id: int) -> int:
    result = await db.execute(
        select(func.count(PlayerProfile.id)).where(PlayerProfile.inviter_telegram_id == telegram_id)
    )
    return int(result.scalar_one() or 0)


async def _has_unused_reveal_credit(db: AsyncSession, telegram_id: int) -> RevealPurchase | None:
    stmt = (
        select(RevealPurchase)
        .where(RevealPurchase.telegram_id == telegram_id, RevealPurchase.used.is_(False))
        .order_by(RevealPurchase.created_at.asc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def _build_dashboard(db: AsyncSession, player: PlayerProfile) -> PlayerDashboardResponse:
    invites_count = await _get_invites_count(db, player.telegram_id)
    is_vip_free = player.telegram_id in settings.vip_free_telegram_ids
    duels_unlocked = invites_count >= settings.min_friends_to_unlock_duels or is_vip_free

    duels_list: list[DuelItemResponse] = []
    if duels_unlocked:
        rows = (
            await db.execute(
                select(DuelMatch)
                .where(DuelMatch.inviter_telegram_id == player.telegram_id)
                .order_by(DuelMatch.created_at.asc())
            )
        ).scalars().all()
        for d in rows:
            duels_list.append(
                DuelItemResponse(
                    id=d.id,
                    duel_key=find_duel_key(d.duel_type, d.movie_title, d.role_1, d.role_2),
                    role_1=d.role_1,
                    role_2=d.role_2,
                    movie_title=d.movie_title,
                    match_percent=d.match_percent,
                    emoji=d.emoji,
                    verdict=d.verdict,
                    is_revealed=d.is_revealed,
                    friend_name=d.friend_name if d.is_revealed else None,
                )
            )

    inviter_duel: InviterDuelResponse | None = None
    if player.inviter_telegram_id:
        match = (
            await db.execute(
                select(DuelMatch).where(
                    DuelMatch.inviter_telegram_id == player.inviter_telegram_id,
                    DuelMatch.friend_telegram_id == player.telegram_id,
                )
            )
        ).scalar_one_or_none()
        if match:
            unlocked = (
                invites_count >= settings.min_friends_for_inviter_duel
                or is_vip_free
                or settings.dev_mode
            )
            inviter_duel = InviterDuelResponse(
                inviter_name=match.inviter_name,
                unlocked=unlocked,
                required_invites=settings.min_friends_for_inviter_duel,
                current_invites=invites_count,
                duel_key=find_duel_key(match.duel_type, match.movie_title, match.role_1, match.role_2) if unlocked else None,
                role_1=match.role_1 if unlocked else None,
                role_2=match.role_2 if unlocked else None,
                movie_title=match.movie_title if unlocked else None,
                match_percent=match.match_percent if unlocked else None,
                emoji=match.emoji if unlocked else None,
                verdict=match.verdict if unlocked else None,
            )

    return PlayerDashboardResponse(
        telegram_id=player.telegram_id,
        name=player.name,
        gender=player.gender,
        share_link=_build_share_link(player.telegram_id),
        invites_count=invites_count,
        min_friends_to_unlock_duels=settings.min_friends_to_unlock_duels,
        duels_unlocked=duels_unlocked,
        reveal_stars_price=settings.reveal_stars_price,
        reveal_invites_required=settings.reveal_invites_required,
        is_vip_free=is_vip_free,
        duels=duels_list,
        inviter_duel=inviter_duel,
    )


@router.get("/bootstrap")
async def bootstrap(db: AsyncSession = Depends(get_db)):
    selected_questions = random.sample(QUESTIONS, k=min(7, len(QUESTIONS)))
    total_players = int((await db.execute(select(func.count(PlayerProfile.id)))).scalar_one() or 0)
    return {
        "bot_username": settings.bot_username,
        "min_friends_to_unlock_duels": settings.min_friends_to_unlock_duels,
        "min_friends_for_inviter_duel": settings.min_friends_for_inviter_duel,
        "reveal_stars_price": settings.reveal_stars_price,
        "reveal_invites_required": settings.reveal_invites_required,
        "total_players": total_players,
        "questions": selected_questions,
    }


@router.get("/me", response_model=PlayerDashboardResponse | None)
async def get_my_profile(
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    player = (
        await db.execute(select(PlayerProfile).where(PlayerProfile.telegram_id == tg_user.id))
    ).scalar_one_or_none()
    if not player:
        return None
    return await _build_dashboard(db, player)


@router.post("/submit-quiz", response_model=PlayerDashboardResponse)
async def submit_quiz(
    payload: SubmitQuizRequest,
    request: Request,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Ism bo‘sh bo‘lishi mumkin emas.")
    if any(ans < 0 or ans > 3 for ans in payload.answers):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri javob varianti.")

    stored_answers: dict = {
        "q_ids": payload.question_ids or [q["id"] for q in QUESTIONS[:7]],
        "ans": payload.answers,
    }

    player = (
        await db.execute(select(PlayerProfile).where(PlayerProfile.telegram_id == tg_user.id))
    ).scalar_one_or_none()

    inviter_id = payload.inviter_telegram_id
    if not inviter_id:
        pending = (
            await db.execute(
                select(PendingReferral).where(PendingReferral.invited_telegram_id == tg_user.id)
            )
        ).scalar_one_or_none()
        if pending:
            inviter_id = pending.inviter_telegram_id

    if inviter_id == tg_user.id:
        inviter_id = None

    if player:
        player.name = clean_name
        player.username = tg_user.username
        player.gender = payload.gender
        player.answers = stored_answers
        if player.inviter_telegram_id is None and inviter_id:
            player.inviter_telegram_id = inviter_id
    else:
        player = PlayerProfile(
            telegram_id=tg_user.id,
            name=clean_name,
            username=tg_user.username,
            gender=payload.gender,
            answers=stored_answers,
            inviter_telegram_id=inviter_id,
        )
        db.add(player)

    await db.commit()
    await db.refresh(player)

    if player.inviter_telegram_id:
        inviter = (
            await db.execute(
                select(PlayerProfile).where(PlayerProfile.telegram_id == player.inviter_telegram_id)
            )
        ).scalar_one_or_none()
        if inviter:
            existing_duel = (
                await db.execute(
                    select(DuelMatch).where(
                        DuelMatch.inviter_telegram_id == inviter.telegram_id,
                        DuelMatch.friend_telegram_id == player.telegram_id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_duel:
                try:
                    duel_data = await generate_duel_match(
                        inviter.gender,
                        inviter.answers,
                        player.gender,
                        player.answers,
                    )
                except Exception:
                    duel_data = {
                        "duel_type": "boy_boy",
                        "role_1": "Tom",
                        "role_2": "Jerri",
                        "movie_title": "Tom va Jerri",
                        "match_percent": 90,
                        "emoji": "🐱",
                        "verdict": "Siz va do‘stingiz birlashsangiz haqiqiy kino tomoshasiga aylanadi!",
                    }

                db.add(
                    DuelMatch(
                        inviter_telegram_id=inviter.telegram_id,
                        friend_telegram_id=player.telegram_id,
                        inviter_name=inviter.name,
                        friend_name=player.name,
                        duel_type=duel_data["duel_type"],
                        role_1=duel_data["role_1"],
                        role_2=duel_data["role_2"],
                        movie_title=duel_data["movie_title"],
                        match_percent=duel_data["match_percent"],
                        emoji=duel_data["emoji"],
                        verdict=duel_data["verdict"],
                        is_revealed=False,
                    )
                )
                await db.commit()

                bot = getattr(request.app.state, "bot", None)
                if bot is not None:
                    try:
                        inviter_count = await _get_invites_count(db, inviter.telegram_id)
                        if inviter_count >= settings.min_friends_to_unlock_duels:
                            msg = (
                                "🎉 <b>Tabriklaymiz!</b>\n\n"
                                f"{inviter_count} ta do‘stingiz testni tugatdi! "
                                "Endi Mini App'ga kirib barcha kino duellaringizni ko‘rishingiz mumkin ⚔️"
                            )
                        else:
                            msg = (
                                f"🔥 <b>Do‘stingiz testni tugatdi!</b> ({inviter_count}/{settings.min_friends_to_unlock_duels})\n"
                                f"Kamida {settings.min_friends_to_unlock_duels} ta do‘stingiz tugatgach, barcha duellar ochiladi!"
                            )
                        await bot.send_message(chat_id=inviter.telegram_id, text=msg)
                    except Exception:
                        pass

    return await _build_dashboard(db, player)


@router.post("/reveal/invoice", response_model=RevealInvoiceResponse)
async def create_reveal_invoice(
    payload: RevealInvoiceRequest,
    request: Request,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
):
    bot = getattr(request.app.state, "bot", None)
    if bot is None:
        raise HTTPException(status_code=503, detail="Bot ulanmagan.")

    invoice_url = await bot.create_invoice_link(
        title="👀 Do‘st ismini ochish",
        description="Ushbu kino duelidagi sirli do‘stingiz kimligini bilib oling!",
        payload=f"reveal:{tg_user.id}:{payload.duel_id}",
        currency="XTR",
        provider_token="",
        prices=[LabeledPrice(label="Do‘stni ochish", amount=settings.reveal_stars_price)],
    )
    return RevealInvoiceResponse(invoice_url=invoice_url)


@router.post("/reveal", response_model=PlayerDashboardResponse)
async def reveal_duel_friend(
    payload: RevealDuelRequest,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    player = (
        await db.execute(select(PlayerProfile).where(PlayerProfile.telegram_id == tg_user.id))
    ).scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Profil topilmadi.")

    duel = (
        await db.execute(
            select(DuelMatch).where(
                DuelMatch.id == payload.duel_id,
                DuelMatch.inviter_telegram_id == tg_user.id,
            )
        )
    ).scalar_one_or_none()
    if not duel:
        raise HTTPException(status_code=404, detail="Duel topilmadi.")

    if duel.is_revealed:
        return await _build_dashboard(db, player)

    invites_count = await _get_invites_count(db, tg_user.id)
    is_vip = tg_user.id in settings.vip_free_telegram_ids or settings.dev_mode
    can_unlock_by_invites = invites_count >= (
        settings.min_friends_to_unlock_duels + settings.reveal_invites_required
    )
    credit = None if (is_vip or can_unlock_by_invites) else await _has_unused_reveal_credit(db, tg_user.id)

    if not is_vip and not can_unlock_by_invites and credit is None:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Do‘st kimligini bilish uchun {settings.reveal_stars_price} ⭐ to‘lang yoki yana {settings.reveal_invites_required} ta tanish taklif qiling.",
        )

    duel.is_revealed = True
    if credit is not None:
        credit.used = True

    await db.commit()
    return await _build_dashboard(db, player)
