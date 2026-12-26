from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai_service import analyze_character_with_ai
from app.config import settings
from app.database import get_db
from app.models import AIResult, Referral, SelfQuiz, User
from app.questions import QUESTIONS
from app.schemas import (
    AIResultResponse,
    RegisterUserRequest,
    SelfQuizRequest,
    UserProfileResponse,
)
from app.telegram_auth import TelegramWebAppUser, get_current_tg_user

router = APIRouter(prefix="/api", tags=["MiniApp API"])

_FACT_LABELS: dict[int, tuple[str, str]] = {
    0: ("⚡", "Muammo chiqsa"),
    3: ("💸", "1 mln $ bersa"),
    5: ("🎬", "Hayot janri"),
}


def _build_self_highlights(answers: list[int]) -> list[str]:
    if not answers:
        return []
    highlights: list[str] = []
    for q_idx, (icon, label) in _FACT_LABELS.items():
        if q_idx < len(answers) and 0 <= answers[q_idx] < 4:
            option_text = QUESTIONS[q_idx]["options"][answers[q_idx]]
            highlights.append(f"{icon} {label}: «{option_text}»")
    return highlights


def _build_share_link(telegram_id: int) -> str:
    return f"https://t.me/{settings.bot_username}?start={telegram_id}"


async def _get_invites_count(db: AsyncSession, telegram_id: int) -> int:
    result = await db.execute(
        select(func.count(Referral.id)).where(Referral.inviter_telegram_id == telegram_id)
    )
    return int(result.scalar_one() or 0)


def _to_ai_response(ai: AIResult | None, self_answers: list[int] | None = None) -> AIResultResponse | None:
    if not ai:
        return None
    return AIResultResponse(
        character_name=ai.character_name,
        movie_title=ai.movie_title,
        similarity_percent=ai.similarity_percent,
        emoji=ai.emoji,
        summary=ai.summary,
        votes_snapshot=ai.votes_snapshot,
        fun_facts=_build_self_highlights(self_answers or []),
    )


def _to_profile_response(user: User, invites_count: int) -> UserProfileResponse:
    self_answers = user.self_quiz.answers if user.self_quiz else None
    return UserProfileResponse(
        telegram_id=user.telegram_id,
        name=user.name,
        share_link=_build_share_link(user.telegram_id),
        votes_count=invites_count,
        min_votes_required=settings.min_votes_required,
        can_analyze=(invites_count >= settings.min_votes_required and user.self_quiz is not None),
        self_completed=user.self_quiz is not None,
        ai_result=_to_ai_response(user.ai_result, self_answers),
    )


@router.get("/bootstrap")
async def bootstrap():
    return {
        "bot_username": settings.bot_username,
        "min_votes_required": settings.min_votes_required,
        "questions": QUESTIONS,
    }


@router.get("/me", response_model=UserProfileResponse | None)
async def get_my_profile(
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .options(selectinload(User.ai_result), selectinload(User.self_quiz))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        return None

    invites_count = await _get_invites_count(db, user.telegram_id)
    return _to_profile_response(user, invites_count)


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
        .options(selectinload(User.ai_result), selectinload(User.self_quiz))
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
    user = (await db.execute(stmt)).scalar_one()
    invites_count = await _get_invites_count(db, user.telegram_id)
    return _to_profile_response(user, invites_count)


@router.post("/self-quiz", response_model=UserProfileResponse)
async def save_self_quiz(
    payload: SelfQuizRequest,
    request: Request,
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    if any(ans < 0 or ans > 3 for ans in payload.answers):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri javob varianti.")

    stmt = (
        select(User)
        .options(selectinload(User.ai_result), selectinload(User.self_quiz))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        user = User(
            telegram_id=tg_user.id,
            name=tg_user.first_name,
            username=tg_user.username,
        )
        db.add(user)
        await db.flush()

    if user.self_quiz:
        user.self_quiz.answers = payload.answers
    else:
        db.add(SelfQuiz(user_id=user.id, answers=payload.answers))

    # Taklif qilgan do'stga +1 hisoblash (bir marta)
    inviter_id = payload.inviter_telegram_id
    notify_inviter_id: int | None = None
    if inviter_id and inviter_id != tg_user.id:
        inviter_exists = (
            await db.execute(select(User.id).where(User.telegram_id == inviter_id))
        ).scalar_one_or_none()
        already_referred = (
            await db.execute(select(Referral.id).where(Referral.invited_telegram_id == tg_user.id))
        ).scalar_one_or_none()
        if inviter_exists and not already_referred:
            db.add(Referral(inviter_telegram_id=inviter_id, invited_telegram_id=tg_user.id))
            notify_inviter_id = inviter_id

    await db.commit()

    if notify_inviter_id is not None:
        bot = getattr(request.app.state, "bot", None)
        if bot is not None:
            try:
                inviter_count = await _get_invites_count(db, notify_inviter_id)
                if inviter_count >= settings.min_votes_required:
                    text = (
                        "🎉 <b>Tabriklaymiz!</b>\n\n"
                        f"{settings.min_votes_required} ta do‘stingiz havolangiz orqali o‘yinga qo‘shildi! "
                        "Endi Mini App'ga kirib <b>Kino Afishangizni</b> ochishingiz mumkin 🎬"
                    )
                else:
                    text = (
                        f"🔥 <b>Yangi do‘stingiz ({user.name}) o‘yinga qo‘shildi!</b> "
                        f"({inviter_count}/{settings.min_votes_required})"
                    )
                await bot.send_message(chat_id=notify_inviter_id, text=text)
            except Exception:
                pass

    user = (await db.execute(stmt)).scalar_one()
    invites_count = await _get_invites_count(db, user.telegram_id)
    return _to_profile_response(user, invites_count)


@router.post("/analyze", response_model=AIResultResponse)
async def analyze_my_character(
    tg_user: TelegramWebAppUser = Depends(get_current_tg_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .options(selectinload(User.self_quiz), selectinload(User.ai_result))
        .where(User.telegram_id == tg_user.id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user or not user.self_quiz:
        raise HTTPException(status_code=404, detail="Avval ismingizni kiritib, 7 ta savolga javob bering.")

    invites_count = await _get_invites_count(db, user.telegram_id)
    if invites_count < settings.min_votes_required:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Natijani ochish uchun kamida {settings.min_votes_required} ta do‘stingiz havolangiz orqali o‘ynashi kerak.",
        )

    if user.ai_result:
        return _to_ai_response(user.ai_result, user.self_quiz.answers)

    try:
        ai_data = await analyze_character_with_ai(user.name, user.self_quiz.answers)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI tahlilida xatolik yuz berdi: {exc}",
        ) from exc

    ai_record = AIResult(
        user_id=user.id,
        character_name=ai_data["character_name"],
        movie_title=ai_data["movie_title"],
        similarity_percent=ai_data["similarity_percent"],
        emoji=ai_data["emoji"],
        summary=ai_data["summary"],
        votes_snapshot=invites_count,
    )
    db.add(ai_record)
    await db.commit()
    await db.refresh(ai_record)
    return _to_ai_response(ai_record, user.self_quiz.answers)
