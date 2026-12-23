"""Improvements 1-6 logic tests (stubbed DB, no network/keys).
Run: PYTHONPATH=. python tests/test_improvements.py
"""
import sys
import types

# Stub DB layer before importing services.
db = types.ModuleType("api.services.db")
class DatabaseUnavailableError(Exception):
    pass
db.DatabaseUnavailableError = DatabaseUnavailableError
db.search_repair_guides = lambda **kw: {"guides": []}
db.get_repair_guide_by_id = lambda gid: None
db.postgrest_request = lambda *a, **kw: []
db.get_table_count = lambda *a, **kw: 0
db.save_diagnosis_report = lambda *a, **kw: None
db.save_verified_repair_feedback = lambda *a, **kw: {}
sys.modules["api.services.db"] = db

# Stub unified-diagnosis heavy dependencies; keep myfixit real.
for name, attrs in {
    "api.services.openrepair_service": {"OpenRepairAnalysisService": object},
    "api.services.backblaze_service": {"BackblazeFailurePredictionService": object},
    "api.services.symptom_extractor": {"extract_fault_signals": lambda **kw: {}},
    "api.services.media_resolver": {
        "resolve_device_image": lambda *a, **kw: {},
        "fetch_ifixit_live_guide": lambda *a, **kw: None,
    },
    "api.services.ai_engine": {"AIAssistantService": object},
    "api.services.usb_diagnostics": {"analyze_cable_telemetry": lambda **kw: None},
    "api.services.translator": {
        "translate_repair_text": lambda x, **kw: x,
        "translate_guide_title_ar": lambda *a, **kw: "",
        "translate_tool_ar": lambda x: x,
        "translate_cluster_ar": lambda x: x,
        "translate_status_ar": lambda x: x,
        "has_substantial_arabic": lambda x: False,
    },
}.items():
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod

from api.services.myfixit_service import (
    MyFixitGuideRetrievalService, _dedupe_guides, _expand_component_terms, _relevance_score,
)
from api.services.unified_diagnosis import build_repair_estimate

passed = 0
def check(name, cond):
    global passed
    assert cond, f"FAILED: {name}"
    passed += 1
    print("ok -", name)

# 2) Dedupe by id and near-duplicate title/model/component
guides = [
    {"guide_id": 1, "title": "iPhone 13 Screen Replacement", "device_model": "iPhone 13", "component": "Screen"},
    {"guide_id": 1, "title": "iPhone 13 Screen Replacement", "device_model": "iPhone 13", "component": "Screen"},
    {"guide_id": 2, "title": "iPhone 13 Screen Replacement", "device_model": "iPhone 13", "component": "Screen"},
    {"guide_id": 3, "title": "iPhone 13 Battery Replacement", "device_model": "iPhone 13", "component": "Battery"},
]
check("dedupe removes id + near duplicates", len(_dedupe_guides(guides)) == 2)

# 2) Relevance: exact model+component beats generic
screen = {"title": "iPhone 13 Screen Replacement", "device_model": "iPhone 13", "component": "Screen"}
case = {"title": "iPhone Case Guide", "device_model": "iPhone", "component": "Case"}
check("relevance ranks screen guide first",
      _relevance_score(screen, ["iphone", "13", "screen"]) > _relevance_score(case, ["iphone", "13", "screen"]))

# 1) Synonym expansion
check("screen expands to display/lcd", "display" in _expand_component_terms(["screen"]))

# 1) find_best_guide picks correct component, not wrong-component guide
svc = MyFixitGuideRetrievalService()
pool = [
    {"guide_id": 10, "title": "Dell XPS 15 Battery Replacement", "device_model": "Dell XPS 15",
     "component": "Battery", "thumbnail_url": "x"},
    {"guide_id": 11, "title": "Dell XPS 15 Display Replacement", "device_model": "Dell XPS 15",
     "component": "Display", "thumbnail_url": "x"},
]
svc.search_guides = lambda query=None, category=None, limit=10, **kw: {"guides": list(pool)}
svc.get_guide_by_id = lambda gid: next(g for g in pool if g["guide_id"] == gid)
res = svc.find_best_guide(category="Laptop", brand="Dell", model="XPS 15", component_terms=["screen"])
check("matching picks display guide for screen fault", res["guide"]["guide_id"] == 11)
check("match score reported", isinstance(res.get("match_score"), (int, float)))

# 1) No component match -> honest no guide instead of wrong guide
svc2 = MyFixitGuideRetrievalService()
svc2.search_guides = lambda query=None, category=None, limit=10, **kw: {"guides": [pool[0]]}
svc2.get_guide_by_id = lambda gid: pool[0]
res2 = svc2.find_best_guide(category="Laptop", brand="Dell", model="XPS 15", component_terms=["keyboard"])
check("no wrong-component fallback guide", res2["guide"] is None)

# 4) Estimate is a labeled range, severity scales it
est = build_repair_estimate("Smartphone", "screen display", "moderate", guide_minutes=40, difficulty="moderate")
check("estimate range ordered", 0 < est["cost_low_egp"] < est["cost_high_egp"])
check("estimate time range ordered", 0 < est["time_low_minutes"] < est["time_high_minutes"])
check("estimate labeled not a quote", est["is_estimate_not_quote"] is True and "ليس" in est["note_ar"])
est_critical = build_repair_estimate("Smartphone", "screen display", "critical", guide_minutes=40)
check("critical severity raises estimate", est_critical["cost_high_egp"] > est["cost_high_egp"])


