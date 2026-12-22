# -*- coding: utf-8 -*-
"""ByteForce AI Agent chat.

Authenticated chat that routes a free-text message to the platform's real
tools: unified diagnosis (datasets + configured LLM), MyFixit guide search,
and technician/booking guidance. No API keys ever leave the server; when no
LLM is configured the agent still answers from the real datasets/tools and
says so instead of fabricating a reply.
"""
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.routers import admin as admin_mod
from api.services.myfixit_service import MyFixitGuideRetrievalService
from api.services.unified_diagnosis import UnifiedDiagnosisService

router = APIRouter(tags=["Agent"])
_guides = MyFixitGuideRetrievalService()
_diagnosis = UnifiedDiagnosisService()

TECH_WORDS = ("فني", "مركز صيانة", "احجز", "حجز", "طلب صيانة", "technician", "repair center", "book", "booking")
GUIDE_WORDS = ("دليل", "أدلة", "guide", "manual", "ازاي اصلح", "إزاي أصلح", "how to fix", "how to repair", "خطوات")
STATUS_WORDS = ("طلباتي", "حالة الطلب", "my requests", "request status", "تتبع")
SAFETY_WORDS = ("دخان", "حريق", "انتفاخ", "بطارية منتفخة", "smoke", "fire", "swollen", "burning smell", "ريحة حرق")
GREET_WORDS = ("سلام", "اهلا", "أهلا", "هاي", "hello", "hi", "hey")


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    lang: Optional[str] = "ar"
    history: List[Dict[str, Any]] = Field(default_factory=list, max_length=12)


def _is_ar(text: str, lang: Optional[str]) -> bool:
    if lang in ("ar", "en"):
        return lang == "ar"
    return bool(re.search(r"[\u0600-\u06FF]", text))


def _intent(text: str) -> str:
    low = text.lower()
    if any(w in low for w in SAFETY_WORDS):
        return "safety"
    if any(w in low for w in STATUS_WORDS):
        return "status"
    if any(w in low for w in TECH_WORDS):
        return "technicians"
    if any(w in low for w in GUIDE_WORDS):
        return "guides"
    if any(low.strip().startswith(w) for w in GREET_WORDS) and len(low) < 30:
        return "greeting"
    return "diagnosis"


def _guide_cards(query: str) -> List[Dict[str, Any]]:
    try:
        res = _guides.search_guides(query=query, limit=5)
    except Exception:
        return []
    cards = []
    for g in (res.get("guides") or [])[:5]:
        cards.append({
            "id": g.get("guide_id") or g.get("id"),
            "title": g.get("title") or "",
            "device": g.get("device_model") or g.get("category") or "",
            "component": g.get("component") or "",
            "difficulty": g.get("difficulty") or "",
            "url": g.get("url") or g.get("source_url") or "",
        })
    return cards


def _actions(intent: str, ar: bool) -> List[Dict[str, str]]:
    labels = {
        "diagnose": ("ابدأ تشخيص كامل", "Full diagnosis"),
        "guides": ("افتح أدلة الإصلاح", "Open repair guides"),
        "technicians": ("شوف الفنيين واحجز", "See technicians & book"),
        "dashboard": ("طلباتي", "My requests"),
    }
    views = {
        "safety": ["technicians", "diagnose"],
        "status": ["dashboard", "technicians"],
        "technicians": ["technicians", "diagnose"],
        "guides": ["guides", "technicians"],
        "greeting": ["diagnose", "guides", "technicians"],
        "diagnosis": ["diagnose", "guides", "technicians"],
    }[intent]
    return [{"view": v, "label": labels[v][0 if ar else 1]} for v in views]


