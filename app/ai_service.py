import json
from google import genai
from google.genai import types

from app.config import settings
from app.questions import QUESTIONS


def _format_self_answers(answers: list[int]) -> str:
    """Format the player's own 7 answers into readable Uzbek text for the AI."""
    lines: list[str] = []
    for q_idx, q in enumerate(QUESTIONS):
        opt_idx = answers[q_idx] if q_idx < len(answers) else 0
        opt_text = q["options"][opt_idx] if 0 <= opt_idx < 4 else q["options"][0]
        lines.append(f"{q['id']}. {q['question']}\n   Javobi: «{opt_text}»")
    return "\n".join(lines)


async def analyze_character_with_ai(
    user_name: str,
    self_answers: list[int],
) -> dict:
    """Analyze the player's own 7 answers via Google Gemini and return structured Uzbek character match."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan (.env faylini tekshiring).")

    client = genai.Client(api_key=settings.gemini_api_key)
    formatted = _format_self_answers(self_answers)

    system_prompt = (
        "Sen o‘zbek tilida juda qiziqarli, hazilomuz va ijodiy tahlil qiladigan kino eksperti va "
        "do‘stona yumoristisan. O‘yinchining 7 ta savolga bergan javoblariga qarab, uni dunyoga "
        "mashhur kino yoki multfilm qahramoniga o‘xshatib berasan (masalan: Jek Chittak, Temir odam, "
        "Shrek, O‘rgimchak odam, Sherlok Xolms, Kung-fu Panda Po, Deadpool, Garri Potter, Batman, "
        "Wednesday, Elsa, Barbie, Joker, Mister Bin, Tor va h.k.).\n\n"
        "Faqat JSON formatida javob qaytar:\n"
        "{\n"
        '  "character_name": "Qahramon nomi (o‘zbekcha)",\n'
        '  "movie_title": "Kino yoki multfilm nomi (o‘zbekcha)",\n'
        '  "similarity_percent": 75 dan 98 gacha butun son,\n'
        '  "emoji": "1 ta mos emoji",\n'
        '  "summary": "O‘yinchi tanlagan javoblarga aniq ishora qiladigan 2-3 gaplik juda kulgili, samimiy va esda qolarli o‘zbekcha xulosa"\n'
        "}"
    )

    user_prompt = (
        f"O‘yinchi ismi: {user_name}\n\n"
        f"Uning 7 ta savolga bergan javoblari:\n{formatted}\n\n"
        "Yuqoridagi javoblarga asoslanib, eng mos kino/multfilm qahramonini tanla va kulgili tahlil yoz."
    )

    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.85,
            response_mime_type="application/json",
        ),
    )

    content = response.text or "{}"
    data = json.loads(content)

    return {
        "character_name": str(data.get("character_name", "Jek Chittak")),
        "movie_title": str(data.get("movie_title", "Karib dengizi qaroqchilari")),
        "similarity_percent": max(50, min(99, int(data.get("similarity_percent", 89)))),
        "emoji": str(data.get("emoji", "🎬"))[:8],
        "summary": str(
            data.get(
                "summary",
                f"{user_name} har qanday vaziyatdan kulgili va kutilmagan tarzda chiqib keta oladigan haqiqiy kino qahramoni!",
            )
        ),
    }
