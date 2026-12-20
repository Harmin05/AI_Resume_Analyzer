import logging
import time
import httpx
import httpx2
import requests
from google import genai
from google.genai import errors, types
from app.config import settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_MS = 30_000


class LLMServiceError(RuntimeError):
    """Base error raised by the LLM service."""


class LLMAuthError(LLMServiceError):
    """Raised when the LLM API key is missing, invalid, or unauthorized."""


class LLMRateLimitError(LLMServiceError):
    """Raised when the LLM provider rate-limits requests (HTTP 429)."""


class LLMNetworkError(LLMServiceError):
    """Raised on network timeouts, connection errors, or transient 5xx responses."""


def _is_auth_api_error(exc: errors.APIError) -> bool:
    """Detect non-retryable authentication or invalid API key errors."""
    code = getattr(exc, "code", None)
    if code in (401, 403):
        return True
    detail = f"{getattr(exc, 'status', '')} {getattr(exc, 'message', '')} {exc}".lower()
    return "api_key_invalid" in detail or "api key not valid" in detail or "permission_denied" in detail


def _classify_api_error(exc: errors.APIError) -> tuple[LLMServiceError, bool]:
    """Map a provider APIError to an internal exception and whether it is retryable."""
    code = getattr(exc, "code", None)
    if _is_auth_api_error(exc):
        return LLMAuthError("LLM authentication failed: check LLM_API_KEY."), False
    if code == 429:
        return LLMRateLimitError("LLM rate limit reached. Please retry shortly."), True
    if isinstance(code, int) and code >= 500:
        return LLMNetworkError(f"LLM provider server error (HTTP {code})."), True
    return LLMServiceError(f"LLM request failed (HTTP {code}): {getattr(exc, 'message', exc)}"), False


def _call_provider(
    prompt: str,
    *,
    system_instruction: str | None = None,
    api_key: str | None = None,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
) -> str:
    """Provider-specific Gemini call returning raw JSON text."""
    key = api_key if api_key is not None else settings.llm_api_key
    if not key or key == "your-gemini-api-key-here":
        raise LLMAuthError("LLM_API_KEY is not configured.")

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.1,
        system_instruction=system_instruction,
    )
    response = client.models.generate_content(
        model=settings.llm_model,
        contents=prompt,
        config=config,
    )
    text = (response.text or "").strip()
    if not text:
        raise LLMServiceError("LLM returned an empty response.")
    return text


def generate_json(
    prompt: str,
    *,
    retries: int = 3,
    system_instruction: str | None = None,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    api_key: str | None = None,
) -> str:
    """Call the configured LLM provider with retries and exponential backoff."""
    last_err: LLMServiceError | None = None

    for attempt in range(retries):
        try:
            return _call_provider(
                prompt,
                system_instruction=system_instruction,
                api_key=api_key,
                timeout_ms=timeout_ms,
            )
        except LLMAuthError:
            raise
        except errors.APIError as exc:
            mapped_err, retryable = _classify_api_error(exc)
            last_err = mapped_err
            if not retryable:
                raise mapped_err from exc
        except (
            TimeoutError,
            ConnectionError,
            OSError,
            httpx.HTTPError,
            httpx2.HTTPError,
            requests.RequestException,
        ) as exc:
            last_err = LLMNetworkError(f"Network/timeout error calling LLM: {exc}")
        except LLMServiceError as exc:
            last_err = exc

        if attempt < retries - 1:
            delay = 2**attempt
            logger.warning(
                "LLM call attempt %d/%d failed (%s). Retrying in %ds...",
                attempt + 1,
                retries,
                last_err,
                delay,
            )
            time.sleep(delay)

    assert last_err is not None
    raise last_err
