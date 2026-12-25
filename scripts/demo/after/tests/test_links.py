from links import create_link, resolve


def test_create_and_resolve():
    slug = create_link("https://example.com")
    assert resolve(slug) == "https://example.com"


def test_slug_with_dash_is_valid():
    assert create_link("https://example.com", slug="my-link") == "my-link"
