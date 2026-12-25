"""Configuration for hunknote LLM providers.

Configuration is now loaded from ~/.hunknote/config.yaml
Use 'hunknote config' commands to modify settings.
"""

from enum import Enum


class LLMProvider(Enum):
    """Supported LLM providers."""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"
    MISTRAL = "mistral"
    COHERE = "cohere"
    GROQ = "groq"
    OPENROUTER = "openrouter"


# ============================================================
# DEFAULT FALLBACK VALUES
# ============================================================
# These are used only if ~/.hunknote/config.yaml doesn't exist

DEFAULT_PROVIDER = LLMProvider.GOOGLE
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_MAX_TOKENS = 1500
DEFAULT_TEMPERATURE = 0.3


# ============================================================
# ACTIVE CONFIGURATION (loaded from global config)
# ============================================================

# Initially set to defaults - will be overridden by load_config()
ACTIVE_PROVIDER = DEFAULT_PROVIDER
ACTIVE_MODEL = DEFAULT_MODEL
MAX_TOKENS = DEFAULT_MAX_TOKENS
TEMPERATURE = DEFAULT_TEMPERATURE


def load_config():
    """Load configuration from global config file.

    This should be called by the CLI before using the LLM.
    """
    global ACTIVE_PROVIDER, ACTIVE_MODEL, MAX_TOKENS, TEMPERATURE

    try:
        # Import here to avoid circular dependency
        from hunknote import global_config

        provider = global_config.get_active_provider()
        model = global_config.get_active_model()
        max_tokens = global_config.get_max_tokens()
        temperature = global_config.get_temperature()

        if provider:
            ACTIVE_PROVIDER = provider
        if model:
            ACTIVE_MODEL = model
        if max_tokens is not None:
            MAX_TOKENS = max_tokens
        if temperature is not None:
            TEMPERATURE = temperature

    except (ImportError, Exception):
        # Use defaults if global_config isn't available or has issues
        pass


# ============================================================
# AVAILABLE MODELS PER PROVIDER
# ============================================================

# Low-cost models come first: the first entry is what the interactive
# pickers select by default.

AVAILABLE_MODELS = {
    LLMProvider.ANTHROPIC: [
        "claude-haiku-5-5",
        "claude-sonnet-5-6",
        "claude-opus-5-6",
        "claude-fable-5-2",
    ],
    LLMProvider.OPENAI: [
        "gpt-6-luna",
        "gpt-6.1-terra",
        "gpt-6.2-sol",
        "gpt-6.3-astra",
    ],
    LLMProvider.GOOGLE: [
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-helium",
        "gemini-4-neon",
        "gemini-4-carbon",
    ],
    LLMProvider.MISTRAL: [
        "mistral-5-flash",
        "mistral-5-nano",
        "mistral-small-latest",
        "mistral-large-4-0",
    ],
    LLMProvider.COHERE: [
        "command-a-plus-05-2026",
    ],
    LLMProvider.GROQ: [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
    ],
    LLMProvider.OPENROUTER: [
        # Anthropic via OpenRouter
        "anthropic/claude-haiku-5.5",
        "anthropic/claude-sonnet-5.6",
        "anthropic/claude-opus-5.6",
        # OpenAI via OpenRouter
        "openai/gpt-oss-120b",
        "openai/gpt-6-luna",
        "openai/gpt-6.1-terra",
        "openai/gpt-6.2-sol",
        "openai/gpt-6.3-astra",
        # Google via OpenRouter
        "google/gemini-3.5-flash-lite",
        "google/gemini-helium",
        "google/gemini-4-neon",
        "google/gemini-4-carbon",
        # Mistral via OpenRouter
        "mistralai/mistral-5-flash",
        "mistralai/mistral-large-4-0",
        # Cohere via OpenRouter
        "cohere/command-a-plus",
        # DeepSeek via OpenRouter
        "deepseek/deepseek-v4.1-flash",
        "deepseek/deepseek-v4-pro-0813",
        # Qwen via OpenRouter
        "qwen/qwen4-35b-a3b",
        "qwen/qwen4-max",
    ],
}

# ============================================================
# API KEY ENVIRONMENT VARIABLES
# ============================================================

API_KEY_ENV_VARS = {
    LLMProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
    LLMProvider.OPENAI: "OPENAI_API_KEY",
    LLMProvider.GOOGLE: "GOOGLE_API_KEY",
    LLMProvider.MISTRAL: "MISTRAL_API_KEY",
    LLMProvider.COHERE: "COHERE_API_KEY",
    LLMProvider.GROQ: "GROQ_API_KEY",
    LLMProvider.OPENROUTER: "OPENROUTER_API_KEY",
}


def get_api_key_env_var(provider: LLMProvider) -> str:
    """Get the environment variable name for the API key.

    Args:
        provider: The LLM provider.

    Returns:
        The environment variable name.
    """
    return API_KEY_ENV_VARS[provider]

