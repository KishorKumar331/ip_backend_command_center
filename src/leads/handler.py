"""
leads/handler.py
GET  /leads
GET  /leads/today
GET  /leads/funnel
PATCH /leads/{company}/{lead_id}

Phase 1: skeleton stub
Phase 5: full implementation
"""
from shared.response import ok, server_error


def lambda_handler(event, context):
    try:
        path   = event.get("path", "")
        method = event.get("httpMethod", "")

        return ok({
            "phase":    1,
            "status":   "skeleton — implement in Phase 5",
            "endpoint": f"{method} {path}",
        })
    except Exception as e:
        print(f"[leads] error: {e}")
        return server_error(str(e))
