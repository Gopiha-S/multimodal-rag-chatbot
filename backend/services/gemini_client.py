"""
Shared Gemini client + retry wrapper.

Gemini's API occasionally returns 503 UNAVAILABLE ("model is currently
experiencing high demand") — a transient, server-side condition that
usually resolves within seconds. Rather than every service file failing
outright on this, all Gemini calls should go through
generate_content_with_retry() here, which automatically retries with
exponential backoff before giving up.
"""
from google import genai
from google.genai import errors as genai_errors
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings

client = genai.Client(api_key=settings.gemini_api_key)


FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]


@retry(
    retry=retry_if_exception_type(genai_errors.ServerError),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    stop=stop_after_attempt(4),
    reraise=True,
)
def _generate_content_single_model(**kwargs):
    return client.models.generate_content(**kwargs)


def generate_content_with_retry(**kwargs):
    """
    Tries the requested model first (4 retries w/ backoff). If that
    model is still failing after all retries, falls through to the
    next model in FALLBACK_MODELS instead of surfacing a 503.
    """
    model = kwargs.pop("model")
    models_to_try = [model] + [m for m in FALLBACK_MODELS if m != model]
    last_error = None
    for m in models_to_try:
        try:
            return _generate_content_single_model(model=m, **kwargs)
        except genai_errors.ServerError as e:
            last_error = e
            print(f"[gemini_client] {m} failed after retries, trying next model")
    raise last_error


@retry(
    retry=retry_if_exception_type(genai_errors.ServerError),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    stop=stop_after_attempt(4),
    reraise=True,
)
def embed_content_with_retry(**kwargs):
    """Same retry protection as generate_content_with_retry, for embed_content()."""
    return client.models.embed_content(**kwargs)