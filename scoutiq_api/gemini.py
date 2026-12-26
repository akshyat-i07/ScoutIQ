"""Bounded Gemini transport for recruitment requirement extraction."""
import os
import re
from random import uniform
from datetime import datetime, timezone
from importlib.metadata import version
from time import perf_counter, sleep

from fastapi import HTTPException
from .observability import logger

DEFAULT_MODEL = "gemini-3.1-flash-lite"
last_success = None
last_failure = None


def model_name():
    return os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL


def configuration_status():
    return {"configured": bool(api_key()), "model": safe_model(),
            "last_success": last_success, "last_failure": last_failure}


def safe_model():
    model = model_name()
    return model if re.fullmatch(r"(?:models/)?gemini-[a-zA-Z0-9_.-]{1,100}", model) else "(custom identifier)"


def is_quota(detail):
    return any(term in detail for term in ("perday", "per day", "limit: 0", "billing", "daily quota"))


def failure(code, status, message, started=None, provider=None, reason=None, schema_version="unknown"):
    global last_failure
    last_failure = {"code": code, "at": datetime.now(timezone.utc).isoformat(),
                    "temporary": code in {"rate_limit", "timeout", "network", "outage"}}
    logger.warning("GEMINI code=%s provider_status=%s exception=%s reason=%s model=%s schema=%s duration_ms=%s",
                   code, getattr(provider, "code", None), type(provider).__name__ if provider else None,
                   reason, safe_model(), schema_version,
                   round((perf_counter() - started) * 1000) if started is not None else None)
    return HTTPException(status, message, headers={"X-ScoutIQ-Error-Code": code})


def api_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return key if key and key != "REPLACE_WITH_GEMINI_API_KEY" else None


def generate(instruction: str, contents: str, schema: dict) -> str:
    global last_success
    key = api_key()
    if key is None:
        raise failure("missing_key", 503, "Set GEMINI_API_KEY in the project-root .env file and restart the ScoutIQ backend.")
    try:
        timeout = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))
        attempts = int(os.getenv("GEMINI_MAX_ATTEMPTS", "2"))
        if not 1 <= timeout <= 60 or not 1 <= attempts <= 3:
            raise ValueError
    except ValueError:
        raise failure("invalid_config", 503, "Set GEMINI_TIMEOUT_SECONDS to 1–60 and GEMINI_MAX_ATTEMPTS to 1–3.") from None

    try:
        import httpx2 as httpx
        from google import genai
        from google.genai import errors, types
    except ImportError:
        raise HTTPException(503, "Install the backend requirements to enable the recruitment assistant.") from None

    model = model_name()
    schema_version = "semantic-compact-v1" if "requirements" in schema.get("properties", {}) else "diagnostic"
    started = perf_counter()
    logger.info("GEMINI request started model=%s sdk=%s schema=%s key_configured=yes", safe_model(), version("google-genai"), schema_version)

    def rejected(code, status, message, error, reason=None):
        return failure(code, status, message, started, error, reason, schema_version)

    def perform(client):
        config = types.GenerateContentConfig(
            system_instruction=instruction, response_mime_type="application/json",
            response_json_schema=schema, max_output_tokens=2048,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        for attempt in range(1, attempts + 1):
            try:
                return client.models.generate_content(model=model, contents=contents, config=config)
            except (errors.APIError, httpx.TransportError) as error:
                status = getattr(error, "code", None)
                retryable = isinstance(error, httpx.TransportError) or (
                    status in (429, 500, 502, 503, 504) and not is_quota((error.message or "").casefold())
                )
                if not retryable or attempt == attempts:
                    raise
                delay = 0.25 * 2 ** (attempt - 1) + uniform(0, 0.2)
                headers = getattr(getattr(error, "response", None), "headers", {})
                if headers and headers.get("Retry-After"):
                    try:
                        delay = max(delay, float(headers["Retry-After"]))
                    except ValueError:
                        raise error from None
                if delay > 2:
                    raise
                logger.warning("GEMINI transient failure status=%s retry_attempt=%d", status, attempt + 1)
                sleep(delay)
    try:
        with genai.Client(api_key=key, vertexai=False, http_options=types.HttpOptions(
            timeout=timeout * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        )) as client:
            response = perform(client)
    except httpx.TimeoutException:
        raise rejected("timeout", 504, "Gemini timed out. Try again.", None) from None
    except httpx.RequestError as error:
        raise rejected("network", 503, "Gemini could not be reached. Try again.", error) from None
    except errors.APIError as error:
        # Inspect provider text for classification only. Never log or return the raw text.
        detail = (error.message or "").casefold()
        if error.code == 429:
            if is_quota(detail):
                raise rejected("quota", 429, "The configured Gemini quota is exhausted or unavailable.", error) from None
            raise rejected("rate_limit", 429, "Gemini is rate-limited. Try again shortly.", error) from None
        if error.code == 401 or "api key not valid" in detail or "api_key_invalid" in detail:
            raise rejected("authentication", 503, "Gemini authentication failed. Check the configured API key.", error) from None
        if error.code == 403:
            raise rejected("permission", 503, "Gemini denied access. Check the API key restrictions and project permissions.", error) from None
        if error.code == 404:
            raise rejected("model_unavailable", 503, "The configured Gemini model is unavailable.", error) from None
        if error.code == 400:
            if "schema" in detail:
                reason = "schema exceeds provider state limit" if "states" in detail else "schema rejected"
                raise rejected("schema_rejected", 503, "Gemini rejected the response schema. See the backend terminal.", error, reason) from None
            raise rejected("invalid_request", 503, "Gemini rejected the request. See the backend terminal.", error, "invalid argument") from None
        if error.code == 504:
            raise rejected("timeout", 504, "Gemini timed out. Try again.", error) from None
        raise rejected("outage", 503, "Gemini is temporarily unavailable. Manual recruitment remains available.", error) from None
    except Exception as error:
        raise rejected("internal_error", 502, "The AI service encountered an unexpected error. See the backend terminal.", error) from None

    output = response.text
    if not output or len(output) > 12_000:
        raise rejected("invalid_response", 502, "Gemini returned an incomplete or oversized interpretation.", None)
    last_success = datetime.now(timezone.utc).isoformat()
    logger.info("GEMINI response received duration_ms=%d", (perf_counter() - started) * 1000)
    return output


if __name__ == "__main__":
    import logging
    from pathlib import Path
    from dotenv import load_dotenv

    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False, interpolate=False, encoding="utf-8-sig")
    try:
        generate("Return a JSON object confirming connectivity.", "Synthetic connectivity check.",
                 {"type": "object", "properties": {"ready": {"type": "boolean"}}, "required": ["ready"]})
    except HTTPException as error:
        print(error.detail)
        raise SystemExit(1) from None
    print("Gemini returned structured output.")
