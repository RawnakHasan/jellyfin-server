import asyncio
from collections.abc import Mapping
from typing import Any

import httpx

from app.providers.errors import ProviderError


async def request_json(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    attempts: int = 3,
) -> Any:
    for attempt in range(attempts):
        try:
            response = await client.request(method, url, params=params, headers=headers)
        except httpx.HTTPError as exc:
            if attempt == attempts - 1:
                raise ProviderError(str(exc)) from exc
            await asyncio.sleep(0.1 * (2**attempt))
            continue
        if response.status_code in {429, 500, 502, 503, 504}:
            if attempt == attempts - 1:
                raise ProviderError(f"Upstream returned {response.status_code}")
            retry_after = response.headers.get("Retry-After")
            delay = float(retry_after) if retry_after else 0.1 * (2**attempt)
            await asyncio.sleep(delay)
            continue
        if response.status_code >= 400:
            raise ProviderError(f"Upstream returned {response.status_code}")
        if response.status_code == 204:
            return {}
        return response.json()
    raise ProviderError("Provider request failed")
