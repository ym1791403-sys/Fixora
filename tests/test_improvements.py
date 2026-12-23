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

print(f"\n{passed} checks passed")
