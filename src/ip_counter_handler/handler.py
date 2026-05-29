"""
ip_counter_handler/handler.py
EventBridge trigger — LeadCreated + LeadUpdated

Receives events fired by the main app Lead Lambda (fire-and-forget).
Updates ip_lead_counter and ip_analytics independently.

Phase 1: skeleton stub — logs event, confirms EventBridge wiring
Phase 2: full implementation
"""
import json


def lambda_handler(event, context):
    detail_type = event.get("detail-type", "unknown")
    detail      = event.get("detail", {})

    print(f"[IPCounterHandler] received: {detail_type}")
    print(f"[IPCounterHandler] detail:   {json.dumps(detail)}")

    # Phase 2 will implement:
    # if detail_type == "LeadCreated":  handle_lead_created(detail)
    # if detail_type == "LeadUpdated":  handle_lead_updated(detail)

    return {"statusCode": 200, "phase": 1, "status": "skeleton — implement in Phase 2"}
