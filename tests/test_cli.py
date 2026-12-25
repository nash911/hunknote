"""Tests for hunknote.cli module."""

import json
from unittest.mock import MagicMock

import pytest
import typer
from typer.testing import CliRunner

from hunknote.cli import app


runner = CliRunner()


class TestIgnoreListCommand:
    """Tests for hunknote ignore list command."""

    def test_lists_patterns(self, mocker, temp_dir):
        """Test listing ignore patterns."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch(
            "hunknote.cli.ignore.get_ignore_patterns",
            return_value=["poetry.lock", "*.log", "build/*"]
        )

        result = runner.invoke(app, ["ignore", "list"])

        assert result.exit_code == 0
        assert "poetry.lock" in result.output
        assert "*.log" in result.output
        assert "build/*" in result.output
        assert "3 pattern" in result.output

    def test_shows_empty_message(self, mocker, temp_dir):
        """Test message when no patterns configured."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.ignore.get_ignore_patterns", return_value=[])

        result = runner.invoke(app, ["ignore", "list"])

        assert result.exit_code == 0
        assert "no patterns" in result.output.lower()

    def test_handles_git_error(self, mocker):
        """Test handling of git error."""
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.ignore.get_repo_root", side_effect=GitError("not a repo"))

        result = runner.invoke(app, ["ignore", "list"])

        assert result.exit_code == 1
        assert "error" in result.output.lower()


class TestIgnoreAddCommand:
    """Tests for hunknote ignore add command."""

    def test_adds_pattern(self, mocker, temp_dir):
        """Test adding a pattern."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.ignore.get_ignore_patterns", return_value=[])
        mock_add = mocker.patch("hunknote.cli.ignore.add_ignore_pattern")

        result = runner.invoke(app, ["ignore", "add", "*.log"])

        assert result.exit_code == 0
        assert "Added" in result.output
        assert "*.log" in result.output
        mock_add.assert_called_once_with(temp_dir, "*.log")

    def test_existing_pattern_message(self, mocker, temp_dir):
        """Test message when pattern already exists."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.ignore.get_ignore_patterns", return_value=["*.log"])

        result = runner.invoke(app, ["ignore", "add", "*.log"])

        assert result.exit_code == 0
        assert "already exists" in result.output.lower()

    def test_handles_git_error(self, mocker):
        """Test handling of git error."""
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.ignore.get_repo_root", side_effect=GitError("not a repo"))

        result = runner.invoke(app, ["ignore", "add", "*.log"])

        assert result.exit_code == 1


class TestIgnoreRemoveCommand:
    """Tests for hunknote ignore remove command."""

    def test_removes_pattern(self, mocker, temp_dir):
        """Test removing a pattern."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.ignore.remove_ignore_pattern", return_value=True)

        result = runner.invoke(app, ["ignore", "remove", "*.log"])

        assert result.exit_code == 0
        assert "Removed" in result.output
        assert "*.log" in result.output

    def test_pattern_not_found(self, mocker, temp_dir):
        """Test message when pattern not found."""
        mocker.patch("hunknote.cli.ignore.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.ignore.remove_ignore_pattern", return_value=False)

        result = runner.invoke(app, ["ignore", "remove", "nonexistent"])

        assert result.exit_code == 1
        assert "not found" in result.output.lower()

    def test_handles_git_error(self, mocker):
        """Test handling of git error."""
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.ignore.get_repo_root", side_effect=GitError("not a repo"))

        result = runner.invoke(app, ["ignore", "remove", "*.log"])

        assert result.exit_code == 1


class TestMainCommand:
    """Tests for main hunknote command."""

    def test_shows_help(self):
        """Test that help is displayed."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "AI-powered" in result.output
        assert "--edit" in result.output
        assert "commit" in result.output  # commit is now a subcommand

    def test_no_staged_changes_error(self, mocker, temp_dir):
        """Test error when no staged changes."""
        from hunknote.git_ctx import NoStagedChangesError

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch(
            "hunknote.cli.main.build_context_bundle",
            side_effect=NoStagedChangesError("No staged changes")
        )

        result = runner.invoke(app, [])

        assert result.exit_code == 1
        # Check for informative message
        assert "stage" in result.output.lower() or "nothing" in result.output.lower()

    def test_missing_api_key_error(self, mocker, temp_dir):
        """Test error when API key is missing."""
        from hunknote.llm.base import MissingAPIKeyError

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=False)
        mocker.patch(
            "hunknote.cli.main.generate_commit_json",
            side_effect=MissingAPIKeyError("ANTHROPIC_API_KEY not set")
        )

        result = runner.invoke(app, [])

        assert result.exit_code == 1
        assert "API" in result.output or "key" in result.output.lower()

    def test_uses_cached_message(self, mocker, temp_dir):
        """Test that cached message is used when valid."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=True)
        mocker.patch("hunknote.cli.main.load_cached_message", return_value="Cached message\n\n- Bullet")
        mocker.patch("hunknote.cli.main.load_cache_metadata", return_value=MagicMock())
        mocker.patch("hunknote.cli.main.get_message_file", return_value=temp_dir / "msg.txt")

        result = runner.invoke(app, [])

        assert result.exit_code == 0
        assert "cached" in result.output.lower() or "Cached message" in result.output

    def test_regenerate_flag_bypasses_cache(self, mocker, temp_dir):
        """Test that --regenerate flag bypasses cache."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=True)

        from hunknote.styles import ExtendedCommitJSON
        from hunknote.llm.base import LLMResult

        mock_result = LLMResult(
            commit_json=ExtendedCommitJSON(title="New message", body_bullets=["Change"]),
            model="test",
            input_tokens=100,
            output_tokens=50,
        )
        mocker.patch("hunknote.cli.main.generate_commit_json", return_value=mock_result)
        mocker.patch("hunknote.cli.main.save_cache")
        mocker.patch("hunknote.cli.main.load_cache_metadata", return_value=MagicMock())
        mocker.patch("hunknote.cli.main.get_message_file", return_value=temp_dir / "msg.txt")

        result = runner.invoke(app, ["--regenerate"])

        # With --regenerate, is_cache_valid should not determine behavior
        # (the cache_valid should be False due to regenerate flag)
        assert "Generating" in result.output or "New message" in result.output


