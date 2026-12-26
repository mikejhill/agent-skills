import time


def fetch(get, url, attempts=4):
    for attempt in range(attempts):
        response = get(url)
        if response.status != 429:
            return response
        time.sleep(2 ** attempt)
    return response
