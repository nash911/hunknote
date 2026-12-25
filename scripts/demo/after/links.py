"""Create and resolve short links."""

import secrets
import time

from store import Store

store = Store()


def make_slug(length=6):
    return secrets.token_urlsafe(length)[:length]


def is_valid_slug(slug):
    # Generated slugs can contain "-" and "_"
    return slug.replace("-", "").replace("_", "").isalnum()


def normalize_url(url):
    """Add a scheme if the user left it out."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    return url


def create_link(url, slug=None, expires_in=None):
    slug = slug or make_slug()
    if not is_valid_slug(slug):
        raise ValueError(f"Invalid slug: {slug}")
    expires_at = time.time() + expires_in if expires_in else None
    store.save(slug, {"url": normalize_url(url), "expires_at": expires_at})
    return slug


def resolve(slug):
    link = store.get(slug)
    if link is None:
        return None
    if link["expires_at"] and link["expires_at"] < time.time():
        store.delete(slug)
        return None
    return link["url"]
