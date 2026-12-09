import base64
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

NO_HUMANS_ENFORCEMENT = (
    "STRICT MANDATORY RULE: ABSOLUTELY NO HUMANS, NO PEOPLE, NO MEN, NO WOMEN, "
    "NO BOYS, NO GIRLS, NO CHILDREN, NO FACES, NO HANDS, NO BODY PARTS, "
    "NO SILHOUETTES, NO MANNEQUINS, NO PORTRAITS anywhere in the entire image "
    "or inside any laptop/phone screen. Show ONLY inanimate objects, luxury products, "
    "empty architectural interiors, decor, tools, food, vehicles, or abstract UI elements."
)

TEXT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
]

IMAGE_MODELS = [
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-lite-image",
]

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"

CONTENT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "headline_line1": {
            "type": "string",
            "description": "Short punchy Arabic headline first line (3-5 words max) targeting owners of this business niche.",
        },
        "headline_line2": {
            "type": "string",
            "description": "Short punchy Arabic headline second line (3-5 words max) highlighted in gold.",
        },
        "reel_sub_pill": {
            "type": "string",
            "description": "Short Arabic sentence for Reel scene 1 bottom pill (5-8 words).",
        },
        "reel_scene2_title": {
            "type": "string",
            "description": "Short Arabic title for Reel scene 2 top heading (4-6 words).",
        },
        "features": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Exactly 3 concise, persuasive Arabic benefits of having a custom website/app for this niche (each 3-6 words).",
        },
        "caption_ar": {
            "type": "string",
            "description": "Persuasive Gulf/Saudi friendly Arabic Instagram & Facebook caption with clean bullet points, emojis, and CTA mentioning phone/WhatsApp number.",
        },
        "hashtags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "8 to 10 relevant Arabic and UI/UX hashtags starting with #.",
        },
        "mockup_scene_en": {
            "type": "string",
            "description": "Detailed English visual description of what appears inside the floating laptop/smartphone UI screens and studio setting for this niche. MUST contain ZERO humans, zero people, zero faces, zero hands, zero silhouettes.",
        },
    },
    "required": [
        "headline_line1",
        "headline_line2",
        "reel_sub_pill",
        "reel_scene2_title",
        "features",
        "caption_ar",
        "hashtags",
        "mockup_scene_en",
    ],
}


def _extract_text_from_interaction(payload: Dict[str, Any]) -> Optional[str]:
    for step in reversed(payload.get("steps", [])):
        if step.get("type") == "model_output":
            parts = [
                c.get("text", "")
                for c in step.get("content", [])
                if c.get("type") == "text" and c.get("text")
            ]
            if parts:
                return "".join(parts)
    for out in reversed(payload.get("outputs", [])):
        if out.get("type") == "text" and out.get("text"):
            return out["text"]
    return None


def _extract_image_b64_from_interaction(payload: Dict[str, Any]) -> Optional[str]:
    for step in reversed(payload.get("steps", [])):
        if step.get("type") == "model_output":
            for c in reversed(step.get("content", [])):
                if c.get("type") == "image" and c.get("data"):
                    return c["data"]
    for out in reversed(payload.get("outputs", [])):
        if out.get("type") == "image" and out.get("data"):
            return out["data"]
    return None


def _post_interaction(body: Dict[str, Any], timeout_sec: int = 60) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    resp = requests.post(
        INTERACTIONS_URL,
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": API_REVISION,
        },
        json=body,
        timeout=timeout_sec,
    )
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:400]}")
    return resp.json()


