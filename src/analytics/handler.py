"""
analytics/handler.py
GET /analytics/expiry-watch
GET /analytics/dead-accounts
GET /analytics/conversion
GET /analytics/destinations
GET /analytics/upcoming-travel
GET /analytics/pipeline-value

Phase 1: skeleton stub
Phase 6: full implementation
"""
from shared.response import ok, server_error


def lambda_handler(event, context):
    try:
        path   = event.get("path", "")
        method = event.get("httpMethod", "")

        return ok({
            "phase":    1,
            "status":   "skeleton — implement in Phase 6",
            "endpoint": f"{method} {path}",
        })
    except Exception as e:
        print(f"[analytics] error: {e}")
        return server_error(str(e))
