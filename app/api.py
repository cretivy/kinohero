from collections import Counter
from aiogram.types import LabeledPrice
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai_service import analyze_character_with_ai, generate_hero_scene_image
from app.config import settings
from app.database import get_db
from app.models import AIResult, PhotoPurchase, User, Vote
from app.questions import QUESTIONS
from app.schemas import (
    AIResultResponse,
    PhotoGenerateRequest,
    PhotoGenerateResponse,
    PhotoInvoiceResponse,
    RegisterUserRequest,
    TargetUserResponse,
    UserProfileResponse,
    VoteRequest,
    VoteResponse,
)
from app.telegram_auth import TelegramWebAppUser, get_current_tg_user

router = APIRouter(prefix="/api", tags=["MiniApp API"])

_FACT_LABELS: dict[int, tuple[str, str]] = {
    0: ("⚡", "Muammo chiqsa"),
    3: ("💸", "1 mln $ bersa"),
    4: ("😅", "Zaif tomoni"),
    5: ("🎬", "Hayot janri"),
}


def _build_fun_facts(votes: list[Vote]) -> list[str]:
    if not votes:
        return []
    total = len(votes)
    facts: list[str] = []
    for q_idx, (icon, label) in _FACT_LABELS.items():
        counts = Counter(
            v.answers[q_idx] for v in votes if len(v.answers) > q_idx and 0 <= v.answers[q_idx] < 4
        )
        if not counts:
            continue
        opt_idx, cnt = counts.most_common(1)[0]
        pct = round((cnt / total) * 100)
        option_text = QUESTIONS[q_idx]["options"][opt_idx]
        facts.append(f"{icon} {label} ({pct}%): «{option_text}»")
    return facts[:3]


def _build_share_link(telegram_id: int) -> str:
    return f"https://t.me/{settings.bot_username}?start={telegram_id}"