def generate_copy_and_prompt(
    niche: Dict[str, Any],
    brand: Dict[str, Any],
    fmt: str,
) -> Dict[str, Any]:
    """Generate Arabic marketing copy + strict no-humans UI mockup prompt with strict HTTP timeout."""
    phone = brand["phone"]
    brand_name = brand["brand_name"]

    prompt = f"""أنت مدير إبداعي وخبير تسويق رقمي لوكالة تصميم مواقع وتطبيقات اسمها ({brand_name})، ورقم التواصل والواتساب الخاص بها هو ({phone}).

المطلوب تجهيز محتوى يومي جديد ومميز يستهدف أصحاب نشاط: **{niche['name_ar']}**
نوع المنشور اليوم: **{'فيديو ريلز عمودي (9:16)' if fmt == 'reel' else 'صورة بوست (4:5)'}**

الشروط الإلزامية:
1. اللهجة عربية احترافية سلسة وقريبة من السوق السعودي والخليجي، مقنعة لأصحاب الأعمال التجارية.
2. العناوين قصيرة جداً ومباشرة (3 إلى 5 كلمات لكل سطر) لتظهر بفخامة ووضوح في التصميم.
3. قائمة `features` تحتوي على **3 مزايا بالضبط** خاصة بهذا النشاط تحديداً (مثلاً للدهان والديكور: عرض الأعمال السابقة، حاسبة تكلفة تلقائية، حجز معاينة فورية).
4. الكابشن (`caption_ar`) يبدأ بسؤال أو جملة جاذبة، يوضح فائدة الموقع والتطبيق لهذا النشاط، ويختم بدعوة واضحة للتواصل واتساب أو اتصال على الرقم `{phone}` باسم `{brand_name}`.
5. حقل `mockup_scene_en` بالإنجليزية يصف تفاصيل واجهة الموقع/التطبيق المعروضة على اللابتوب والجوال وخلفية الاستوديو للنشاط ({niche['visual_scene_no_humans']}).
6. **شرط صارم لا يُكسر أبداً:** يمنع منعاً باتاً وجود أي إنسان (لا رجل، لا امرأة، لا طفل، لا وجه، لا يد، لا ظل بشري) في الوصف البصري `mockup_scene_en` — اعرض فقط منتجات، ديكورات فارغة، أدوات، مباني، أو واجهات نظيفة."""

    last_err = None
    for model_name in TEXT_MODELS:
        try:
            print(f"[MH Autopilot] Calling text model: {model_name}...", flush=True)
            payload = _post_interaction(
                {
                    "model": model_name,
                    "input": prompt,
                    "response_format": {
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": CONTENT_SCHEMA,
                    },
                },
                timeout_sec=45,
            )
            raw_text = _extract_text_from_interaction(payload)
            if not raw_text:
                raise RuntimeError("Empty text response from Gemini.")
            data = json.loads(raw_text)
            features = list(data.get("features") or [])[:3]
            while len(features) < 3:
                features.append("تصميم عصري سريع ومتجاوب")
            data["features"] = features

            if phone not in data.get("caption_ar", ""):
                data["caption_ar"] = (
                    data.get("caption_ar", "").rstrip()
                    + f"\n\n📞 للتواصل واتساب واتصال: {phone}"
                )
            print(f"[MH Autopilot] Text generated successfully via {model_name}.", flush=True)
            return data
        except Exception as exc:
            last_err = exc
            print(f"[MH Autopilot] Text model {model_name} failed: {exc}", flush=True)
            time.sleep(2)

    print(
        f"[MH Autopilot] All text models unavailable ({last_err}); using built-in Arabic template.",
        flush=True,
    )
    return get_offline_demo_content(niche, brand)


def build_image_prompt(niche: Dict[str, Any], content: Dict[str, Any], fmt: str) -> str:
    scene = content.get("mockup_scene_en") or niche["visual_scene_no_humans"]
    if fmt == "reel":
        devices = (
            "a sleek frameless iPhone 16 Pro floating gracefully in the center of the vertical frame "
            "displaying a high-end mobile app UI"
        )
        negative_space = (
            "generous clean solid dark emerald-obsidian negative space in the upper 28% and lower 30% "
            "of the vertical frame for clean typography overlays"
        )
    else:
        devices = (
            "a sleek modern MacBook Pro and an iPhone 16 Pro floating together at a refined isometric angle "
            "in the center of the frame displaying a matching luxury website and mobile app UI"
        )
        negative_space = (
            "generous clean dark emerald-charcoal studio negative space in the top 28% and bottom 25% "
            "of the frame for typography overlays"
        )

    return (
        f"Ultra-clean luxury commercial 3D product render of {devices} tailored for {niche['name_ar']}. "
        f"Inside the crisp minimalist UI screens: {scene}. "
        f"Background: deep royal emerald green and dark obsidian luxury studio with soft champagne-gold rim lighting, "
        f"{negative_space}. Photorealistic Apple-keynote agency showcase aesthetic, ultra sharp, clean studio lighting, "
        f"no logos, no watermarks, no text outside the device screens, use only minimal English UI labels or clean icons inside the screens (never render Arabic letters inside screens). "
        f"{NO_HUMANS_ENFORCEMENT}"
    )


