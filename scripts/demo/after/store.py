"""In-memory link storage."""


class Store:
    def __init__(self):
        self._links = {}

    def save(self, slug, link):
        self._links[slug] = link

    def get(self, slug):
        return self._links.get(slug)

    def delete(self, slug):
        self._links.pop(slug, None)
