"""
response.py
Standard HTTP response builder for all Lambda functions.
Handles Decimal serialization and CORS headers.
"""
import json
import decimal

_HEADERS = {
    "Content-Type":                 "application/json",
    "Access-Control-Allow-Origin":  "*",
    "Access-Control-Allow-Methods": "OPTIONS,GET,POST,PUT,PATCH,DELETE",
    "Access-Control-Allow-Headers": "Content-Type,X-Api-Key,Authorization",
}


class DecimalEncoder(json.JSONEncoder):
    """Convert DynamoDB Decimal to int or float for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, decimal.Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def _build(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers":    _HEADERS,
        "body":       json.dumps(body, cls=DecimalEncoder),
    }


# ── Convenience helpers ──────────────────────────────────────────

def ok(body: dict) -> dict:
    """200 OK"""
    return _build(200, body)

def created(body: dict) -> dict:
    """201 Created"""
    return _build(201, body)

def bad_request(message: str) -> dict:
    """400 Bad Request"""
    return _build(400, {"error": message})

def not_found(message: str = "Not found") -> dict:
    """404 Not Found"""
    return _build(404, {"error": message})

def method_not_allowed() -> dict:
    """405 Method Not Allowed"""
    return _build(405, {"error": "Method not allowed"})

def server_error(message: str = "Internal server error") -> dict:
    """500 Internal Server Error"""
    return _build(500, {"error": message})
