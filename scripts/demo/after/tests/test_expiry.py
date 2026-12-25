from links import create_link, resolve


def test_expired_link_is_gone():
    slug = create_link("https://example.com", expires_in=-1)
    assert resolve(slug) is None
