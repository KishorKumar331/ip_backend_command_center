"""
dashboard/handler.py
GET /dashboard — platform overview

Phase 1: skeleton stub (returns 200, confirms layer is wired)
Phase 3: full implementation
"""
from shared.response import ok, server_error


def lambda_handler(event, context):
    try:
        return ok({
            "phase":    1,
            "status":   "skeleton — implement in Phase 3",
            "endpoint": "GET /dashboard",
        })
    except Exception as e:
        print(f"[dashboard] error: {e}")
        return server_error(str(e))