def generate_mockup_image(
    niche: Dict[str, Any],
    content: Dict[str, Any],
    fmt: str,
    out_path: Path,
) -> Optional[Path]:
    """Generate zero-humans UI mockup via Gemini REST Interactions API with hard 65s socket timeout.
    Returns None if image models are unavailable/quota-limited so caller can seamlessly use CSS 3D fallback."""
    aspect_ratio = "9:16" if fmt == "reel" else "4:5"
    image_prompt = build_image_prompt(niche, content, fmt)

    for model_name in IMAGE_MODELS:
        try:
            print(f"[MH Autopilot] Calling image model: {model_name} (timeout 65s)...", flush=True)
            payload = _post_interaction(
                {
                    "model": model_name,
                    "input": image_prompt,
                    "response_format": {
                        "type": "image",
                        "aspect_ratio": aspect_ratio,
                        "image_size": "1K",
                    },
                },
                timeout_sec=65,
            )
            img_b64 = _extract_image_b64_from_interaction(payload)
            if not img_b64:
                raise RuntimeError(f"{model_name} returned no image payload.")

            out_path.parent.mkdir(parents=True, exist_ok=True)
            img_bytes = base64.b64decode(img_b64)
            out_path.write_bytes(img_bytes)
            print(
                f"[MH Autopilot] Mockup image generated ({len(img_bytes)} bytes) via {model_name}.",
                flush=True,
            )
            return out_path
        except Exception as exc:
            print(f"[MH Autopilot] Image model {model_name} failed: {exc}", flush=True)
            time.sleep(2)

    print(
        "[MH Autopilot] Gemini image models unavailable — switching to built-in 3D luxury UI mockup renderer.",
        flush=True,
    )
    return None


def get_offline_demo_content(niche: Dict[str, Any], brand: Dict[str, Any]) -> Dict[str, Any]:
    """Fallback sample content for local offline testing or API outage resilience."""
    phone = brand["phone"]
    brand_name = brand["brand_name"]
    name_ar = niche["name_ar"]
    if niche["id"] == "painting_decor":
        return {
            "headline_line1": "أبرز فخامة أعمالك في",
            "headline_line2": "الدهان والديكور بموقع وتطبيق",
            "reel_sub_pill": "اعرض مشاريعك واستقبل طلبات المعاينة بسهولة ✨",
            "reel_scene2_title": "موقع + تطبيق متكامل لنشاطك ✨",
            "features": [
                "معرض أعمال احترافي قبل وبعد",
                "حاسبة تكلفة وحجز معاينة فوري",
                "كتالوج ألوان وخامات تفاعلي",
            ],
            "caption_ar": (
                f"عملاؤك يبحثون عن الجودة والفخامة قبل ما يتواصلون معك! 🎨✨\n\n"
                f"مع موقع وتطبيق احترافي لنشاط {name_ar} من {brand_name}:\n"
                f"✅ اعرض أعمالك وتصاميمك السابقة بأسلوب فخم ومرتب\n"
                f"✅ كتالوج ألوان وخامات يسهّل على العميل الاختيار\n"
                f"✅ استقبال طلبات المعاينة والتسعير مباشرة على جوالك 24 ساعة\n\n"
                f"خلّي شغلك يسبق المنافسين ويجذب عملاء أكثر كل يوم 🚀\n"
                f"📞 تواصل معنا واتساب أو اتصال الآن: {phone}"
            ),
            "hashtags": [
                "#تصميم_مواقع",
                "#تصميم_تطبيقات",
                "#دهانات_وديكورات",
                "#ديكور_داخلي",
                "#تشطيبات",
                "#مقاولات",
                "#برمجة_مواقع",
                "#MH",
            ],
            "mockup_scene_en": niche["visual_scene_no_humans"],
        }

    return {
        "headline_line1": f"طوّر مبيعات {name_ar}",
        "headline_line2": "بموقع وتطبيق احترافي خاص بك",
        "reel_sub_pill": f"نموذج موقع وتطبيق متكامل لنشاط {name_ar} ✨",
        "reel_scene2_title": "واجهة احترافية تضاعف عملاءك ✨",
        "features": [
            "عرض خدماتك ومنتجاتك بفخامة",
            "حجز وطلب مباشر 24 ساعة",
            "تصميم سريع متوافق مع الجوال",
        ],
        "caption_ar": (
            f"جاهز تنقل نشاطك في {name_ar} لمستوى احترافي جديد؟ 🚀\n\n"
            f"في {brand_name} نصمم لك موقع وتطبيق مخصص لنشاطك:\n"
            f"✅ عرض مرتب وفخم لجميع خدماتك ومنتجاتك\n"
            f"✅ طلب وحجز مباشر بدون تعقيد وعلى مدار الساعة\n"
            f"✅ هوية بصرية راقية تزيد ثقة عملائك وتضاعف مبيعاتك\n\n"
            f"📞 تواصل معنا الآن واتساب أو اتصال: {phone}"
        ),
        "hashtags": [
            "#تصميم_مواقع",
            "#تصميم_تطبيقات",
            "#تطوير_أعمال",
            "#متاجر_الكترونية",
            "#برمجة_تطبيقات",
            "#تسويق_رقمي",
            "#MH",
        ],
        "mockup_scene_en": niche["visual_scene_no_humans"],
    }