class TestHelperFunctions:
    """Tests for CLI helper functions."""

    def test_generate_message_diff_same(self):
        """Test diff of identical messages."""
        from hunknote.cli.utils import generate_message_diff

        original = "Same message"
        current = "Same message"

        diff = generate_message_diff(original, current)

        # Should have no diff lines (or empty)
        assert "+" not in diff or "-" not in diff

    def test_generate_message_diff_different(self):
        """Test diff of different messages."""
        from hunknote.cli.utils import generate_message_diff

        original = "Original message"
        current = "Modified message"

        diff = generate_message_diff(original, current)

        assert len(diff) > 0
        # Should show changes
        assert "-" in diff or "+" in diff

    def test_find_editor_returns_list(self, mocker):
        """Test that _find_editor returns a list."""
        from hunknote.cli.utils import find_editor

        mocker.patch("shutil.which", return_value="/usr/bin/nano")

        editor = find_editor()

        assert isinstance(editor, list)
        assert len(editor) > 0


class TestConfigShowCommand:
    """Tests for hunknote config show command."""

    def test_shows_configuration(self, mocker):
        """Test showing current configuration."""
        mocker.patch("hunknote.cli.config.global_config.is_configured", return_value=True)
        mocker.patch(
            "hunknote.cli.config.global_config.load_global_config",
            return_value={
                "provider": "google",
                "model": "gemini-2.0-flash",
                "max_tokens": 1500,
                "temperature": 0.3,
            }
        )
        mocker.patch("hunknote.cli.config.global_config.get_credential", return_value="test-api-key-12345")

        result = runner.invoke(app, ["config", "show"])

        assert result.exit_code == 0
        assert "google" in result.output
        assert "gemini-2.0-flash" in result.output

    def test_shows_not_configured_message(self, mocker):
        """Test message when not configured."""
        mocker.patch("hunknote.cli.config.global_config.is_configured", return_value=False)

        result = runner.invoke(app, ["config", "show"])

        assert result.exit_code == 0
        assert "No configuration found" in result.output or "hunknote init" in result.output


class TestConfigListProvidersCommand:
    """Tests for hunknote config list-providers command."""

    def test_lists_all_providers(self):
        """Test listing all providers."""
        result = runner.invoke(app, ["config", "list-providers"])

        assert result.exit_code == 0
        assert "anthropic" in result.output
        assert "openai" in result.output
        assert "google" in result.output
        assert "mistral" in result.output
        assert "cohere" in result.output
        assert "groq" in result.output
        assert "openrouter" in result.output


class TestConfigListModelsCommand:
    """Tests for hunknote config list-models command."""

    def test_lists_models_for_provider(self):
        """Test listing models for a specific provider."""
        result = runner.invoke(app, ["config", "list-models", "google"])

        assert result.exit_code == 0
        assert "gemini" in result.output

    def test_lists_all_models_when_no_provider(self):
        """Test listing all models when no provider specified."""
        result = runner.invoke(app, ["config", "list-models"])

        assert result.exit_code == 0
        # Should contain models from multiple providers
        assert "claude" in result.output or "anthropic" in result.output
        assert "gemini" in result.output or "google" in result.output

    def test_invalid_provider_error(self):
        """Test error for invalid provider."""
        result = runner.invoke(app, ["config", "list-models", "invalid-provider"])

        assert result.exit_code == 1
        assert "Invalid provider" in result.output or "invalid" in result.output.lower()


class TestConfigSetKeyCommand:
    """Tests for hunknote config set-key command."""

    def test_sets_api_key(self, mocker):
        """Test setting an API key."""
        mocker.patch("hunknote.cli.config.global_config.ensure_global_config_dir")
        mock_save = mocker.patch("hunknote.cli.config.global_config.save_credential")

        result = runner.invoke(app, ["config", "set-key", "google"], input="test-api-key\n")

        assert result.exit_code == 0
        assert "saved" in result.output.lower() or "✓" in result.output
        mock_save.assert_called_once()

    def test_invalid_provider_error(self):
        """Test error for invalid provider."""
        result = runner.invoke(app, ["config", "set-key", "invalid-provider"], input="key\n")

        assert result.exit_code == 1
        assert "Invalid provider" in result.output or "invalid" in result.output.lower()


class TestConfigSetProviderCommand:
    """Tests for hunknote config set-provider command."""

    def test_sets_provider_with_model_option(self, mocker):
        """Test setting provider with model specified."""
        mock_set = mocker.patch("hunknote.cli.config.global_config.set_provider_and_model")

        result = runner.invoke(app, ["config", "set-provider", "anthropic", "--model", "claude-sonnet-5-6"])

        assert result.exit_code == 0
        assert "anthropic" in result.output.lower()
        mock_set.assert_called_once()

    def test_invalid_provider_error(self):
        """Test error for invalid provider."""
        result = runner.invoke(app, ["config", "set-provider", "invalid-provider"])

        assert result.exit_code == 1
        assert "Invalid provider" in result.output or "invalid" in result.output.lower()


