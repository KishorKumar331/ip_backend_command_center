"""
patch_builder.py
Converts a flat {field: value} updates dict into a safe DynamoDB UpdateExpression.

Supports dot-notation for nested attributes:
    "settings.plan" → SET #settings.#plan = :v0

Blocks immutable fields (PK, SK, audit timestamps).
Limits to MAX_UPDATES fields per request.
"""
from decimal import Decimal

# Fields that can never be updated through this SAM
IMMUTABLE_FIELDS = frozenset({
    # Keys
    "company", "sk", "Email", "name",
    # Lead identifiers
    "LeadId", "TripId",
    # Audit timestamps
    "CreatedAt", "createdate", "createddate",
})

MAX_UPDATES = 20


def build_update_expression(updates: dict) -> dict:
    """
    Build UpdateExpression components from an updates dict.

    Args:
        updates: {"fullname": "John", "settings.plan": "enterprise"}

    Returns:
        {
            "UpdateExpression":          "SET #f0 = :v0, #f1_0.#f1_1 = :v1",
            "ExpressionAttributeNames":  {"#f0": "fullname", "#f1_0": "settings", "#f1_1": "plan"},
            "ExpressionAttributeValues": {":v0": "John", ":v1": "enterprise"},
        }

    Raises:
        ValueError: if immutable fields are included or too many fields
    """
    if not updates:
        raise ValueError("updates dict cannot be empty")

    # Block immutable fields (check top-level key before any dot)
    blocked = [k for k in updates if k.split(".")[0] in IMMUTABLE_FIELDS]
    if blocked:
        raise ValueError(f"Cannot update immutable fields: {blocked}")

    if len(updates) > MAX_UPDATES:
        raise ValueError(f"Too many fields ({len(updates)}). Max allowed: {MAX_UPDATES}")

    set_parts = []
    names     = {}
    values    = {}

    for i, (field, value) in enumerate(updates.items()):
        val_key = f":v{i}"

        if "." in field:
            # Nested path: "settings.plan" → "#f0_0.#f0_1"
            parts             = field.split(".")
            name_placeholders = []
            for j, part in enumerate(parts):
                name_key         = f"#f{i}_{j}"
                names[name_key]  = part
                name_placeholders.append(name_key)
            path = ".".join(name_placeholders)
        else:
            name_key        = f"#f{i}"
            names[name_key] = field
            path            = name_key

        set_parts.append(f"{path} = {val_key}")
        values[val_key] = _to_dynamo_type(value)

    return {
        "UpdateExpression":          "SET " + ", ".join(set_parts),
        "ExpressionAttributeNames":  names,
        "ExpressionAttributeValues": values,
    }


def _to_dynamo_type(value):
    """Convert Python native types to DynamoDB-safe types."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(str(value))
    return value
