"""AI provider behind server-side env configuration (CONTRACTS.md).

Configuration (environment or the git-ignored .env file, never in code or Git):
  OPENAI_API_KEY          required for live reviews
  OPENAI_MODEL            required: the exact API model ID your account may use
  OPENAI_TIMEOUT_SECONDS  optional, default 60

The answer is an untrusted candidate: review.review_deck validates it. Prompts,
deck text and keys are never logged."""
import json
import logging
import os

from .errors import InvalidProviderResponse, ProviderFailed, ProviderUnavailable
from .prompts import RESPONSE_SCHEMA, SYSTEM_PROMPT

logger = logging.getLogger(__name__)


class OpenAIProvider:
    name = "openai"

    def __init__(self, *, api_key, model, timeout=60.0, client=None):
        self.model = model
        self.timeout = timeout
        if client is None:
            import openai

            client = openai.OpenAI(api_key=api_key, timeout=timeout, max_retries=1)
        self.client = client

    def generate_review(self, review_payload):
        import openai

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(review_payload, ensure_ascii=False)},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "deck_review", "strict": True, "schema": RESPONSE_SCHEMA},
                },
                max_completion_tokens=4000,
                timeout=self.timeout,
            )
        except openai.APITimeoutError as exc:
            logger.warning("OpenAI timeout")
            raise ProviderFailed("timeout") from exc
        except openai.OpenAIError as exc:
            # Type only: the message may echo request details.
            logger.warning("OpenAI error: %s", type(exc).__name__)
            raise ProviderFailed(type(exc).__name__) from exc

        choice = response.choices[0]
        if getattr(choice.message, "refusal", None):
            raise ProviderFailed("refusal")
        if choice.finish_reason != "stop":
            raise InvalidProviderResponse(f"finish_reason={choice.finish_reason}")
        try:
            return json.loads(choice.message.content or "")
        except json.JSONDecodeError as exc:
            raise InvalidProviderResponse("not JSON") from exc


def get_provider():
    """The configured provider, or raise ProviderUnavailable."""
    from django.conf import settings

    if getattr(settings, "TESTING", False):
        raise ProviderUnavailable("Real AI calls are disabled while testing")
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("OPENAI_MODEL", "").strip()
    if not api_key or not model:
        raise ProviderUnavailable("Set OPENAI_API_KEY and OPENAI_MODEL in .env")
    try:
        timeout = float(os.environ.get("OPENAI_TIMEOUT_SECONDS", "60"))
    except ValueError:
        timeout = 60.0
    return OpenAIProvider(api_key=api_key, model=model, timeout=timeout)


def generate_review(review_payload, provider=None):
    """-> untrusted candidate {"findings": [...]}; the caller validates it."""
    return (provider or get_provider()).generate_review(review_payload)
