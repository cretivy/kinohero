import json
from collections import Counter
from google import genai
from google.genai import types

from app.config import settings
from app.questions import QUESTIONS


def _summarize_votes(votes_answers: list[list[int]]) -> str:
    """Aggregate all friends' answers into readable Uzbek statistics for the AI."""
    lines: list[str] = []
    for q_idx, q in enumerate(QUESTIONS):
        counts = Counter(ans[q_idx] for ans in votes_answers if 0 <= ans[q_idx] < 4)
        stats = ", ".join(
            f"'{q['options'][opt_idx]}' ({cnt} ta ovoz)"
            for opt_idx, cnt in counts.most_common()
        )
        lines.append(f"{q['id']}. {q['question']}\n   Natija: {stats}")
    return "\n".join(lines)


async def analyze_character_with_ai(
    user_name: str,
    votes_answers: list[list[int]],
) -> dict:
    """Analyze friends' votes via Google Gemini and return structured Uzbek character match."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan (.env faylini tekshiring).")

    client = genai.Client(api_key=settings.gemini_api_key)
    aggregated = _summarize_votes(votes_answers)

    system_prompt = (
        "Sen o‘zbek tilida juda qiziqarli, hazilomuz va ijodiy tahlil qiladigan kino eksperti va "
        "do‘stona yumoristisan. Foydalanuvchining do‘stlari bergan ovozlarga qarab, uni dunyoga "
        "mashhur kino yoki multfilm qahramoniga o‘xshatib berasan (masalan: Jek Chittak, Temir odam, "
        "Shrek, O‘rgimchak odam, Sherlok Xolms, Kung-fu Panda Po, Deadpool, Garri Potter, Batman, "
        "Mikki Maus, Tom, Mister Bin, Joker, Tor va h.k.).\n\n"
        "Faqat JSON formatida javob qaytar:\n"
        "{\n"
        '  "character_name": "Qahramon nomi (o‘zbekcha)",\n'
        '  "movie_title": "Kino yoki multfilm nomi (o‘zbekcha)",\n'
        '  "similarity_percent": 75 dan 98 gacha butun son,\n'
        '  "emoji": "1 ta mos emoji",\n'
        '  "summary": "Do‘stlari tanlagan javoblarga aniq ishora qiladigan 2-3 gaplik juda kulgili, samimiy va esda qolarli o‘zbekcha xulosa"\n'
        "}"
    )

    user_prompt = (
        f"Foydalanuvchi ismi: {user_name}\n"
        f"Ovoz bergan do‘stlar soni: {len(votes_answers)} ta\n\n"
        f"Do‘stlarning javoblari statistikasi:\n{aggregated}\n\n"
        "Yuqoridagi ovozlarga asoslanib, eng mos kino/multfilm qahramonini tanla va kulgili tahlil yoz."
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
        "similarity_percent": max(50, min(99, int(data.get("similarity_percent", 87)))),
        "emoji": str(data.get("emoji", "🎬"))[:8],
        "summary": str(
            data.get(
                "summary",
                f"Do‘stlaring fikricha, {user_name} har qanday vaziyatdan kulgili va kutilmagan tarzda chiqib keta oladi!",
            )
        ),
    }
