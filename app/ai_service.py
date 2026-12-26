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


async def analyze_duel_with_ai(
    person1_name: str,
    person2_name: str,
    duel_type: str,
) -> dict:
    """Generate a famous movie duel/couple match between two people in Uzbek."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan.")

    type_instructions = {
        "boy_boy": (
            "Bu IKKI YIGIT o‘rtasidagi mashhur kino dueli yoki aka-uka/raqib tandemi bo‘lsin "
            "(masalan: Temir Odam vs Kapitan Amerika, Batman vs Joker, Sherlok Xolms vs Vatson, "
            "Tom vs Jerri, Dom Toretto vs Brayan, O‘rgimchak Odam vs Venum, Shrek vs Eshak)."
        ),
        "boy_girl": (
            "Bu YIGIT VA QIZ o‘rtasidagi mashhur kino juftligi yoki dueli bo‘lsin "
            "(masalan: Jek va Rouz (Titanik), O‘rgimchak Odam va MJ, Janob va Xonim Smit, "
            "Shrek va Fiona, Aladdin va Jasmin, Joker va Harli Kvinn, Deadpool va Vanessa)."
        ),
        "girl_girl": (
            "Bu IKKI QIZ o‘rtasidagi mashhur kino dugonalar yoki raqibalar dueli bo‘lsin "
            "(masalan: Wednesday va Enid, Elsa va Anna, Maleficent va Avrora, Barbie va Midge)."
        ),
    }

    system_prompt = (
        "Sen o‘zbek tilida juda qiziqarli, hazilomuz kino eksperti va duet/duel tahlilchisisan. "
        f"{type_instructions.get(duel_type, type_instructions['boy_girl'])}\n\n"
        "Ikkala insonning ismini ham inobatga olib, ularni mashhur kino dueliga/juftligiga mosla.\n"
        "Faqat JSON formatida javob qaytar:\n"
        "{\n"
        '  "role_1": "1-odamga mos kino qahramoni nomi",\n'
        '  "role_2": "2-odamga mos kino qahramoni nomi",\n'
        '  "movie_title": "Kino yoki multfilm nomi",\n'
        '  "match_percent": 75 dan 99 gacha butun son (moslik yoki duel kuchi),\n'
        '  "emoji": "1 ta mos emoji (masalan ⚔️ yoki ❤️‍🔥)",\n'
        '  "verdict": "Ikkala insonning ismini ishlatib, bu duetda kim g‘olib chiqishi yoki qanday sarguzasht bo‘lishi haqida 2-3 gaplik juda kulgili, hayotiy o‘zbekcha xulosa"\n'
        "}"
    )

    user_prompt = (
        f"1-inson ismi: {person1_name}\n"
        f"2-inson ismi: {person2_name}\n"
        f"Duel turi: {duel_type}\n\n"
        "Eng mos mashhur kino duelini/juftligini tanla va kulgili tahlil yoz!"
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.9,
            response_mime_type="application/json",
        ),
    )

    data = json.loads(response.text or "{}")
    return {
        "person1_name": person1_name,
        "person2_name": person2_name,
        "role_1": str(data.get("role_1", "Temir Odam")),
        "role_2": str(data.get("role_2", "Kapitan Amerika")),
        "movie_title": str(data.get("movie_title", "Qasoskorlar")),
        "match_percent": max(65, min(99, int(data.get("match_percent", 91)))),
        "emoji": str(data.get("emoji", "⚔️"))[:8],
        "verdict": str(
            data.get(
                "verdict",
                f"{person1_name} va {person2_name} birlashsa, har qanday ssenariyni portlatib yuborishadi!",
            )
        ),
    }