# --- Live bug 1: Cairo governorate filter must match Cairo-located listings ---
# Stub fastapi + admin router so marketplace imports without the web stack.
fastapi = types.ModuleType("fastapi")
class _Router:
    def __init__(self, *a, **kw): pass
    def get(self, *a, **kw):
        return lambda fn: fn
    def post(self, *a, **kw):
        return lambda fn: fn
fastapi.APIRouter = _Router
fastapi.HTTPException = type("HTTPException", (Exception,), {})
fastapi.Query = lambda default=None, **kw: default
fastapi.Request = object
sys.modules.setdefault("fastapi", fastapi)
admin_mod = types.ModuleType("api.routers.admin")
sys.modules.setdefault("api.routers.admin", admin_mod)
from api.routers.marketplace import _matches_city_filter

check("Cairo filter matches Nasr City in address",
      _matches_city_filter("", "Nasr City, Abbas El Akkad St", "Cairo"))
check("Arabic Cairo filter matches Maadi city",
      _matches_city_filter("Maadi", "", "القاهرة"))
check("Cairo filter matches Heliopolis Arabic address",
      _matches_city_filter("الفيوم", "مصر الجديدة", "القاهرة"))
check("Cairo filter rejects Fayoum listing",
      not _matches_city_filter("Fayoum", "شارع الجمهورية", "Cairo"))
check("all filter matches everything",
      _matches_city_filter("Fayoum", "", "all"))

# --- Live bug 2: duplicate guides (same title, variant model/component) ---
dup_guides = [
    {"guide_id": 21, "title": "Game Boy Advance Screen Replacement",
     "device_model": "Game Boy Advance", "component": "Screen"},
    {"guide_id": 22, "title": "Game Boy Advance Screen Replacement",
     "device_model": "Nintendo Game Boy Advance", "component": "Display",
     "thumbnail_url": "img", "summary": "Full steps with photos " * 6, "step_count": 18},
    {"guide_id": 23, "title": "Game Boy Advance Screen Replacement",
     "device_model": "Game Boy Advance", "component": "LCD"},
    {"guide_id": 24, "title": "Game Boy Advance Battery Replacement",
     "device_model": "Game Boy Advance", "component": "Battery"},
]
deduped = _dedupe_guides(dup_guides)
check("screen duplicates collapse to one", len(deduped) == 2)
check("most complete duplicate kept", deduped[0]["guide_id"] == 22)
check("different part kept separate", deduped[1]["guide_id"] == 24)

# --- Live data 2026-12-23: title variants defeated title-based dedupe ---
# Actual /api/guides rows (ids/titles/device/component as returned live).
live_guides = [
    {"guide_id": 2002, "title": "Game Boy Advance Screen Replacement",
     "device_model": "Game Boy Advance", "component": "Screen"},
    {"guide_id": 2010, "title": "Game Boy Advance Buttons and LCD Screen Replacement",
     "device_model": "Game Boy Advance", "component": "Buttons and LCD Screen"},
    {"guide_id": 2012, "title": "Game Boy Advance LCD Screen Replacement",
     "device_model": "Game Boy Advance", "component": "LCD Screen",
     "thumbnail_url": "img", "summary": "Full steps " * 8, "step_count": 20},
    {"guide_id": 2014, "title": "Game Boy Advance LCD Screen and Front Cover Replacement",
     "device_model": "Game Boy Advance", "component": "LCD Screen and Front Cover"},
    {"guide_id": 1304, "title": "Nintendo DS Bottom LCD Screen Replacement",
     "device_model": "Nintendo DS", "component": "Bottom LCD Screen"},
    {"guide_id": 1305, "title": "Nintendo DS Upper LCD Screen Replacement",
     "device_model": "Nintendo DS", "component": "Top LCD Screen"},
    {"guide_id": 1284, "title": "LG VX5200 Screen Replacement",
     "device_model": "LG VX5200", "component": "Screen"},
    {"guide_id": 1926, "title": "LG VX5200 LCD screen Replacement",
     "device_model": "LG VX5200", "component": "LCD screen"},
    {"guide_id": 2008, "title": "Game Boy Advance Back Panel Replacement",
     "device_model": "Game Boy Advance", "component": "Back Panel"},
]
live_deduped = _dedupe_guides(live_guides)
check("live GBA/DS/LG screen variants dedupe to one each",
      [g["guide_id"] for g in live_deduped] == [2012, 1304, 1284, 2008])

# --- Live data 2026-12-23: certified centers are 3, all Fayoum ---
# Actual stored values (city/address) from the technicians table.
check("real Fayoum center matches Fayoum filter",
      _matches_city_filter("الفيوم", "الفيوم شارع السنترال", "Fayoum"))
check("real Fayoum center correctly rejected by Cairo filter",
      not _matches_city_filter("الفيوم", "الفيوم شارع السنترال", "Cairo"))
# A future Cairo certified center in the same stored shape must match.
check("Cairo certified center (Arabic city) matches Cairo value",
      _matches_city_filter("القاهرة", "مدينة نصر شارع عباس العقاد", "Cairo"))
check("Cairo certified center matches Arabic filter label",
      _matches_city_filter("القاهرة", "المعادي", "القاهرة"))

print(f"\n{passed} checks passed")
