"""Per-center chat authorization tests (stubbed FastAPI/DB, no network).
Run: PYTHONPATH=. python tests/test_center_chat.py
"""
import sys
import types

# Stub fastapi (not installed in this env) with just what messages.py uses.
fastapi = types.ModuleType("fastapi")
class HTTPException(Exception):
    def __init__(self, status_code=None, detail=None):
        self.status_code = status_code
        self.detail = detail
class APIRouter:
    def __init__(self, *a, **kw):
        pass
    def get(self, *a, **kw):
        return lambda f: f
    def post(self, *a, **kw):
        return lambda f: f
fastapi.APIRouter = APIRouter
fastapi.HTTPException = HTTPException
fastapi.Request = object
sys.modules["fastapi"] = fastapi

# Stub DB + admin modules.
db = types.ModuleType("api.services.db")
class DatabaseUnavailableError(Exception):
    pass
db.DatabaseUnavailableError = DatabaseUnavailableError
db.postgrest_request = lambda *a, **kw: []
services = types.ModuleType("api.services")
services.db = db
sys.modules["api.services"] = services
sys.modules["api.services.db"] = db

routers = types.ModuleType("api.routers")
admin = types.ModuleType("api.routers.admin")
admin.EXCLUSIVE_ADMIN_EMAIL = "snsr19344@gmail.com"
admin._is_valid_request_id = lambda x: True
admin._verify_supabase_bearer_user = lambda request: {}
admin._notify_user = lambda *a, **kw: None
routers.admin = admin
api_pkg = types.ModuleType("api")
api_pkg.routers = routers
api_pkg.services = services
sys.modules["api"] = api_pkg
sys.modules["api.routers"] = routers
sys.modules["api.routers.admin"] = admin

import importlib.util
spec = importlib.util.spec_from_file_location(
    "messages", "api/routers/messages.py")
messages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(messages)

passed = 0
def check(name, cond):
    global passed
    assert cond, name
    passed += 1
    print("ok -", name)

center = {"id": 7, "user_id": "center-owner-uid", "status": "approved",
          "business_name": "مركز زوون", "name": "زوون"}

check("center owner role",
      messages._center_chat_role({"id": "center-owner-uid", "email": "c@x.com"}, center) == "center")
check("admin role by exclusive email",
      messages._center_chat_role({"id": "anyone", "email": "SNSR19344@gmail.com"}, center) == "admin")
check("other user is customer",
      messages._center_chat_role({"id": "cust-1", "email": "a@b.com"}, center) == "customer")
check("center without owner account: everyone customer/admin only",
      messages._center_chat_role({"id": "cust-1", "email": "a@b.com"},
                                 {"id": 9, "user_id": None}) == "customer")

check("customer thread is always own id (requested id ignored)",
      messages._resolve_thread_user("customer", "cust-1", "victim-uid") == "cust-1")
check("customer thread with no requested id",
      messages._resolve_thread_user("customer", "cust-1", "") == "cust-1")
check("center must name customer thread",
      messages._resolve_thread_user("center", "center-owner-uid", "cust-1") == "cust-1")
check("center without thread -> None (needs_thread)",
      messages._resolve_thread_user("center", "center-owner-uid", "") is None)
check("admin without thread -> None",
      messages._resolve_thread_user("admin", "admin-uid", None) is None)

print(f"\n{passed}/{passed} passed")
