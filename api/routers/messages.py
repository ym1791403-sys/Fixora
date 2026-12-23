# -*- coding: utf-8 -*-
"""
Per-repair-request chat between the customer and the assigned technician.
Only the request owner, its assigned technician, or the exclusive admin may
read or write a request's messages. Backed by public.request_messages.
"""

from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException, Request

from api.services.db import DatabaseUnavailableError, postgrest_request
from api.routers import admin as admin_mod

router = APIRouter(tags=["messages"])


def _load_request_or_404(req_id: str) -> Dict[str, Any]:
    if not admin_mod._is_valid_request_id(req_id):
        raise HTTPException(status_code=404, detail="Repair request not found.")
    rows = postgrest_request(
        "repair_requests",
        {"select": "id,user_id,technician_id,user_name,technician_name",
         "id": f"eq.{req_id}"},
        use_service_role=True,
    ) or []
    if not rows:
        raise HTTPException(status_code=404, detail="Repair request not found.")
    return rows[0]


def _authorize_participant(request: Request, req_row: Dict[str, Any]):
    """Returns (user, role) when the caller is the owner, the technician, or admin."""
    user = admin_mod._verify_supabase_bearer_user(request)
    uid = str(user.get("id") or "")
    email = str(user.get("email") or "").strip().lower()
    if email == admin_mod.EXCLUSIVE_ADMIN_EMAIL:
        return user, "admin"
    if str(req_row.get("user_id") or "") == uid:
        return user, "customer"
    if str(req_row.get("technician_id") or "") == uid:
        return user, "technician"
    raise HTTPException(
        status_code=403,
        detail="Only the request customer, its technician, or the admin can access this chat.",
    )


@router.get("/api/requests/{req_id}/messages")
@router.get("/api/v1/requests/{req_id}/messages")
def list_request_messages(request: Request, req_id: str) -> Dict[str, Any]:
    req_row = _load_request_or_404(req_id)
    _authorize_participant(request, req_row)
    try:
        rows = postgrest_request(
            "request_messages",
            {"select": "id,request_id,sender_id,sender_name,sender_role,body,created_at",
             "request_id": f"eq.{req_id}", "order": "created_at.asc", "limit": "200"},
            use_service_role=True,
        ) or []
    except DatabaseUnavailableError:
        # Table not migrated yet in the live DB: report honestly instead of 500.
        return {"request_id": req_id, "messages": [], "chat_unavailable": True}
    return {"request_id": req_id, "messages": rows}


@router.post("/api/requests/{req_id}/messages")
@router.post("/api/v1/requests/{req_id}/messages")
async def send_request_message(request: Request, req_id: str) -> Dict[str, Any]:
    req_row = _load_request_or_404(req_id)
    user, role = _authorize_participant(request, req_row)
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid JSON body.")
    text = str((body or {}).get("body") or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="Message body required.")
    if len(text) > 2000:
        raise HTTPException(status_code=422, detail="Message too long (max 2000 characters).")
    sender_name = ((user.get("user_metadata") or {}).get("full_name")
                   or user.get("email") or "")
    try:
        created = postgrest_request(
            "request_messages",
            method="POST",
            body={
                "request_id": req_id,
                "sender_id": user.get("id"),
                "sender_name": sender_name,
                "sender_role": role,
                "body": text,
            },
            headers_extra={"Prefer": "return=representation"},
            use_service_role=True,
        )
    except DatabaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    # Notify the other side of this request's chat.
    other_id = None
    if role == "customer":
        other_id = req_row.get("technician_id")
    elif role == "technician":
        other_id = req_row.get("user_id")
    if other_id and str(other_id) != str(user.get("id")):
        admin_mod._notify_user(other_id, "رسالة جديدة في طلب الصيانة", text[:140],
                               notif_type="chat")
    row = created[0] if isinstance(created, list) and created else {
        "request_id": req_id, "sender_id": user.get("id"),
        "sender_role": role, "body": text,
    }
    return {"message": row}


# ---------------------------------------------------------------------------
# Per-center chat: a customer can message an approved center directly from
# its card in the centers section, without a repair request. One persistent
# conversation per (center_id, customer user_id). The center side is the
# account that owns the technicians row (technicians.user_id); the exclusive
# admin can also read/reply. Backed by public.center_messages (migration
# 20261223010000_center_messages.sql); until that runs, reads report
# chat_unavailable instead of failing.
# ---------------------------------------------------------------------------

def _center_chat_role(user: Dict[str, Any], center_row: Dict[str, Any]) -> str:
    """admin | center | customer for this caller against this center row."""
    email = str(user.get("email") or "").strip().lower()
    if email == admin_mod.EXCLUSIVE_ADMIN_EMAIL:
        return "admin"
    if center_row.get("user_id") and str(center_row["user_id"]) == str(user.get("id") or ""):
        return "center"
    return "customer"


def _resolve_thread_user(role: str, caller_uid: str, requested_user_id):
    """Which customer's thread is being accessed.

    Customers always get their own thread (any requested id is ignored, so
    one customer can never read another's conversation). Center/admin must
    name the customer thread explicitly.
    """
    if role == "customer":
        return caller_uid
    return str(requested_user_id or "").strip() or None


