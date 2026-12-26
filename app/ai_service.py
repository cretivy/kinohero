import base64
import json
from collections import Counter
from pathlib import Path
from google import genai
from google.genai import types

from app.config import settings
from app.questions import QUESTIONS

SCENES_DIR = Path(__file__).resolve().parent.parent / "static" / "scenes"

SCENE_PROMPTS: dict[str, str] = {
    "spiderman_girl": (
        "You are given two images: Image 1 is a cinematic movie scene of Spider-Man swinging through a city "
        "while carrying a woman. Image 2 is a photo of a real user. "
        "Replace ONLY the woman (MJ) in Image 1 with the exact person from Image 2, preserving her real face, "
        "facial features, hair, and likeness naturally. Keep Spider-Man, his pose holding her, the dramatic "
        "city background, lighting, and cinematic motion blur identical to Image 1. Photorealistic movie still."
    ),
    "jack_girl": (
        "You are given two images: Image 1 is a cinematic movie scene of Captain Jack Sparrow and a pirate woman "
        "in a lush jungle river. Image 2 is a photo of a real user. "
        "Replace ONLY the woman on the right in Image 1 with the exact person from Image 2, preserving her real face, "
        "facial features, and likeness naturally while wearing the pirate outfit and hat. Keep Jack Sparrow, the pose, "
        "and the jungle river scene identical to Image 1. Photorealistic movie still."
    ),
    "spiderman_boy": (
        "You are given two images: Image 1 is a cinematic movie scene of three Spider-Men hugging together at sunset. "
        "Image 2 is a photo of a real user. "
        "Replace ONLY the middle Spider-Man's face and head in Image 1 with the exact person from Image 2, preserving "
        "his real face, hair, and likeness naturally while wearing the red-and-blue Spider-Man suit. Keep the left and "
        "right Spider-Men, the hugging pose, warm sunset lighting, and background identical to Image 1. Photorealistic movie still."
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
    """Integrate user's selfie into a movie scene using Gemini image generation."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY sozlanmagan.")

    scene_path = SCENES_DIR / f"{scene_key}.jpg"
    if not scene_path.exists():
        raise FileNotFoundError(f"Sahna rasmi topilmadi: {scene_key}")

    mime_type = "image/jpeg"
    raw_b64 = selfie_base64
    if "," in selfie_base64 and selfie_base64.startswith("data:"):
        header, raw_b64 = selfie_base64.split(",", 1)
        if "image/png" in header:
            mime_type = "image/png"
        elif "image/webp" in header:
            mime_type = "image/webp"

    selfie_bytes = base64.b64decode(raw_b64)
    scene_bytes = scene_path.read_bytes()
    prompt = SCENE_PROMPTS[scene_key]

    client = genai.Client(api_key=settings.gemini_api_key)
    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash-image",
        contents=[
            types.Part.from_bytes(data=scene_bytes, mime_type="image/jpeg"),
            types.Part.from_bytes(data=selfie_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
        ),
    )

    for candidate in response.candidates or []:
        for part in candidate.content.parts or []:
            if part.inline_data and part.inline_data.data:
                out_mime = part.inline_data.mime_type or "image/png"
                out_b64 = base64.b64encode(part.inline_data.data).decode("ascii")
                return f"data:{out_mime};base64,{out_b64}"

    raise RuntimeError("AI rasm yaratib bera olmadi. Boshqa aniqroq rasm bilan urinib ko‘ring.")