class TestInitCommand:
    """Tests for hunknote init command."""

    def test_init_shows_welcome(self, mocker):
        """Test that init shows welcome message."""
        mocker.patch("hunknote.cli.init.global_config.is_configured", return_value=False)
        mocker.patch("hunknote.cli.init.global_config.set_provider_and_model")
        mocker.patch("hunknote.cli.init.global_config.save_credential")

        # Simulate user input: provider 3 (Google), model 1, API key
        result = runner.invoke(app, ["init"], input="3\n1\ntest-api-key\n")

        assert "Welcome" in result.output or "hunknote" in result.output

    def test_init_aborts_if_configured_and_user_declines(self, mocker):
        """Test init aborts when config exists and user declines overwrite."""
        mocker.patch("hunknote.cli.init.global_config.is_configured", return_value=True)

        # User says "n" to overwrite
        result = runner.invoke(app, ["init"], input="n\n")

        assert result.exit_code == 0
        assert "Keeping existing" in result.output or "existing" in result.output.lower()


class TestDebugFlag:
    """Tests for the --debug flag."""

    def test_debug_flag_shows_metadata(self, mocker, temp_dir):
        """Test that --debug flag shows cache metadata."""
        from hunknote.cache import CacheMetadata

        mock_metadata = CacheMetadata(
            context_hash="abc123",
            generated_at="2026-02-14T12:00:00Z",
            model="gemini-2.0-flash",
            input_tokens=500,
            output_tokens=100,
            staged_files=["file1.py", "file2.py"],
            original_message="Test message",
            diff_preview="diff preview here",
        )

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=True)
        mocker.patch("hunknote.cli.main.load_cached_message", return_value="Cached message")
        mocker.patch("hunknote.cli.main.load_cache_metadata", return_value=mock_metadata)
        mocker.patch("hunknote.cli.main.get_message_file", return_value=temp_dir / "msg.txt")

        result = runner.invoke(app, ["--debug"])

        assert result.exit_code == 0
        assert "DEBUG" in result.output or "gemini" in result.output.lower()


class TestStyleListCommand:
    """Tests for hunknote style list command."""

    def test_lists_all_profiles(self, mocker):
        """Test listing all style profiles."""
        from hunknote.git_ctx import GitError
        mocker.patch("hunknote.cli.style.get_repo_root", side_effect=GitError("not a repo"))
        mocker.patch("hunknote.cli.style.global_config.get_style_config", return_value={})

        result = runner.invoke(app, ["style", "list"])

        assert result.exit_code == 0
        assert "default" in result.output
        assert "conventional" in result.output
        assert "ticket" in result.output
        assert "kernel" in result.output

    def test_shows_active_profile(self, mocker):
        """Test that active profile is marked."""
        from hunknote.git_ctx import GitError
        mocker.patch("hunknote.cli.style.get_repo_root", side_effect=GitError("not a repo"))
        mocker.patch("hunknote.cli.style.global_config.get_style_config", return_value={"profile": "conventional"})

        result = runner.invoke(app, ["style", "list"])

        assert result.exit_code == 0
        assert "conventional" in result.output
        assert "active" in result.output.lower()


class TestStyleShowCommand:
    """Tests for hunknote style show command."""

    def test_shows_profile_details(self, mocker):
        """Test showing profile details."""
        from hunknote.git_ctx import GitError
        mocker.patch("hunknote.cli.style.get_repo_root", side_effect=GitError("not a repo"))
        mocker.patch("hunknote.cli.style.global_config.get_style_profile", return_value="default")

        result = runner.invoke(app, ["style", "show", "conventional"])

        assert result.exit_code == 0
        assert "conventional" in result.output.lower()
        assert "Format" in result.output
        assert "Example" in result.output

    def test_invalid_profile_error(self):
        """Test error for invalid profile."""
        result = runner.invoke(app, ["style", "show", "invalid-profile"])

        assert result.exit_code == 1
        assert "Invalid profile" in result.output or "invalid" in result.output.lower()


class TestStyleSetCommand:
    """Tests for hunknote style set command."""

    def test_sets_global_profile(self, mocker):
        """Test setting global style profile."""
        mock_set = mocker.patch("hunknote.cli.style.global_config.set_style_profile")

        result = runner.invoke(app, ["style", "set", "conventional"])

        assert result.exit_code == 0
        assert "conventional" in result.output
        mock_set.assert_called_once_with("conventional")

    def test_sets_repo_profile(self, mocker, temp_dir):
        """Test setting repo style profile."""
        mocker.patch("hunknote.cli.style.get_repo_root", return_value=temp_dir)
        mock_set = mocker.patch("hunknote.cli.style.set_repo_style_profile")

        result = runner.invoke(app, ["style", "set", "ticket", "--repo"])

        assert result.exit_code == 0
        assert "ticket" in result.output
        mock_set.assert_called_once_with(temp_dir, "ticket")

    def test_invalid_profile_error(self):
        """Test error for invalid profile."""
        result = runner.invoke(app, ["style", "set", "invalid-profile"])

        assert result.exit_code == 1
        assert "Invalid profile" in result.output or "invalid" in result.output.lower()


