"""
entities/handler.py
/companies   GET, GET {company}, PATCH {company}
/users       GET, GET {email},   PATCH {email}
/cognito     GET /cognito/users

Phase 1: skeleton stub
Phase 4: full implementation
"""
from shared.response import ok, method_not_allowed, server_error


def lambda_handler(event, context):
    try:
        path   = event.get("path", "")
        method = event.get("httpMethod", "")

        return ok({
            "phase":    1,
            "status":   "skeleton — implement in Phase 4",
            "endpoint": f"{method} {path}",
        })
    except Exception as e:
        print(f"[entities] error: {e}")
        return server_error(str(e))
