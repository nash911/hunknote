"""Fetch the page title shown in link previews."""

import re

import httpx


def fetch_title(url):
    response = httpx.get(url, timeout=5, follow_redirects=True)
    match = re.search(r"<title>(.*?)</title>", response.text)
    return match.group(1) if match else url