class TestStyleFlags:
    """Tests for style-related CLI flags."""

    def test_style_flag_in_help(self):
        """Test that --style flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--style" in result.output

    def test_scope_flag_in_help(self):
        """Test that --scope flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--scope" in result.output

    def test_ticket_flag_in_help(self):
        """Test that --ticket flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--ticket" in result.output

    def test_no_scope_flag_in_help(self):
        """Test that --no-scope flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--no-scope" in result.output

    def test_invalid_style_flag_error(self, mocker, temp_dir):
        """Test error for invalid --style flag value."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)

        result = runner.invoke(app, ["--style", "invalid-style"])

        assert result.exit_code == 1
        assert "Invalid style" in result.output or "invalid" in result.output.lower()


class TestCommitSubcommand:
    """Tests for commit subcommand."""

    def test_commit_in_main_help(self):
        """Test that commit subcommand appears in main help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "commit" in result.output

    def test_commit_help(self):
        """Test that commit subcommand has help."""
        result = runner.invoke(app, ["commit", "--help"])

        assert result.exit_code == 0
        assert "Commit staged changes" in result.output

    def test_yes_flag_in_commit_help(self):
        """Test that --yes flag appears in commit help."""
        result = runner.invoke(app, ["commit", "--help"])

        assert result.exit_code == 0
        assert "--yes" in result.output
        assert "-y" in result.output

    def test_commit_requires_cached_message(self, mocker, temp_dir):
        """Test that commit requires a cached message."""
        mocker.patch("hunknote.cli.commit.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.commit.load_cache_metadata", return_value=None)
        mocker.patch("hunknote.cli.commit.load_cached_message", return_value=None)

        result = runner.invoke(app, ["commit"])

        assert result.exit_code == 1
        assert "No cached commit message" in result.output


class TestIntentOptions:
    """Tests for --intent and --intent-file CLI options."""

    def test_intent_flag_in_help(self):
        """Test that --intent flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--intent" in result.output

    def test_intent_file_flag_in_help(self):
        """Test that --intent-file flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--intent-file" in result.output

    def test_intent_file_not_found_error(self, mocker, temp_dir):
        """Test error when intent file does not exist."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)

        result = runner.invoke(app, ["--intent-file", "/nonexistent/file.txt"])

        assert result.exit_code == 1
        assert "not found" in result.output.lower() or "error" in result.output.lower()


class TestIntentProcessing:
    """Tests for intent processing helper functions."""

    def test_process_intent_options_with_intent_only(self):
        """Test processing --intent option only."""
        from hunknote.cli.utils import process_intent_options

        result = process_intent_options("Fix the bug in login", None)
        assert result == "Fix the bug in login"

    def test_process_intent_options_with_intent_file_only(self, temp_dir):
        """Test processing --intent-file option only."""
        from hunknote.cli.utils import process_intent_options

        intent_file = temp_dir / "intent.txt"
        intent_file.write_text("This change improves performance")

        result = process_intent_options(None, intent_file)
        assert result == "This change improves performance"

    def test_process_intent_options_both_combined(self, temp_dir):
        """Test combining --intent and --intent-file with blank line."""
        from hunknote.cli.utils import process_intent_options

        intent_file = temp_dir / "intent.txt"
        intent_file.write_text("Additional context from file")

        result = process_intent_options("Primary intent", intent_file)
        assert result == "Primary intent\n\nAdditional context from file"

    def test_process_intent_options_empty_intent_ignored(self):
        """Test that whitespace-only intent is treated as not provided."""
        from hunknote.cli.utils import process_intent_options

        result = process_intent_options("   ", None)
        assert result is None

    def test_process_intent_options_none_when_nothing_provided(self):
        """Test that None is returned when no intent is provided."""
        from hunknote.cli.utils import process_intent_options

        result = process_intent_options(None, None)
        assert result is None

    def test_compute_intent_fingerprint_returns_12_chars(self):
        """Test that fingerprint is 12 characters."""
        from hunknote.cli.utils import compute_intent_fingerprint

        fingerprint = compute_intent_fingerprint("Some intent text")
        assert fingerprint is not None
        assert len(fingerprint) == 12

    def test_compute_intent_fingerprint_none_for_no_content(self):
        """Test that fingerprint is None when no content."""
        from hunknote.cli.utils import compute_intent_fingerprint

        assert compute_intent_fingerprint(None) is None
        assert compute_intent_fingerprint("") is None

    def test_compute_intent_fingerprint_different_for_different_content(self):
        """Test that different intents produce different fingerprints."""
        from hunknote.cli.utils import compute_intent_fingerprint

        fp1 = compute_intent_fingerprint("Intent A")
        fp2 = compute_intent_fingerprint("Intent B")
        assert fp1 != fp2

    def test_inject_intent_into_context(self):
        """Test that intent is injected into context bundle."""
        from hunknote.cli.utils import inject_intent_into_context

        context = """[BRANCH]
main

[FILE_CHANGES]
Modified files:
  ~ file.py

[LAST_5_COMMITS]
- Previous commit

[STAGED_DIFF]
diff content"""

        result = inject_intent_into_context(context, "This is the intent")

        assert "[INTENT]" in result
        assert "This is the intent" in result
        # Intent should be before LAST_5_COMMITS
        intent_pos = result.find("[INTENT]")
        commits_pos = result.find("[LAST_5_COMMITS]")
        assert intent_pos < commits_pos

    def test_inject_intent_preserves_original_sections(self):
        """Test that all original sections are preserved."""
        from hunknote.cli.utils import inject_intent_into_context

        context = """[BRANCH]
main

[FILE_CHANGES]
Modified files

[LAST_5_COMMITS]
- Commit

