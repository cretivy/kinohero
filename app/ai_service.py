import base64
import json
from collections import Counter
from google import genai
from google.genai import types

from app.config import settings
from app.questions import QUESTIONS

SCENE_PROMPTS: dict[str, str] = {
    "spiderman_girl": (
        "Create a photorealistic 9:16 vertical cinematic movie scene featuring the exact person from this photo. "
        "A masked red-and-blue web-slinging superhero is swinging high between city skyscrapers at golden hour "
        "while carrying this person safely in his arms. Preserve the person's exact face, facial features, hair, "
        "and likeness naturally, wearing stylish casual autumn clothes. Dramatic movie lighting and motion blur."
    ),
    "jack_girl": (
        "Create a photorealistic 9:16 vertical cinematic adventure movie scene featuring the exact person from this photo. "
        "She is dressed as a stylish pirate adventurer in a dark leather coat and pirate hat, standing side-by-side "
        "in a misty tropical jungle river next to a charismatic eccentric pirate captain with dreadlocks and bandana. "
        "Preserve her exact face, facial features, and likeness naturally. Cinematic film grain and lush green lighting."
    ),
    "spiderman_boy": (
        "Create a photorealistic 9:16 vertical cinematic movie scene at warm golden sunset on a rooftop. "
        "Three web-slinging superheroes in red-and-blue webbed suits are hugging shoulder-to-shoulder like best brothers. "
        "The middle hero has his mask off, showing the exact face, hair, and likeness of the person from this photo, "
        "smiling warmly, while the left and right heroes wear their red-and-blue masks. Photorealistic movie still."
    ),
}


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


async def generate_hero_scene_image(selfie_base64: str, scene_key: str) -> str:
    """Generate a cinematic scene featuring the user's selfie using Gemini image generation."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan.")

    prompt = SCENE_PROMPTS.get(scene_key)
    if not prompt:
        raise ValueError(f"Noto‘g‘ri sahna: {scene_key}")

    mime_type = "image/jpeg"
    raw_b64 = selfie_base64
    if "," in selfie_base64 and selfie_base64.startswith("data:"):
        header, raw_b64 = selfie_base64.split(",", 1)
        if "image/png" in header:
            mime_type = "image/png"
        elif "image/webp" in header:
            mime_type = "image/webp"

    selfie_bytes = base64.b64decode(raw_b64)

    client = genai.Client(api_key=settings.gemini_api_key)
    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash-image",
        contents=[
            types.Part.from_bytes(data=selfie_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
        ),
    )

    for candidate in response.candidates or []:
        if not candidate.content or not candidate.content.parts:
            continue
        for part in candidate.content.parts:
            if part.inline_data and part.inline_data.data:
                out_mime = part.inline_data.mime_type or "image/png"
                out_b64 = base64.b64encode(part.inline_data.data).decode("ascii")
                return f"data:{out_mime};base64,{out_b64}"

    raise RuntimeError("AI bu rasmni yarata olmadi. Iltimos, yuzingiz aniq ko‘ringan boshqa rasm yuklab ko‘ring.")
