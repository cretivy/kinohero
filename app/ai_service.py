import json
from google import genai
from google.genai import types

from app.config import settings
from app.duels_catalog import DUELS_CATALOG
from app.questions import QUESTIONS

_QUESTIONS_BY_ID: dict[int, dict] = {q["id"]: q for q in QUESTIONS}


def _format_answers(raw_answers: list[int] | dict) -> str:
    if isinstance(raw_answers, dict):
        q_ids = raw_answers.get("q_ids") or [q["id"] for q in QUESTIONS[:7]]
        ans_list = raw_answers.get("ans") or []
    else:
        q_ids = [q["id"] for q in QUESTIONS[:7]]
        ans_list = raw_answers

    lines: list[str] = []
    for idx, q_id in enumerate(q_ids):
        q = _QUESTIONS_BY_ID.get(q_id)
        if not q:
            continue
        opt_idx = ans_list[idx] if idx < len(ans_list) else 0
        opt_text = q["options"][opt_idx] if 0 <= opt_idx < 4 else q["options"][0]
        lines.append(f"- {q['question']} -> «{opt_text}»")
    return "\n".join(lines)


def resolve_duel_type(gender1: str, gender2: str) -> str:
    if gender1 == "boy" and gender2 == "boy":
        return "boy_boy"
    if gender1 == "girl" and gender2 == "girl":
        return "girl_girl"
    return "boy_girl"


async def generate_duel_match(
    gender_1: str,
    answers_1: list[int] | dict,
    gender_2: str,
    answers_2: list[int] | dict,
) -> dict:
    """Analyze both players' answers via Gemini and pick the best matching duel from the catalog."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan.")

    duel_type = resolve_duel_type(gender_1, gender_2)
    catalog = DUELS_CATALOG[duel_type]
    catalog_text = "\n".join(
        f'- key: "{d["key"]}" | {d["role_1"]} & {d["role_2"]} ({d["movie"]})'
        for d in catalog
    )

    system_prompt = (
        "Sen o‘zbek tilida juda qiziqarli, hazilomuz kino eksperti va duet tahlilchisisian.\n"
        "Quyidagi ro‘yxatdan ikkala odamning xarakteriga ENG MOS bitta kino duelini tanla:\n"
        f"{catalog_text}\n\n"
        "MUHIM QOIDA: 'verdict' matni ichida 2-odamning ismini UMUMAN YOZMA ('Siz va do‘stingiz...' deb yoz!).\n"
        "Faqat JSON formatida javob qaytar:\n"
        "{\n"
        '  "key": "yuqoridagi ro‘yxatdan tanlangan key",\n'
        '  "match_percent": 75 dan 99 gacha butun son,\n'
        '  "verdict": "Ikkalasining javoblariga qarab 2 gaplik juda kulgili va aniq o‘zbekcha tahlil (ismlarni yozmasdan!)"\n'
        "}"
    )

    user_prompt = (
        f"1-odam ({'yigit' if gender_1 == 'boy' else 'qiz'}) javoblari:\n{_format_answers(answers_1)}\n\n"
        f"2-odam ({'yigit' if gender_2 == 'boy' else 'qiz'}) javoblari:\n{_format_answers(answers_2)}\n\n"
        "Eng mos duelni tanla!"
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
    chosen_key = str(data.get("key", ""))
    matched = next((d for d in catalog if d["key"] == chosen_key), catalog[0])

    return {
        "duel_type": duel_type,
        "role_1": matched["role_1"],
        "role_2": matched["role_2"],
        "movie_title": matched["movie"],
        "match_percent": max(65, min(99, int(data.get("match_percent", 91)))),
        "emoji": matched["emoji"],
        "verdict": str(
            data.get(
                "verdict",
                "Siz va do‘stingiz birlashsangiz ham, tortishsangiz ham haqiqiy kino tomoshasiga aylanadi!",
            )
        ),
    }