[STAGED_DIFF]
diff"""

        result = inject_intent_into_context(context, "Intent text")

        assert "[BRANCH]" in result
        assert "[FILE_CHANGES]" in result
        assert "[LAST_5_COMMITS]" in result
        assert "[STAGED_DIFF]" in result
        assert "[INTENT]" in result


class TestComposeCommand:
    """Tests for hunknote compose command."""

    def test_compose_in_main_help(self):
        """Test that compose subcommand appears in main help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "compose" in result.output

    def test_compose_help(self):
        """Test that compose subcommand has help."""
        result = runner.invoke(app, ["compose", "--help"])

        assert result.exit_code == 0
        assert "Split staged changes" in result.output or "commit stack" in result.output

    def test_compose_flags_in_help(self):
        """Test that compose flags appear in help."""
        result = runner.invoke(app, ["compose", "--help"])

        assert result.exit_code == 0
        assert "--max-commits" in result.output
        assert "--style" in result.output
        assert "--commit" in result.output
        assert "--dry-run" in result.output
        assert "--regenerate" in result.output
        assert "--json" in result.output
        assert "--from-plan" in result.output
        assert "--debug" in result.output
        assert "--show" in result.output

    def test_compose_no_staged_changes(self, mocker, temp_dir):
        """Test compose error when no staged changes."""
        mocker.patch("hunknote.cli.compose.get_repo_root", return_value=temp_dir)
        mocker.patch(
            "subprocess.run",
            return_value=MagicMock(returncode=0, stdout="", stderr="")
        )

        result = runner.invoke(app, ["compose"])

        assert result.exit_code == 0
        assert "No staged changes" in result.output or "no staged" in result.output.lower()

    def test_compose_json_no_cache(self, mocker, temp_dir):
        """Test compose --json when no cache exists."""
        mocker.patch("hunknote.cli.compose.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cache.load_compose_plan", return_value=None)

        result = runner.invoke(app, ["compose", "--json"])

        assert result.exit_code == 1
        assert "No cached compose plan" in result.output

    def test_compose_show_no_cache(self, mocker, temp_dir):
        """Test compose --show when no cache exists."""
        mocker.patch("hunknote.cli.compose.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cache.load_compose_plan", return_value=None)

        result = runner.invoke(app, ["compose", "--show", "C1"])

        assert result.exit_code == 1
        assert "No cached compose plan" in result.output

    def test_compose_invalid_style(self, mocker, temp_dir):
        """Test compose error for invalid style."""
        mocker.patch("hunknote.cli.compose.get_repo_root", return_value=temp_dir)

        result = runner.invoke(app, ["compose", "--style", "invalid-style"])

        assert result.exit_code == 1
        assert "Invalid style" in result.output or "invalid" in result.output.lower()


class TestComposeShowDiff:
    """Tests for _compose_show_diff helper function."""

    def test_compose_show_diff_invalid_id(self, mocker, temp_dir):
        """Test showing diff for non-existent compose ID."""
        mocker.patch("hunknote.cli.compose.get_repo_root", return_value=temp_dir)

        cached_plan = json.dumps({
            "version": "1",
            "warnings": [],
            "commits": [
                {"id": "C1", "title": "Test commit", "hunks": ["H1"]}
            ]
        })
        mocker.patch("hunknote.cache.load_compose_plan", return_value=cached_plan)

        result = runner.invoke(app, ["compose", "--show", "C99"])

        assert result.exit_code == 1
        assert "not found" in result.output.lower()


class TestColorizeDiff:
    """Tests for _colorize_diff helper function."""

    def test_colorize_diff_added_lines(self):
        """Test that added lines get green color."""
        from hunknote.cli.utils import colorize_diff

        diff_text = "+added line"
        colorized = colorize_diff(diff_text)

        # Check for green ANSI code
        assert "\033[32m" in colorized

    def test_colorize_diff_removed_lines(self):
        """Test that removed lines get red color."""
        from hunknote.cli.utils import colorize_diff

        diff_text = "-removed line"
        colorized = colorize_diff(diff_text)

        # Check for red ANSI code
        assert "\033[31m" in colorized

    def test_colorize_diff_hunk_header(self):
        """Test that hunk headers get cyan color."""
        from hunknote.cli.utils import colorize_diff

        diff_text = "@@ -1,3 +1,4 @@"
        colorized = colorize_diff(diff_text)

        # Check for cyan ANSI code
        assert "\033[36m" in colorized

    def test_colorize_diff_file_header(self):
        """Test that file headers get bold."""
        from hunknote.cli.utils import colorize_diff

        diff_text = "diff --git a/file.py b/file.py"
        colorized = colorize_diff(diff_text)

        # Check for bold ANSI code
        assert "\033[1m" in colorized

    def test_colorize_diff_unchanged_lines(self):
        """Test that unchanged lines have no color."""
        from hunknote.cli.utils import colorize_diff

        diff_text = " context line"
        colorized = colorize_diff(diff_text)

        # Should not have color codes (other than on colored lines)
        assert colorized == " context line"


class TestGetCurrentBranchSafe:
    """Tests for _get_current_branch_safe helper function."""

    def test_returns_branch_name(self, mocker):
        """Test that branch name is returned."""
        from hunknote.cli.utils import get_current_branch_safe

        mocker.patch(
            "subprocess.run",
            return_value=MagicMock(returncode=0, stdout="feature-branch\n")
        )

        result = get_current_branch_safe()

        assert result == "feature-branch"

    def test_returns_unknown_on_error(self, mocker):
        """Test that 'unknown' is returned on error."""
        from hunknote.cli.utils import get_current_branch_safe

        mocker.patch(
            "subprocess.run",
            return_value=MagicMock(returncode=1, stdout="")
        )

        result = get_current_branch_safe()

        assert result == "unknown"

    def test_returns_unknown_on_os_error(self, mocker):
        """Test that 'unknown' is returned on OSError."""
        from hunknote.cli.utils import get_current_branch_safe

        mocker.patch("subprocess.run", side_effect=OSError("Command not found"))

        result = get_current_branch_safe()

        assert result == "unknown"


