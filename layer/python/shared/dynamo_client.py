"""
dynamo_client.py
Lazy-initialized DynamoDB resource + table handles.
All helpers enforce the zero-scan rule — only Query and GetItem allowed.
"""
import os
import boto3
from boto3.dynamodb.conditions import Key

# ── Lazy resource ────────────────────────────────────────────────
_resource = None

def _get_resource():
    global _resource
    if _resource is None:
        _resource = boto3.resource(
            "dynamodb",
            region_name=os.environ.get("AWS_REGION", "ap-south-1")
        )
    return _resource


# ── Table handles ────────────────────────────────────────────────
def leads_table():            return _get_resource().Table(os.environ["LEADS_TABLE"])
def company_table():          return _get_resource().Table(os.environ["COMPANY_TABLE"])
def appusers_table():         return _get_resource().Table(os.environ["APPUSERS_TABLE"])
def pdf_design_table():       return _get_resource().Table(os.environ["PDF_DESIGN_TABLE"])
def ip_lead_counter_table():  return _get_resource().Table(os.environ["IP_LEAD_COUNTER_TABLE"])
def ip_analytics_table():     return _get_resource().Table(os.environ["IP_ANALYTICS_TABLE"])


# ── Query helper (auto-paginates) ────────────────────────────────
def query(table, index_name=None, **kwargs):
    """
    Execute a DynamoDB Query with automatic pagination.

    Args:
        table:       boto3 Table resource
        index_name:  GSI name (optional — omit for main table query)
        **kwargs:    all standard DynamoDB query params
                     (KeyConditionExpression, FilterExpression, Select, Limit, etc.)

    Returns:
        - list of items          if Select != COUNT
        - int (total count)      if Select == COUNT
    """
    if index_name:
        kwargs["IndexName"] = index_name

    response = table.query(**kwargs)

    # COUNT mode — just return the number
    if kwargs.get("Select") == "COUNT":
        count = response.get("Count", 0)
        while "LastEvaluatedKey" in response:
            response = table.query(
                **kwargs,
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )
            count += response.get("Count", 0)
        return count

    # ITEMS mode — collect all pages
    items = list(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = table.query(
            **kwargs,
            ExclusiveStartKey=response["LastEvaluatedKey"]
        )
        items.extend(response.get("Items", []))

    return items


# ── GetItem helper ───────────────────────────────────────────────
def get_item(table, key: dict):
    """
    Single item lookup by full key.

    Args:
        table: boto3 Table resource
        key:   dict with PK (and SK if applicable)

    Returns:
        item dict or None
    """
    response = table.get_item(Key=key)
    return response.get("Item")


# ── UpdateItem helper ────────────────────────────────────────────
def update_item(table, key: dict, update_expression: str,
                expression_names: dict, expression_values: dict,
                condition_expression=None):
    """
    Update a single item. Wraps table.update_item with standard args.

    Returns:
        The updated item's Attributes (if ReturnValues=ALL_NEW used by caller)
    """
    kwargs = {
        "Key":                       key,
        "UpdateExpression":          update_expression,
        "ExpressionAttributeNames":  expression_names,
        "ExpressionAttributeValues": expression_values,
        "ReturnValues":              "ALL_NEW",
    }
    if condition_expression:
        kwargs["ConditionExpression"] = condition_expression

    response = table.update_item(**kwargs)
    return response.get("Attributes", {})


# ── Atomic counter increment ─────────────────────────────────────
def atomic_add(table, key: dict, field_increments: dict):
    """
    Atomically ADD numeric values to fields (safe for concurrent writes).

    Args:
        table:            boto3 Table resource
        key:              {"entity": "WH", "date": "2026-05-29"}
        field_increments: {"lead_count": 1, "budget_total": 150000, "pax_total": 2}

    Used by IPCounterHandlerFn to update ip_lead_counter.
    """
    from decimal import Decimal

    if not field_increments:
        return

    set_parts = []
    names = {}
    values = {}

    for i, (field, amount) in enumerate(field_increments.items()):
        name_key  = f"#f{i}"
        value_key = f":v{i}"
        names[name_key]  = field
        values[value_key] = Decimal(str(amount))
        set_parts.append(f"{name_key} {value_key}")

    expression = "ADD " + ", ".join(set_parts)

    table.update_item(
        Key=key,
        UpdateExpression=expression,
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )
