"""Credential-safe WashU AI gateway client (Stage 2: transport only).

Python 3.9+, standard library only. Does not assume a model's JSON request
or response schema; use request_json() once that schema is confirmed.

Environment variables are read only when Config.from_env() is called.
Never log the config, HTTP bodies, headers, or tokens.
"""

from dataclasses import dataclass, field
import json
import os
import re
import time
from urllib import error, parse, request


class WashUClientError(RuntimeError):
    """Safe-to-display client failure; never includes response bodies."""


class WashUAuthError(WashUClientError):
    """OAuth authentication failed."""


class WashUApiError(WashUClientError):
    """The model gateway request failed."""


class WashUContentFilterError(WashUApiError):
    """A gateway explicitly identified a content-policy block."""

    category = "FILTERED_OUTPUT"


class WashUTransportError(WashUClientError):
    """Network/transport failure, separate from model classification."""


@dataclass(frozen=True)
class HttpResult:
    status: int
    body: bytes
    content_filtered: bool = False


def _confirmed_content_filter(body):
    """Read only explicit structured filter codes; never retain error text."""
    try:
        data = json.loads(body)
    except (TypeError, ValueError, UnicodeError):
        return False
    error_data = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error_data, dict):
        return False
    if error_data.get("code") == "content_filter":
        return True
    for name in ("innererror", "inner_error"):
        inner = error_data.get(name)
        if isinstance(inner, dict) and inner.get("code") == "ResponsibleAIPolicyViolation":
            return True
    return False


class UrllibTransport:
    """Default HTTPS transport. Tests inject a fake with the same post API."""

    MAX_RESPONSE_BYTES = 1024 * 1024

    def post(self, url, *, headers, body, timeout):
        req = request.Request(url, data=body, headers=headers, method="POST")
        try:
            with request.urlopen(req, timeout=timeout) as response:
                data = response.read(self.MAX_RESPONSE_BYTES + 1)
                if len(data) > self.MAX_RESPONSE_BYTES:
                    raise WashUTransportError("HTTP response was too large")
                return HttpResult(response.getcode(), data)
        except error.HTTPError as exc:
            # Inspect a bounded 400 body in memory for known filter codes only.
            # Messages, headers and raw bodies never enter results or exceptions.
            try:
                filtered = False
                if exc.code == 400:
                    raw = exc.read(self.MAX_RESPONSE_BYTES + 1)
                    if len(raw) <= self.MAX_RESPONSE_BYTES:
                        filtered = _confirmed_content_filter(raw)
                return HttpResult(exc.code, b"", content_filtered=filtered)
            finally:
                exc.close()
        except WashUTransportError:
            raise
        except (error.URLError, OSError):
            raise WashUTransportError("Network request failed") from None