class TestFindEditor:
    """Tests for _find_editor helper function."""

    @pytest.mark.parametrize("config, env, expected", [
        ("vim", "nano", ["vim"]),
        (None, "vim", ["vim"]),
        ("", "vim", ["vim"]),
        ("  ", "vim", ["vim"]),
        ("code --wait", None, ["code", "--wait"]),
        (None, "code --wait", ["code", "--wait"]),
        ("'/opt/my editor/run' -n", None, ["/opt/my editor/run", "-n"]),
        ("gedit", None, ["gedit", "--wait"]),
        ("gedit --wait", None, ["gedit", "--wait"]),
        (None, "/usr/bin/gedit", ["/usr/bin/gedit", "--wait"]),
        ("it's-broken", None, ["it's-broken"]),
    ])
    def test_setting_then_env_var_win_over_gedit(self, mocker, config, env, expected):
        """The editor setting comes first, then $EDITOR, even if gedit is installed."""
        from hunknote import global_config
        from hunknote.cli.utils import find_editor

        if config is not None:
            global_config.set_editor_preference(config)
        mocker.patch("shutil.which", return_value="/usr/bin/gedit")
        mocker.patch.dict("os.environ", {"EDITOR": env} if env else {}, clear=True)

        assert find_editor() == expected

    def test_missing_editor_is_reported(self, temp_dir):
        """An editor setting that is not installed gives a clear error."""
        from hunknote import global_config
        from hunknote.cli.utils import find_editor, open_editor

        global_config.set_editor_preference("no-such-editor-xyz --wait")
        assert find_editor() == ["no-such-editor-xyz", "--wait"]

        with pytest.raises(typer.Exit):
            open_editor(temp_dir / "msg.txt")

    def test_falls_back_to_gedit(self, mocker):
        """Test that gedit is used if no editor is set."""
        from hunknote.cli.utils import find_editor

        mocker.patch.dict("os.environ", {}, clear=True)
        mocker.patch("shutil.which", return_value="/usr/bin/gedit")

        editor = find_editor()

        assert editor == ["gedit", "--wait"]

    def test_uses_editor_env_var(self, mocker):
        """Test that $EDITOR is used if gedit not available."""
        from hunknote.cli.utils import find_editor

        mocker.patch("shutil.which", return_value=None)
        mocker.patch.dict("os.environ", {"EDITOR": "vim"})

        editor = find_editor()

        assert editor == ["vim"]

    def test_fallback_to_nano(self, mocker):
        """Test fallback to nano."""
        from hunknote.cli.utils import find_editor

        def which_side_effect(cmd):
            if cmd == "gedit":
                return None
            if cmd == "nano":
                return "/usr/bin/nano"
            return None

        mocker.patch("shutil.which", side_effect=which_side_effect)
        mocker.patch.dict("os.environ", {}, clear=True)

        editor = find_editor()

        assert editor == ["nano"]

    def test_final_fallback_vi(self, mocker):
        """Test final fallback to vi."""
        from hunknote.cli.utils import find_editor

        mocker.patch("shutil.which", return_value=None)
        mocker.patch.dict("os.environ", {}, clear=True)

        editor = find_editor()

        assert editor == ["vi"]


class TestGetEffectiveStyleConfig:
    """Tests for _get_effective_style_config helper function."""

    def test_returns_style_config(self, mocker):
        """Test that style config is returned."""
        from hunknote.cli.utils import get_effective_style_config
        from hunknote.styles import StyleProfile
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.utils.global_config.get_style_config", return_value={"profile": "conventional"})
        mocker.patch("hunknote.cli.utils.get_repo_root", side_effect=GitError("Not in repo"))

        config = get_effective_style_config()

        assert config.profile == StyleProfile.CONVENTIONAL

    def test_repo_overrides_global(self, mocker, temp_dir):
        """Test that repo config overrides global config."""
        from hunknote.cli.utils import get_effective_style_config
        from hunknote.styles import StyleProfile

        mocker.patch("hunknote.cli.utils.global_config.get_style_config", return_value={"profile": "conventional"})
        mocker.patch("hunknote.cli.utils.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.utils.get_repo_style_config", return_value={"profile": "ticket"})

        config = get_effective_style_config()

        assert config.profile == StyleProfile.TICKET


class TestGetEffectiveScopeConfig:
    """Tests for _get_effective_scope_config helper function."""

    def test_returns_scope_config(self, mocker):
        """Test that scope config is returned."""
        from hunknote.cli.utils import get_effective_scope_config
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.utils.global_config.get_scope_config", return_value={"enabled": True})
        mocker.patch("hunknote.cli.utils.get_repo_root", side_effect=GitError("Not in repo"))

        config = get_effective_scope_config()

        assert config.enabled is True

    def test_repo_overrides_global_scope(self, mocker, temp_dir):
        """Test that repo scope config overrides global."""
        from hunknote.cli.utils import get_effective_scope_config
        from hunknote.scope import ScopeStrategy

        mocker.patch("hunknote.cli.utils.global_config.get_scope_config", return_value={"strategy": "none"})
        mocker.patch("hunknote.cli.utils.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.user_config.get_repo_scope_config", return_value={"strategy": "monorepo"})

        config = get_effective_scope_config()

        assert config.strategy == ScopeStrategy.MONOREPO