async def _get_votes_count(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(select(func.count(Vote.id)).where(Vote.target_user_id == user_id))
    return int(result.scalar_one() or 0)


async def _has_unused_photo_credit(db: AsyncSession, telegram_id: int) -> PhotoPurchase | None:
    stmt = (
        select(PhotoPurchase)
        .where(PhotoPurchase.telegram_id == telegram_id, PhotoPurchase.used.is_(False))
        .order_by(PhotoPurchase.created_at.asc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


def _to_ai_response(ai: AIResult | None, votes: list[Vote] | None = None) -> AIResultResponse | None:
    if not ai:
        return None
    return AIResultResponse(
        character_name=ai.character_name,
        movie_title=ai.movie_title,
        similarity_percent=ai.similarity_percent,
        emoji=ai.emoji,
        summary=ai.summary,
        votes_snapshot=ai.votes_snapshot,
        fun_facts=_build_fun_facts(votes or []),
    )


@router.get("/bootstrap")
async def bootstrap():
    return {
        "bot_username": settings.bot_username,
        "min_votes_required": settings.min_votes_required,
        "photo_free_votes_required": settings.photo_free_votes_required,
        "photo_stars_price": settings.photo_stars_price,
        "questions": QUESTIONS,
    }


@router.get("/me", response_model=UserProfileResponse | None)
async def get_my_profile(
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .options(selectinload(User.ai_result), selectinload(User.votes_received))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        return None

    votes_count = len(user.votes_received)
    credit = await _has_unused_photo_credit(db, tg_user.id)
    photo_unlocked = (
        votes_count >= settings.photo_free_votes_required
        or credit is not None
        or tg_user.id in settings.vip_free_telegram_ids
        or settings.dev_mode
    )

    return UserProfileResponse(
        telegram_id=user.telegram_id,
        name=user.name,
        share_link=_build_share_link(user.telegram_id),
        votes_count=votes_count,
        min_votes_required=settings.min_votes_required,
        can_analyze=votes_count >= settings.min_votes_required,
        photo_free_votes_required=settings.photo_free_votes_required,
        photo_stars_price=settings.photo_stars_price,
        photo_unlocked=photo_unlocked,
        ai_result=_to_ai_response(user.ai_result, user.votes_received),
    )


@router.post("/me", response_model=UserProfileResponse)
async def register_or_update_me(
    payload: RegisterUserRequest,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Ism bo‘sh bo‘lishi mumkin emas.")

    stmt = (
        select(User)
        .options(selectinload(User.ai_result), selectinload(User.votes_received))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()

    if user:
        user.name = clean_name
        user.username = tg_user.username
    else:
        user = User(
            telegram_id=tg_user.id,
            name=clean_name,
            username=tg_user.username,
        )
        db.add(user)

    await db.commit()
    await db.refresh(user)

    votes_count = await _get_votes_count(db, user.id)
    credit = await _has_unused_photo_credit(db, tg_user.id)
    photo_unlocked = (
        votes_count >= settings.photo_free_votes_required
        or credit is not None
        or tg_user.id in settings.vip_free_telegram_ids
        or settings.dev_mode
    )

    return UserProfileResponse(
        telegram_id=user.telegram_id,
        name=user.name,
        share_link=_build_share_link(user.telegram_id),
        votes_count=votes_count,
        min_votes_required=settings.min_votes_required,
        can_analyze=votes_count >= settings.min_votes_required,
        photo_free_votes_required=settings.photo_free_votes_required,
        photo_stars_price=settings.photo_stars_price,
        photo_unlocked=photo_unlocked,
        ai_result=_to_ai_response(user.ai_result, user.votes_received if user.id else []),
    )


@router.get("/target/{target_telegram_id}", response_model=TargetUserResponse)
async def get_target_user(
    target_telegram_id: int,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    target = (
        await db.execute(select(User).where(User.telegram_id == target_telegram_id))
    ).scalar_one_or_none()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu foydalanuvchi hali o‘yinni boshlamagan.",
        )

    is_self = target.telegram_id == tg_user.id
    existing_vote = (
        await db.execute(
            select(Vote.id).where(
                Vote.target_user_id == target.id,
                Vote.voter_telegram_id == tg_user.id,
            )
        )
    ).scalar_one_or_none()

    return TargetUserResponse(
        telegram_id=target.telegram_id,
        name=target.name,
        already_voted=existing_vote is not None,
        is_self=is_self,
    )


@router.post("/vote", response_model=VoteResponse)
async def submit_vote(
    payload: VoteRequest,
    request: Request,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    if any(ans < 0 or ans > 3 for ans in payload.answers):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri javob varianti.")

    target = (
        await db.execute(select(User).where(User.telegram_id == payload.target_telegram_id))
    ).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")

    if target.telegram_id == tg_user.id:
        raise HTTPException(status_code=400, detail="O‘zingizga o‘zingiz ovoz bera olmaysiz.")

    existing = (
        await db.execute(
            select(Vote).where(
                Vote.target_user_id == target.id,
                Vote.voter_telegram_id == tg_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        votes_count = await _get_votes_count(db, target.id)
        return VoteResponse(
            success=True,
            message="Siz allaqachon ovoz bergansiz!",
            votes_count=votes_count,
        )

    vote = Vote(
        target_user_id=target.id,
        voter_telegram_id=tg_user.id,
        voter_name=tg_user.first_name,
        answers=payload.answers,
    )
    db.add(vote)
    await db.commit()

    votes_count = await _get_votes_count(db, target.id)

    bot = getattr(request.app.state, "bot", None)
    if bot is not None:
        try:
            if votes_count == settings.min_votes_required:
                text = (
                    f"🎉 <b>Tabriklaymiz, {target.name}!</b>\n\n"
                    f"Kamida {settings.min_votes_required} ta do‘stingiz ovoz berdi! "
                    "Endi Mini App'ga kirib Kino Afisha natijangizni ko‘rishingiz mumkin 🎬"
                )
            elif votes_count == settings.photo_free_votes_required:
                text = (
                    f"🔥 <b>SUPER YANGILIK, {target.name}!</b>\n\n"
                    f"{settings.photo_free_votes_required} ta do‘stingiz ovoz berdi! "
                    "Endi qahramon bilan <b>bepul AI rasm</b> yasash ochildi 📸"
                )
            else:
                text = (
                    f"🔥 <b>Yangi ovoz!</b> Do‘stlaringizdan biri siz haqingizdagi "
                    f"testga javob berdi ({votes_count}/{settings.min_votes_required})."
                )
            await bot.send_message(chat_id=target.telegram_id, text=text)
        except Exception:
            pass

    return VoteResponse(
        success=True,
        message="Ovozingiz qabul qilindi!",
        votes_count=votes_count,
    )


@router.post("/analyze", response_model=AIResultResponse)
async def analyze_my_character(
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .options(selectinload(User.votes_received), selectinload(User.ai_result))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Avval ismingizni kiriting.")

    votes_count = len(user.votes_received)
    if votes_count < settings.min_votes_required:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Natijani ochish uchun kamida {settings.min_votes_required} ta do‘stingiz ovoz berishi kerak.",
        )

    if user.ai_result and user.ai_result.votes_snapshot == votes_count:
        return _to_ai_response(user.ai_result, user.votes_received)

    votes_answers = [v.answers for v in user.votes_received]
    try:
        ai_data = await analyze_character_with_ai(user.name, votes_answers)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI tahlilida xatolik yuz berdi: {exc}",
        ) from exc

    if user.ai_result:
        user.ai_result.character_name = ai_data["character_name"]
        user.ai_result.movie_title = ai_data["movie_title"]
        user.ai_result.similarity_percent = ai_data["similarity_percent"]
        user.ai_result.emoji = ai_data["emoji"]
        user.ai_result.summary = ai_data["summary"]
        user.ai_result.votes_snapshot = votes_count
        ai_record = user.ai_result
    else:
        ai_record = AIResult(
            user_id=user.id,
            character_name=ai_data["character_name"],
            movie_title=ai_data["movie_title"],
            similarity_percent=ai_data["similarity_percent"],
            emoji=ai_data["emoji"],
            summary=ai_data["summary"],
            votes_snapshot=votes_count,
        )
        db.add(ai_record)

    await db.commit()
    await db.refresh(ai_record)
    return _to_ai_response(ai_record, user.votes_received)


@router.post("/photo/invoice", response_model=PhotoInvoiceResponse)
async def create_photo_invoice(
    request: Request,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
):
    bot = getattr(request.app.state, "bot", None)
    if bot is None:
        raise HTTPException(status_code=503, detail="Bot ulanmagan.")

    invoice_url = await bot.create_invoice_link(
        title="Qahramon bilan AI Kino Kadr",
        description="O‘zingizning rasmingizni mashhur kino qahramoni bilan bitta kadrda birlashtiring!",
        payload=f"photo:{tg_user.id}",
        currency="XTR",
        provider_token="",
        prices=[LabeledPrice(label="AI Kino Rasm", amount=settings.photo_stars_price)],
    )
    return PhotoInvoiceResponse(invoice_url=invoice_url)


@router.post("/photo/generate", response_model=PhotoGenerateResponse)
async def generate_photo_with_hero(
    payload: PhotoGenerateRequest,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    user = (
        await db.execute(select(User).where(User.telegram_id == tg_user.id))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")

    votes_count = await _get_votes_count(db, user.id)
    credit = await _has_unused_photo_credit(db, tg_user.id)

    is_free_by_votes = (
        votes_count >= settings.photo_free_votes_required
        or tg_user.id in settings.vip_free_telegram_ids
    )
    if not is_free_by_votes and credit is None and not settings.dev_mode:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"{settings.photo_stars_price} Stars to‘lang yoki {settings.photo_free_votes_required} ta do‘stingiz ovoz bersin.",
        )

    try:
        image_data_url = await generate_hero_scene_image(payload.selfie_base64, payload.scene_key)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Rasm yaratishda xatolik: {exc}",
        ) from exc

    # Faqat muvaffaqiyatli yaratilgandan keyin Stars kreditini ishlatilgan deb belgilaymiz
    if not is_free_by_votes and credit is not None:
        credit.used = True
        await db.commit()

    return PhotoGenerateResponse(image_data_url=image_data_url)
