"""Service exceptions. reviews/runner.py maps them to safe error codes by name."""


class InvalidDeckError(Exception):
    """The file is not a readable .pptx package (corrupt, wrong type)."""


class ToplineDataError(Exception):
    """Reference top-line data breaks the CONTRACTS.md rules."""


class ProviderUnavailable(Exception):
    """No AI provider configured (e.g. OPENAI_API_KEY or OPENAI_MODEL missing)."""


class ProviderFailed(Exception):
    """The provider call failed or timed out."""


class InvalidProviderResponse(Exception):
    """The provider answered, but the answer broke the result contract."""