class TestBuildHunkIdsData:
    """Tests for _build_hunk_ids_data helper function."""

    def test_builds_hunk_ids_data(self, mocker):
        """Test building hunk IDs data structure."""
        from hunknote.cli.compose import _build_hunk_ids_data
        from hunknote.compose import HunkRef, ComposePlan, PlannedCommit

        # Create mock inventory
        hunk1 = HunkRef(
            id="H1_abc",
            file_path="test.py",
            header="@@ -1,3 +1,4 @@",
            old_start=1,
            old_len=3,
            new_start=1,
            new_len=4,
            lines=["+added line"],
        )
        hunk2 = HunkRef(
            id="H2_def",
            file_path="other.py",
            header="@@ -10,5 +10,6 @@",
            old_start=10,
            old_len=5,
            new_start=10,
            new_len=6,
            lines=["-removed line"],
        )
        inventory = {"H1_abc": hunk1, "H2_def": hunk2}

        # Create mock plan
        plan = ComposePlan(
            version="1",
            warnings=[],
            commits=[
                PlannedCommit(id="C1", title="First commit", hunks=["H1_abc"]),
                PlannedCommit(id="C2", title="Second commit", hunks=["H2_def"]),
            ]
        )

        result = _build_hunk_ids_data(inventory, [], plan)

        assert len(result) == 2
        assert result[0]["hunk_id"] == "H1_abc"
        assert result[0]["commit_id"] == "C1"
        assert result[1]["hunk_id"] == "H2_def"
        assert result[1]["commit_id"] == "C2"

    def test_hunk_ids_data_sorted_by_id(self, mocker):
        """Test that hunk IDs data is sorted by hunk ID number."""
        from hunknote.cli.compose import _build_hunk_ids_data
        from hunknote.compose import HunkRef, ComposePlan, PlannedCommit

        # Create mock inventory with IDs out of order
        hunk10 = HunkRef(id="H10_abc", file_path="test.py", header="@@", old_start=1, old_len=1, new_start=1, new_len=1, lines=[])
        hunk2 = HunkRef(id="H2_def", file_path="test.py", header="@@", old_start=1, old_len=1, new_start=1, new_len=1, lines=[])
        hunk1 = HunkRef(id="H1_ghi", file_path="test.py", header="@@", old_start=1, old_len=1, new_start=1, new_len=1, lines=[])
        inventory = {"H10_abc": hunk10, "H2_def": hunk2, "H1_ghi": hunk1}

        plan = ComposePlan(
            version="1",
            warnings=[],
            commits=[PlannedCommit(id="C1", title="Commit", hunks=["H1_ghi", "H2_def", "H10_abc"])]
        )

        result = _build_hunk_ids_data(inventory, [], plan)

        # Should be sorted: H1, H2, H10
        assert result[0]["hunk_id"] == "H1_ghi"
        assert result[1]["hunk_id"] == "H2_def"
        assert result[2]["hunk_id"] == "H10_abc"


class TestCommitSubcommandExecution:
    """Tests for commit subcommand execution."""

    def test_commit_with_cached_message(self, mocker, temp_dir):
        """Test commit with cached message displays message."""
        from hunknote.cache import CacheMetadata

        mock_metadata = CacheMetadata(
            context_hash="abc123",
            generated_at="2026-02-14T12:00:00Z",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            staged_files=["file.py"],
            original_message="Test commit message",
            diff_preview="diff preview",
            staged_hash="staged123",
        )

        mocker.patch("hunknote.cli.commit.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.commit.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.commit.load_cache_metadata", return_value=mock_metadata)
        mocker.patch("hunknote.cli.commit.load_cached_message", return_value="Test commit message\n\n- Change 1")
        mocker.patch("hunknote.cli.commit.get_message_file", return_value=temp_dir / "msg.txt")

        # User cancels the commit
        result = runner.invoke(app, ["commit"], input="n\n")

        assert result.exit_code == 0
        assert "Test commit message" in result.output
        assert "Commit cancelled" in result.output

    def test_commit_with_yes_flag(self, mocker, temp_dir):
        """Test commit with --yes flag skips confirmation."""
        from hunknote.cache import CacheMetadata

        mock_metadata = CacheMetadata(
            context_hash="abc123",
            generated_at="2026-02-14T12:00:00Z",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            staged_files=["file.py"],
            original_message="Test commit message",
            diff_preview="diff preview",
            staged_hash="staged123",
        )

        msg_file = temp_dir / "msg.txt"
        msg_file.write_text("Test commit message\n\n- Change 1")

        mocker.patch("hunknote.cli.commit.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.commit.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.commit.load_cache_metadata", return_value=mock_metadata)
        mocker.patch("hunknote.cli.commit.load_cached_message", return_value="Test commit message\n\n- Change 1")
        mocker.patch("hunknote.cli.commit.get_message_file", return_value=msg_file)

        # Mock subprocess.run for git commit
        mock_run = mocker.patch(
            "subprocess.run",
            return_value=MagicMock(returncode=0, stdout="commit created", stderr="")
        )

        result = runner.invoke(app, ["commit", "--yes"])

        assert "Test commit message" in result.output
        assert "Committing" in result.output or "successful" in result.output.lower()

    def test_commit_handles_git_error(self, mocker, temp_dir):
        """Test commit handles git error."""
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.commit.get_repo_root", side_effect=GitError("not a git repo"))

        result = runner.invoke(app, ["commit"])

        assert result.exit_code == 1
        assert "error" in result.output.lower()


