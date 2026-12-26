from pydantic import BaseModel, Field


class SubmitQuizRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    gender: str = Field(..., pattern="^(boy|girl)$")
    answers: list[int] = Field(..., min_length=7, max_length=7)
    question_ids: list[int] | None = None
    inviter_telegram_id: int | None = None


class DuelItemResponse(BaseModel):
    id: int
    duel_key: str | None = None
    role_1: str
    role_2: str
    movie_title: str
    match_percent: int
    emoji: str
    verdict: str
    is_revealed: bool
    friend_name: str | None = None


class InviterDuelResponse(BaseModel):
    inviter_name: str
    unlocked: bool
    required_invites: int
    current_invites: int
    duel_key: str | None = None
    role_1: str | None = None
    role_2: str | None = None
    movie_title: str | None = None
    match_percent: int | None = None
    emoji: str | None = None
    verdict: str | None = None


class PlayerDashboardResponse(BaseModel):
    telegram_id: int
    name: str
    gender: str
    share_link: str
    invites_count: int
    min_friends_to_unlock_duels: int
    duels_unlocked: bool
    reveal_stars_price: int
    reveal_invites_required: int
    is_vip_free: bool
    duels: list[DuelItemResponse] = []
    inviter_duel: InviterDuelResponse | None = None


class RevealInvoiceRequest(BaseModel):
    duel_id: int


class RevealInvoiceResponse(BaseModel):
    invoice_url: str


class RevealDuelRequest(BaseModel):
    duel_id: int
