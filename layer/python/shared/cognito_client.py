"""
cognito_client.py
Lazy-initialized Cognito IDP client.
Two operations: count (DescribeUserPool) and list (ListUsers paginated).
"""
import os
import boto3

_client = None

def _get_client():
    global _client
    if _client is None:
        _client = boto3.client(
            "cognito-idp",
            region_name=os.environ.get("AWS_REGION", "ap-south-1")
        )
    return _client

def _pool_id():
    return os.environ["COGNITO_USER_POOL_ID"]


def get_user_count() -> int:
    """
    Returns estimated total user count via DescribeUserPool.
    One API call. No pagination. Used by dashboard.
    """
    response = _get_client().describe_user_pool(UserPoolId=_pool_id())
    return response["UserPool"].get("EstimatedNumberOfUsers", 0)


def list_users(status_filter: str = None, limit: int = 60) -> list:
    """
    List Cognito users with optional status filter. Auto-paginates.

    Args:
        status_filter: "CONFIRMED" | "UNCONFIRMED" | "FORCE_CHANGE_PASSWORD"
        limit:         max users to return (Cognito page max is 60)

    Returns:
        list of Cognito user dicts
    """
    kwargs = {
        "UserPoolId": _pool_id(),
        "Limit":      min(limit, 60),
    }
    if status_filter:
        kwargs["Filter"] = f'cognito:user_status = "{status_filter}"'

    users    = []
    response = _get_client().list_users(**kwargs)
    users.extend(response.get("Users", []))

    while "PaginationToken" in response and len(users) < limit:
        response = _get_client().list_users(
            **kwargs,
            PaginationToken=response["PaginationToken"]
        )
        users.extend(response.get("Users", []))

    return users[:limit]