class TestMainCommandErrorHandling:
    """Tests for main command error handling."""

    def test_handles_llm_error(self, mocker, temp_dir):
        """Test error handling for LLM errors."""
        from hunknote.llm.base import LLMError

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=False)
        mocker.patch(
            "hunknote.cli.main.generate_commit_json",
            side_effect=LLMError("Model overloaded")
        )

        result = runner.invoke(app, [])

        assert result.exit_code == 1
        assert "LLM error" in result.output or "error" in result.output.lower()

    def test_handles_git_error_in_main(self, mocker):
        """Test error handling for git errors in main command."""
        from hunknote.git_ctx import GitError

        mocker.patch("hunknote.cli.main.get_repo_root", side_effect=GitError("fatal: not a git repository"))

        result = runner.invoke(app, [])

        assert result.exit_code == 1
        assert "Git error" in result.output or "error" in result.output.lower()

    def test_invalid_scope_strategy_error(self, mocker, temp_dir):
        """Test error for invalid scope strategy."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)

        result = runner.invoke(app, ["--scope-strategy", "invalid-strategy"])

        assert result.exit_code == 1
        assert "Invalid scope strategy" in result.output or "invalid" in result.output.lower()


class TestMainCommandScopeOverrides:
    """Tests for main command scope and ticket overrides."""

    def test_scope_override_applied(self, mocker, temp_dir):
        """Test that --scope override is applied."""
        from hunknote.llm.base import LLMResult
        from hunknote.styles import ExtendedCommitJSON

        mock_result = LLMResult(
            commit_json=ExtendedCommitJSON(
                title="Test message",
                body_bullets=["Change"],
                type="feat",
            ),
            model="test",
            input_tokens=100,
            output_tokens=50,
            raw_response='{"title": "Test message"}',
        )

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.get_staged_hash", return_value="staged123")
        mocker.patch("hunknote.cli.main.build_context_bundle", return_value="context")
        mocker.patch("hunknote.cli.main.compute_context_hash", return_value="hash")
        mocker.patch("hunknote.cli.main.get_status", return_value="## main")
        mocker.patch("hunknote.cli.main.extract_staged_files", return_value=["file.py"])
        mocker.patch("hunknote.cli.main.get_staged_diff", return_value="diff")
        mocker.patch("hunknote.cli.main.get_diff_preview", return_value="preview")
        mocker.patch("hunknote.cli.main.is_cache_valid", return_value=False)
        mocker.patch("hunknote.cli.main.generate_commit_json", return_value=mock_result)
        mocker.patch("hunknote.cli.main.save_cache")
        mocker.patch("hunknote.cli.main.get_message_file", return_value=temp_dir / "msg.txt")
        mocker.patch("hunknote.cli.main.update_metadata_overrides")

        result = runner.invoke(app, ["--scope", "api"])

        # The scope should be applied - check output contains the scope
        assert result.exit_code == 0


class TestDisplayDebugInfo:
    """Tests for _display_debug_info helper function."""

    def test_displays_basic_info(self, mocker, temp_dir, capsys):
        """Test that debug info displays basic metadata."""
        from hunknote.cli.utils import display_debug_info
        from hunknote.cache import CacheMetadata

        metadata = CacheMetadata(
            context_hash="abc123def456",
            generated_at="2026-02-14T12:00:00",
            model="gemini-2.0-flash",
            input_tokens=500,
            output_tokens=100,
            staged_files=["file1.py", "file2.py"],
            original_message="Test message",
            diff_preview="diff preview here",
        )

        # Capture output using typer.echo (goes to stdout)
        display_debug_info(temp_dir, metadata, "Test message", True, None)

        # Check that info was echoed (captured in result)
        # Note: Since we're testing the function directly, output goes to stdout

    def test_displays_intent_info(self, mocker, temp_dir):
        """Test that intent info is displayed when provided."""
        from hunknote.cli.utils import display_debug_info
        from hunknote.cache import CacheMetadata

        metadata = CacheMetadata(
            context_hash="abc123",
            generated_at="2026-02-14T12:00:00",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            staged_files=["file.py"],
            original_message="Test message",
            diff_preview="diff",
        )

        # Call with intent - function should not raise
        display_debug_info(temp_dir, metadata, "Test message", True, "Fix the login bug")


class TestJsonFlag:
    """Tests for --json flag behavior."""

    def test_json_requires_cache(self, mocker, temp_dir):
        """Test that --json requires existing cache."""
        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.load_cache_metadata", return_value=None)

        result = runner.invoke(app, ["--json"])

        assert result.exit_code == 1
        assert "No cached commit message" in result.output

    def test_json_shows_raw_response(self, mocker, temp_dir):
        """Test that --json shows raw LLM response."""
        from hunknote.cache import CacheMetadata

        mock_metadata = CacheMetadata(
            context_hash="abc123",
            generated_at="2026-02-14T12:00:00Z",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            staged_files=["file.py"],
            original_message="Test message",
            diff_preview="diff preview",
        )

        mocker.patch("hunknote.cli.main.get_repo_root", return_value=temp_dir)
        mocker.patch("hunknote.cli.main.load_cache_metadata", return_value=mock_metadata)
        mocker.patch("hunknote.cli.main.load_cached_message", return_value="Test message")
        mocker.patch("hunknote.cli.main.load_raw_json_response", return_value='{"title": "Test"}')

        result = runner.invoke(app, ["--json"])

        assert result.exit_code == 0
        assert "RAW LLM RESPONSE" in result.output


class TestEditFlag:
    """Tests for --edit flag behavior."""

    def test_edit_flag_in_help(self):
        """Test that --edit flag appears in help."""
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "--edit" in result.output
        assert "-e" in result.output


class TestShowInPager:
    """Tests for _show_in_pager helper function."""

    def test_falls_back_to_echo(self, mocker):
        """Test that output falls back to typer.echo when no pager available."""
        from hunknote.cli.utils import show_in_pager

        mocker.patch("shutil.which", return_value=None)
        mock_echo = mocker.patch("typer.echo")

        show_in_pager("Test content")

        mock_echo.assert_called_once_with("Test content")

    def test_uses_less_when_available(self, mocker):
        """Test that less pager is used when available."""
        from hunknote.cli.utils import show_in_pager

        mocker.patch("shutil.which", return_value="/usr/bin/less")
        mock_popen = mocker.patch("subprocess.Popen")
        mock_popen.return_value.communicate = MagicMock()

        show_in_pager("Test content")

        mock_popen.assert_called_once()
        call_args = mock_popen.call_args[0][0]
        assert "/usr/bin/less" in call_args

