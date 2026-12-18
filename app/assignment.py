"""Client for the assignment service."""

import httpx


def get_variant(client: httpx.Client, experiment: str, visitor_id: str) -> str | None:
    """Return the visitor's variant, or None if the service gives no answer.

    None means: any status but 200, a timeout or a connection error.
    """
    try:
        response = client.get(
            "/assign",
            params={"experiment": experiment, "visitor_id": visitor_id},
            timeout=0.5,
        )
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    return response.json()["variant"]
