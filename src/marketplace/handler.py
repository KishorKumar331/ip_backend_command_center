"""
marketplace/handler.py
GET   /marketplace
GET   /marketplace/{name}
PATCH /marketplace/{name}

Phase 1: skeleton stub
Phase 7: full implementation
"""
from shared.response import ok, server_error


def lambda_handler(event, context):
    try:
        path   = event.get("path", "")
        method = event.get("httpMethod", "")

        return ok({
            "phase":    1,
            "status":   "skeleton — implement in Phase 7",
            "endpoint": f"{method} {path}",
        })
    except Exception as e:
        print(f"[marketplace] error: {e}")
        return server_error(str(e))