def _load_center_or_404(center_id: int) -> Dict[str, Any]:
    rows = postgrest_request(
        "technicians",
        {"select": "id,user_id,name,business_name,status", "id": f"eq.{center_id}"},
        use_service_role=True,
    ) or []
    if not rows:
        raise HTTPException(status_code=404, detail="Center not found.")
    return rows[0]


@router.get("/api/centers/{center_id}/conversations")
@router.get("/api/v1/centers/{center_id}/conversations")
def list_center_conversations(request: Request, center_id: int) -> Dict[str, Any]:
    """Customer threads for this center — center owner / admin only."""
    center = _load_center_or_404(center_id)
    user = admin_mod._verify_supabase_bearer_user(request)
    role = _center_chat_role(user, center)
    if role == "customer":
        raise HTTPException(status_code=403,
                            detail="Only the center or the admin can list its conversations.")
    try:
        rows = postgrest_request(
            "center_messages",
            {"select": "user_id,sender_name,sender_role,body,created_at",
             "center_id": f"eq.{center_id}", "order": "created_at.desc", "limit": "500"},
            use_service_role=True,
        ) or []
    except DatabaseUnavailableError:
        return {"center_id": center_id, "conversations": [], "chat_unavailable": True}
    threads: Dict[str, Dict[str, Any]] = {}
    for r in rows:  # newest first; first sighting per user is the latest message
        uid = str(r.get("user_id") or "")
        if not uid or uid in threads:
            continue
        threads[uid] = {
            "user_id": uid,
            "customer_name": r.get("sender_name") if r.get("sender_role") == "customer" else None,
            "last_message": r.get("body"),
            "last_at": r.get("created_at"),
        }
    return {"center_id": center_id, "conversations": list(threads.values())}


@router.get("/api/centers/{center_id}/messages")
@router.get("/api/v1/centers/{center_id}/messages")
def list_center_messages(request: Request, center_id: int, user_id: str = "") -> Dict[str, Any]:
    center = _load_center_or_404(center_id)
    user = admin_mod._verify_supabase_bearer_user(request)
    role = _center_chat_role(user, center)
    if role == "customer" and str(center.get("status") or "") != "approved":
        raise HTTPException(status_code=404, detail="Center not found.")
    thread_user = _resolve_thread_user(role, str(user.get("id") or ""), user_id)
    if not thread_user:
        return {"center_id": center_id, "role": role, "messages": [],
                "needs_thread": True}
    try:
        rows = postgrest_request(
            "center_messages",
            {"select": "id,center_id,user_id,sender_id,sender_name,sender_role,body,created_at",
             "center_id": f"eq.{center_id}", "user_id": f"eq.{thread_user}",
             "order": "created_at.asc", "limit": "200"},
            use_service_role=True,
        ) or []
    except DatabaseUnavailableError:
        return {"center_id": center_id, "role": role, "messages": [],
                "chat_unavailable": True}
    return {"center_id": center_id, "role": role, "user_id": thread_user,
            "messages": rows}


@router.post("/api/centers/{center_id}/messages")
@router.post("/api/v1/centers/{center_id}/messages")
async def send_center_message(request: Request, center_id: int) -> Dict[str, Any]:
    center = _load_center_or_404(center_id)
    user = admin_mod._verify_supabase_bearer_user(request)
    role = _center_chat_role(user, center)
    if role == "customer" and str(center.get("status") or "") != "approved":
        raise HTTPException(status_code=404, detail="Center not found.")
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid JSON body.")
    text = str((body or {}).get("body") or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="Message body required.")
    if len(text) > 2000:
        raise HTTPException(status_code=422, detail="Message too long (max 2000 characters).")
    thread_user = _resolve_thread_user(role, str(user.get("id") or ""),
                                       (body or {}).get("user_id"))
    if not thread_user:
        raise HTTPException(status_code=422,
                            detail="user_id (customer thread) required for center/admin replies.")
    sender_name = ((user.get("user_metadata") or {}).get("full_name")
                   or user.get("email") or "")
    if role == "center":
        sender_name = center.get("business_name") or center.get("name") or sender_name
    try:
        created = postgrest_request(
            "center_messages",
            method="POST",
            body={
                "center_id": center_id,
                "user_id": thread_user,
                "sender_id": user.get("id"),
                "sender_name": sender_name,
                "sender_role": role,
                "body": text,
            },
            headers_extra={"Prefer": "return=representation"},
            use_service_role=True,
        )
    except DatabaseUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    # Notify the other side of this center conversation.
    other_id = center.get("user_id") if role == "customer" else thread_user
    if other_id and str(other_id) != str(user.get("id")):
        admin_mod._notify_user(other_id, "رسالة جديدة في محادثة المركز", text[:140],
                               notif_type="chat")
    row = created[0] if isinstance(created, list) and created else {
        "center_id": center_id, "user_id": thread_user,
        "sender_id": user.get("id"), "sender_role": role, "body": text,
    }
    return {"message": row}
