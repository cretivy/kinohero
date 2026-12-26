import json
from google import genai
from google.genai import types

from app.config import settings
from app.questions import QUESTIONS


def _format_answers(answers: list[int]) -> str:
    lines: list[str] = []
    for q_idx, q in enumerate(QUESTIONS):
        opt_idx = answers[q_idx] if q_idx < len(answers) else 0
        opt_text = q["options"][opt_idx] if 0 <= opt_idx < 4 else q["options"][0]
        lines.append(f"{q['id']}. {q['question']} -> «{opt_text}»")
    return "\n".join(lines)


def resolve_duel_type(gender1: str, gender2: str) -> str:
    if gender1 == "boy" and gender2 == "boy":
        return "boy_boy"
    if gender1 == "girl" and gender2 == "girl":
        return "girl_girl"
    return "boy_girl"


async def generate_duel_match(
    name_1: str,
    gender_1: str,
    answers_1: list[int],
    name_2: str,
    gender_2: str,
    answers_2: list[int],
) -> dict:
    """Analyze both players' answers via Gemini and match them to a famous movie duo/duel."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan.")

    duel_type = resolve_duel_type(gender_1, gender_2)

    type_rules = {
        "boy_boy": (
            "Ikkalasi ham YIGIT! Shuning uchun FAQAT ikkita erkak qahramon o‘rtasidagi mashhur kino dueli "
            "yoki tandemini tanla (masalan: Tom va Jerri, Temir Odam vs Kapitan Amerika, Batman vs Joker, "
            "Sherlok Xolms va Vatson, Dom Toretto va Brayan, Shrek va Eshak, O‘rgimchak Odam vs Venum)."
        ),
        "boy_girl": (
            "Biri YIGIT, biri QIZ! Shuning uchun mashhur kino juftligi yoki yigit-qiz duelini tanla "
            "(masalan: Janob va Xonim Smit, Jek va Rouz (Titanik), Shrek va Fiona, O‘rgimchak Odam va MJ, "
            "Aladdin va Jasmin, Joker va Harli Kvinn, Deadpool va Vanessa)."
        ),
        "girl_girl": (
            "Ikkalasi ham QIZ! Shuning uchun FAQAT ikkita ayol/qiz qahramon o‘rtasidagi mashhur kino dueli "
            "yoki dugonalar tandemini tanla (masalan: Wednesday va Enid, Elsa va Anna, Maleficent va Avrora, "
            "Barbie va Midge)."
        ),
    }

    system_prompt = (
        "Sen o‘zbek tilida juda qiziqarli, hazilomuz kino eksperti va duet tahlilchisisian. "
        f"{type_rules[duel_type]}\n\n"
        "MUHIM QOIDA: 'verdict' matni ichida 2-odamning ismini UMUMAN YOZMA (chunki 2-odamning ismi "
        "foydalanuvchiga sir saqlanadi, masalan 'Siz va do‘stingiz...' deb yoz!).\n\n"
        "Faqat JSON formatida javob qaytar:\n"
        "{\n"
        '  "role_1": "1-odamga mos qahramon nomi",\n'
        '  "role_2": "2-odamga mos qahramon nomi",\n'
        '  "movie_title": "Kino yoki multfilm nomi (o‘zbekcha)",\n'
        '  "match_percent": 75 dan 99 gacha butun son,\n'
        '  "emoji": "1 ta mos emoji (masalan ⚔️, 🔥, 😂, ❤️)",\n'
        '  "verdict": "Ikkalasining javoblariga qarab 2 gaplik juda kulgili va aniq o‘zbekcha tahlil (2-odamning ismini aytmasdan!)"\n'
        "}"
    )

    user_prompt = (
        f"1-odam ({'yigit' if gender_1 == 'boy' else 'qiz'}) javoblari:\n{_format_answers(answers_1)}\n\n"
        f"2-odam ({'yigit' if gender_2 == 'boy' else 'qiz'}) javoblari:\n{_format_answers(answers_2)}\n\n"
        "Eng mos mashhur kino duelini tanla!"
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
        "duel_type": duel_type,
        "role_1": str(data.get("role_1", "Tom")),
        "role_2": str(data.get("role_2", "Jerri")),
        "movie_title": str(data.get("movie_title", "Tom va Jerri")),
        "match_percent": max(65, min(99, int(data.get("match_percent", 91)))),
        "emoji": str(data.get("emoji", "⚔️"))[:8],
        "verdict": str(
            data.get(
                "verdict",
                "Siz va do‘stingiz birlashsangiz ham, tortishsangiz ham haqiqiy kino tomoshasiga aylanadi!",
            )
        ),
    }
