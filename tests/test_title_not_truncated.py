"""Tests that adding a prefix never cuts the commit title."""

import pytest

from hunknote.styles import (
    ExtendedCommitJSON,
    StyleConfig,
    StyleProfile,
    render_commit_message_styled,
)

TITLE = "Update LiteLLM provider for Gemini models and parameter dropping"


@pytest.mark.parametrize("scope", ["llm", "packages/authentication-service"])
@pytest.mark.parametrize("profile,placement,expected", [
    (StyleProfile.CONVENTIONAL, "prefix", "fix({scope}): {title}"),
    (StyleProfile.BLUEPRINT, "prefix", "fix({scope}): {title}"),
    (StyleProfile.KERNEL, "prefix", "{scope}: {title}"),
    (StyleProfile.TICKET, "prefix", "PROJ-123 ({scope}) {title}"),
    (StyleProfile.TICKET, "suffix", "{title} (PROJ-123)"),
])
def test_full_title_is_kept(profile, placement, expected, scope):
    data = ExtendedCommitJSON(
        type="fix", scope=scope, ticket="PROJ-123", title=TITLE, subject=TITLE,
        body_bullets=["Change"],
    )
    config = StyleConfig(profile=profile, ticket_placement=placement)
    header = render_commit_message_styled(data, config).splitlines()[0]
    assert header == expected.format(scope=scope, title=TITLE)
