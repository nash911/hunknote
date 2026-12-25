"""Create and resolve short links."""

import secrets

from store import Store

store = Store()


def make_slug(length=6):
    return secrets.token_urlsafe(length)[:length]


def is_valid_slug(slug):
    return slug.isalnum()


def normalize_url(url):
    """Add a scheme if the user left it out."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    return url


def create_link(url, slug=None):
    slug = slug or make_slug()
    if not is_valid_slug(slug):
        raise ValueError(f"Invalid slug: {slug}")
    store.save(slug, {"url": normalize_url(url)})
    return slug


def resolve(slug):
    link = store.get(slug)
    if link is None:
        return None
    return link["url"]
