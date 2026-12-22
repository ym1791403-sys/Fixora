"""AI Agent chat routing test (stubbed services, no network/keys). Run: PYTHONPATH=. python tests/test_agent_chat.py"""
import sys, types
for name in ["api.services.myfixit_service","api.services.unified_diagnosis"]:
    sys.modules[name]=types.ModuleType(name)
sys.modules["api.services.myfixit_service"].MyFixitGuideRetrievalService=type("G",(),{"search_guides":lambda s,query=None,limit=5:{"guides":[{"guide_id":1,"title":"iPhone 13 Battery Replacement","device_model":"iPhone 13","component":"Battery","difficulty":"Moderate","url":"https://example.com/g"}]}})
sys.modules["api.services.unified_diagnosis"].UnifiedDiagnosisService=type("D",(),{"diagnose":lambda s,d:{"severity":"MODERATE","possible_causes":[{"title_ar":"سخونة","title_en":"Overheating","repair_method_ar":"نضف المروحة","repair_method_en":"Clean fan"}],"troubleshooting_steps":[{"instruction_ar":"افصل الشاحن","instruction_en":"Unplug"}],"ai_analysis":{"configured":False}}})
admin=types.ModuleType("api.routers.admin"); admin._verify_supabase_bearer_user=lambda r:{"email":"t@t.t"}
sys.modules["api.routers.admin"]=admin
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.routers.agent import router
app=FastAPI(); app.include_router(router)
c=TestClient(app)
for msg in ["لابتوبي بيسخن وبيفصل","عايز دليل إصلاح بطارية","عايز أحجز فني","حالة طلباتي","في دخان من الشاحن","hello"]:
    r=c.post("/api/agent/chat",json={"message":msg,"lang":"ar"})
    j=r.json(); print(msg, r.status_code, j["intent"], j["reply"][:60], "guides",len(j["guides"]),"actions",[a["view"] for a in j["actions"]])
print("empty", c.post("/api/agent/chat",json={"message":""}).status_code)
print("v1", c.post("/api/v1/agent/chat",json={"message":"hello","lang":"en"}).status_code)
