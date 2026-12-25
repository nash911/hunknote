"""Fetch the page title shown in link previews."""

import re

import requests


def fetch_title(url):
    response = requests.get(url, timeout=5)
    match = re.search(r"<title>(.*?)</title>", response.text)
    return match.group(1) if match else url
