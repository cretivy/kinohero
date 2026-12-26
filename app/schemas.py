from pydantic import BaseModel, Field


class RegisterUserRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)


class AIResultResponse(BaseModel):
    character_name: str
    movie_title: str
    similarity_percent: int
    emoji: str
    summary: str
    votes_snapshot: int
    fun_facts: list[str] = []


class UserProfileResponse(BaseModel):
    telegram_id: int
    name: str
    share_link: str
    votes_count: int
    min_votes_required: int
    can_analyze: bool
    duel_stars_price: int = 10
    duel_unlocked: bool = False
    ai_result: AIResultResponse | None = None


class TargetUserResponse(BaseModel):
    telegram_id: int
    name: str
    already_voted: bool
    is_self: bool


class VoteRequest(BaseModel):
    target_telegram_id: int
    answers: list[int] = Field(..., min_length=7, max_length=7)


class VoteResponse(BaseModel):
    success: bool
    message: str
    votes_count: int


class DuelInvoiceResponse(BaseModel):
    invoice_url: str


class DuelGenerateRequest(BaseModel):
    partner_name: str = Field(..., min_length=1, max_length=60)
    duel_type: str = Field(..., pattern="^(boy_boy|boy_girl|girl_girl)$")


class DuelResponse(BaseModel):
    person1_name: str
    person2_name: str
    role_1: str
    role_2: str
    movie_title: str
    match_percent: int
    emoji: str
    verdict: str
