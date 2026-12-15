"""The single place that talks to the network."""
from __future__ import annotations

from . import config


class FetchError(RuntimeError):
    """A page could not be downloaded, or came back as something other than the data we expected."""


def get_text(url: str, timeout: float = config.HTTP_TIMEOUT_SECONDS) -> str:
    """GET a page and return its text, raising FetchError on network errors and non-200 responses."""
    from curl_cffi import requests  # Imported lazily so offline work (tests, cached data) doesn't need it

    try:
        response = requests.get(url, impersonate="chrome", timeout=timeout)
    except Exception as err:  # curl_cffi raises its own exception hierarchy
        raise FetchError(f"Could not reach {url}: {err}") from err
    if response.status_code != 200:
        raise FetchError(f"{url} returned HTTP {response.status_code}")
    return response.text