@dataclass(frozen=True)
class WashUConfig:
    token_url: str
    scope: str
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    api_key: str = field(repr=False)
    model_url: str = ""
    api_key_header: str = ""
    timeout_seconds: float = 30.0

    def __post_init__(self):
        for name in (
            "token_url", "scope", "client_id", "client_secret", "api_key",
            "model_url", "api_key_header",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing required WashU configuration: " + name)

        for name in ("token_url", "model_url"):
            parsed = parse.urlsplit(getattr(self, name))
            if (parsed.scheme != "https" or not parsed.hostname or
                    parsed.username is not None or parsed.password is not None or
                    parsed.fragment):
                raise ValueError(name + " must be an HTTPS URL without embedded credentials")

        # Headers are configured from the WashU docs, not guessed.
        if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", self.api_key_header):
            raise ValueError("Invalid API key header name")
        if self.api_key_header.lower() in ("authorization", "content-type", "accept"):
            raise ValueError("API key header conflicts with required HTTP headers")
        if (isinstance(self.timeout_seconds, bool) or
                not isinstance(self.timeout_seconds, (int, float)) or
                not 0 < self.timeout_seconds <= 300):
            raise ValueError("timeout_seconds must be between 0 and 300")

    @classmethod
    def from_env(cls):
        """Read private values from the RIS process environment; never print them."""
        variables = {
            "token_url": "WASHU_TOKEN_URL",
            "scope": "WASHU_OAUTH_SCOPE",
            "client_id": "WASHU_CLIENT_ID",
            "client_secret": "WASHU_CLIENT_SECRET",
            "api_key": "WASHU_API_KEY",
            "model_url": "WASHU_MODEL_URL",
            "api_key_header": "WASHU_API_KEY_HEADER",
        }
        missing = [env for env in variables.values() if not os.environ.get(env, "").strip()]
        if missing:
            # Variable names are safe; their secret values are never included.
            raise ValueError("Missing environment variables: " + ", ".join(missing))
        return cls(**{name: os.environ[env] for name, env in variables.items()})


class WashUApiClient:
    """OAuth client-credentials login, token reuse, and HTTPS JSON requests.

    Not yet a MINI classifier: the model JSON schema depends on WashU's docs.
    The default use is a single-threaded developer/test script.
    """

    def __init__(self, config, transport=None, clock=None, refresh_margin_seconds=300):
        if not isinstance(config, WashUConfig):
            raise TypeError("config must be a WashUConfig")
        if refresh_margin_seconds < 0:
            raise ValueError("refresh_margin_seconds must be nonnegative")
        self._config = config
        self._transport = transport if transport is not None else UrllibTransport()
        self._clock = clock if clock is not None else time.monotonic
        self._refresh_margin = refresh_margin_seconds
        self._token = None
        self._token_valid_until = 0.0

    def _post(self, url, headers, body):
        try:
            result = self._transport.post(
                url, headers=headers, body=body,
                timeout=self._config.timeout_seconds,
            )
        except WashUClientError:
            raise
        except Exception:
            # An injected provider/network error might contain sensitive details.
            raise WashUTransportError("HTTP transport failed") from None
        if not isinstance(result, HttpResult):
            raise WashUTransportError("HTTP transport returned an invalid result")
        return result

    @staticmethod
    def _json_body(body, exception_type):
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, TypeError):
            raise exception_type("Response was not valid JSON") from None

    def _fetch_token(self):
        # Standard Microsoft Entra OAuth client_credentials form; values are
        # configurable because the tenant endpoint/scope are institution-specific.
        form = parse.urlencode({
            "grant_type": "client_credentials",
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
            "scope": self._config.scope,
        }).encode("utf-8")
        response = self._post(
            self._config.token_url,
            {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            form,
        )
        if not 200 <= response.status < 300:
            raise WashUAuthError("OAuth token request failed (HTTP {})".format(response.status))

        data = self._json_body(response.body, WashUAuthError)
        if not isinstance(data, dict):
            raise WashUAuthError("OAuth response must be a JSON object")
        token = data.get("access_token")
        seconds = data.get("expires_in")
        if not isinstance(token, str) or not token.strip():
            raise WashUAuthError("OAuth response lacks an access token")
        if isinstance(seconds, bool) or not isinstance(seconds, (int, str)):
            raise WashUAuthError("OAuth response has an invalid expires_in")
        try:
            seconds = int(seconds)
        except ValueError:
            raise WashUAuthError("OAuth response has an invalid expires_in") from None
        if seconds <= 0:
            raise WashUAuthError("OAuth response has an invalid expires_in")

        # Refresh early, but still allow short-lived synthetic tokens in tests.
        early = min(self._refresh_margin, seconds / 2.0)
        self._token = token
        self._token_valid_until = self._clock() + seconds - early
        return token

    def _get_token(self):
        if self._token is not None and self._clock() < self._token_valid_until:
            return self._token
        return self._fetch_token()

    def _send_model_request(self, body, token):
        return self._post(
            self._config.model_url,
            {
                "Authorization": "Bearer " + token,
                self._config.api_key_header: self._config.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            body,
        )

    def request_json(self, payload):
        """POST caller-supplied JSON and return the gateway's JSON object.

        The exact model payload/extraction will be added only after checking
        WashU's model-specific request/response example.
        """
        if not isinstance(payload, dict):
            raise TypeError("Model request payload must be a dict")
        try:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("Model payload must be JSON-serializable") from None

        response = self._send_model_request(body, self._get_token())
        if response.status == 401:
            # The token may have been revoked before its advertised expiry.
            # Retry once with a fresh token; never retry indefinitely.
            self._token = None
            response = self._send_model_request(body, self._get_token())

        if not 200 <= response.status < 300:
            if response.status == 400 and response.content_filtered is True:
                raise WashUContentFilterError("Model request was blocked by a content filter") from None
            raise WashUApiError("Model request failed (HTTP {})".format(response.status))
        data = self._json_body(response.body, WashUApiError)
        if not isinstance(data, dict):
            raise WashUApiError("Model response must be a JSON object")
        return data