@router.post("/api/agent/chat")
@router.post("/api/v1/agent/chat")
async def agent_chat(request: Request):
    admin_mod._verify_supabase_bearer_user(request)
    try:
        body = AgentChatRequest(**(await request.json()))
    except Exception:
        raise HTTPException(status_code=422, detail="message is required (1-2000 chars).")

    text = body.message.strip()
    ar = _is_ar(text, body.lang)
    intent = _intent(text)
    guides: List[Dict[str, Any]] = []
    diagnosis: Optional[Dict[str, Any]] = None
    reply = ""

    if intent == "safety":
        reply = ("⚠️ أوقف استخدام الجهاز فورًا وافصله عن الشاحن، وحطه بعيد عن أي حاجة قابلة للاشتعال. "
                 "متفتحوش بنفسك — احجز فني من سوق الفنيين.") if ar else (
                 "⚠️ Stop using the device now, unplug it, and keep it away from anything flammable. "
                 "Do not open it yourself — book a technician.")
    elif intent == "status":
        reply = ("طلباتك وحالتها موجودة في لوحة التحكم، وهتلاقي هناك كمان الشات مع الفني وتقييم الطلب بعد ما يخلص.") if ar else (
                 "Your requests and their status are in the dashboard, with technician chat and post-repair rating.")
    elif intent == "technicians":
        reply = ("تمام، دي خطوات الحجز: ١) افتح سوق الفنيين واختار المدينة والتخصص، ٢) قارن التقييمات وافتح صفحة المركز، "
                 "٣) دوس طلب صيانة واكتب الجهاز والعطل ورقمك، ٤) تابع الحالة والشات من لوحة التحكم. "
                 "السعر النهائي بيأكده المركز بعد الفحص — مش هخترع لك سعر.") if ar else (
                 "Booking steps: 1) open Technicians, filter by city/specialty, 2) compare ratings, "
                 "3) submit a repair request with device, fault and phone, 4) track status and chat in the dashboard. "
                 "The center confirms the final price after inspection.")
    elif intent == "greeting":
        reply = ("أهلًا بيك في ByteForce 👋 أنا الـ AI Agent. اكتب لي الجهاز والعطل (مثال: لابتوب Dell بيسخن وبيفصل) "
                 "وأشخصه لك، أو اطلب دليل إصلاح، أو أرشدك لحجز فني.") if ar else (
                 "Welcome to ByteForce 👋 I'm the AI Agent. Tell me the device and fault for a diagnosis, "
                 "ask for a repair guide, or let me guide you to booking a technician.")
    elif intent == "guides":
        guides = _guide_cards(text)
        reply = (f"لقيت {len(guides)} دليل مرتبط بطلبك من مكتبة MyFixit:" if guides else
                 "ملقيتش دليل مطابق بالاسم ده. جرّب تكتب اسم الجهاز والمكون بالإنجليزي (مثال: iPhone 13 battery) أو افتح مكتبة الأدلة وابحث هناك.") if ar else (
                 f"Found {len(guides)} matching MyFixit guides:" if guides else
                 "No matching guide found. Try device + component in English (e.g. iPhone 13 battery).")
    else:  # diagnosis
        try:
            result = _diagnosis.diagnose({"description": text, "device_category": "Unknown"})
        except Exception:
            result = {}
        causes = result.get("possible_causes") or []
        steps = result.get("troubleshooting_steps") or []
        ai = result.get("ai_analysis") or {}
        summary = (ai.get("diagnosis_summary_ar") if ar else ai.get("diagnosis_summary_en")) or ""
        diagnosis = {
            "severity": result.get("severity"),
            "causes": [
                {"title": c.get("title_ar" if ar else "title_en") or c.get("title_en") or "",
                 "fix": c.get("repair_method_ar" if ar else "repair_method_en") or ""}
                for c in causes[:3] if isinstance(c, dict)
            ],
            "steps": [
                (s.get("instruction_ar" if ar else "instruction_en") or "")
                for s in steps[:5] if isinstance(s, dict)
            ],
            "ai_configured": bool(ai.get("configured")),
        }
        guides = _guide_cards(text)
        if summary:
            reply = summary
        elif diagnosis["causes"]:
            top = diagnosis["causes"][0]["title"]
            reply = (f"بناءً على بيانات الإصلاح الحقيقية، أقرب سبب: {top}. التفاصيل والخطوات تحت، "
                     "ولتشخيص أدق افتح صفحة التشخيص واكتب البراند والموديل.") if ar else (
                     f"From real repair data, the closest cause is: {top}. Details below; "
                     "for a sharper result open full diagnosis with brand and model.")
        else:
            reply = ("محتاج تفاصيل أكتر عشان أشخص صح: نوع الجهاز والبراند والموديل، والعطل بيحصل إمتى بالضبط؟") if ar else (
                     "I need more detail: device type, brand, model, and exactly when the fault happens.")

    return {
        "reply": reply,
        "intent": intent,
        "lang": "ar" if ar else "en",
        "guides": guides,
        "diagnosis": diagnosis,
        "actions": _actions(intent, ar),
    }
