"""One polite way to fetch public data: a clear user agent, a timeout and a few retries."""
import time

import requests

USER_AGENT = "bite-report (https://github.com/htwu1998/bite-report)"


class FetchError(RuntimeError):
    pass


def get_text(url: str, tries: int = 3, timeout: int = 40) -> str:
    last = ""
    for attempt in range(tries):
        if attempt:
            time.sleep(3 * attempt)
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
        except requests.RequestException as e:
            last = type(e).__name__
            continue
        if r.status_code == 200:
            return r.text
        last = f"HTTP {r.status_code}"
        if r.status_code in (400, 401, 403, 404):
            break
    raise FetchError(f"{last} from {url.split('?')[0]}")
