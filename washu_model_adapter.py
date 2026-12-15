"""Connect the MINI classification prompt to WashU chat completions.

Python 3.9+, standard library. This module does not store credentials or
change MINI routing. Its default request still contains only model/messages.
An optional response-format factory can add a per-call strict JSON schema
after the gateway's support has been tested. No fallback is automatic.
"""

import os

from mini_llm_classifier import MiniLLMClassifier
from washu_llm_client import WashUApiClient, WashUConfig


DEFAULT_MODEL = "gpt-5.4-mini"


class WashUChatResponseError(ValueError):
    """WashU returned a response without usable chat-completion content."""

    def __init__(self, message, category="CHAT_RESPONSE_ERROR"):
        self.category = category
        super().__init__(message)


class WashUChatModel:
    """Callable adapter: messages -> chat completion text.

    It does NOT parse MINI codes. MiniLLMClassifier remains responsible
    for validating YES/NO/UNCLEAR and the flags.
    """

    def __init__(self, client, model=DEFAULT_MODEL, response_format_factory=None):

        if not callable(getattr(client, "request_json", None)):
            raise TypeError("client must provide request_json(payload)")

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a nonempty string")

        if response_format_factory is not None and not callable(response_format_factory):
            raise TypeError("response_format_factory must be callable or None")

        self._client = client
        self.model = model.strip()
        self._response_format_factory = response_format_factory

    def __call__(self, messages):
        """Call the WashU model using its documented chat-completion format."""

        if not isinstance(messages, list) or not messages:
            raise TypeError("messages must be a nonempty list")

        for message in messages:
            if (
                not isinstance(message, dict)
                or message.get("role") not in ("system", "user", "assistant")
                or not isinstance(message.get("content"), str)
            ):
                raise ValueError("Invalid chat message")

        # Default behavior matches the supplied adapter exactly.
        payload = {
            "model": self.model,
            "messages": messages
        }

        if self._response_format_factory is not None:
            try:
                response_format = self._response_format_factory(messages)
            except Exception:
                raise WashUChatResponseError(
                    "Could not build the response format",
                    category="INVALID_RESPONSE_FORMAT",
                ) from None
            json_schema = (response_format.get("json_schema")
                           if isinstance(response_format, dict) else None)
            schema = (json_schema.get("schema")
                      if isinstance(json_schema, dict) else None)
            if (
                not isinstance(response_format, dict)
                or response_format.get("type") != "json_schema"
                or not isinstance(json_schema, dict)
                or json_schema.get("strict") is not True
                or not isinstance(schema, dict)
                or schema.get("type") != "object"
            ):
                raise WashUChatResponseError(
                    "Response format must specify a strict object JSON schema",
                    category="INVALID_RESPONSE_FORMAT",
                )
            # Forward the requested format unchanged. Do not catch a gateway
            # rejection and silently resend without this constraint.
            payload["response_format"] = response_format

        response = self._client.request_json(payload)

        # According to WashU's Python example:
        # response["choices"][0]["message"]["content"]

        if not isinstance(response, dict):
            raise WashUChatResponseError(
                "Chat response must be a JSON object"
            )

        choices = response.get("choices")

        if not isinstance(choices, list) or not choices:
            raise WashUChatResponseError(
                "Chat response is missing choices"
            )

        first_choice = choices[0]

        if not isinstance(first_choice, dict):
            raise WashUChatResponseError(
                "Chat response has an invalid choice"
            )

        # Incomplete/filtered choices are not completed classifications even
        # when the provider omits or nulls the message body.
        if first_choice.get("finish_reason") == "length":
            raise WashUChatResponseError(
                "The model response was incomplete", category="INCOMPLETE_OUTPUT"
            )
        if first_choice.get("finish_reason") == "content_filter":
            raise WashUChatResponseError(
                "The model response was filtered", category="FILTERED_OUTPUT"
            )

        message = first_choice.get("message")

        if not isinstance(message, dict):
            raise WashUChatResponseError(
                "Chat response has no message"
            )

        # Refusal/filter/truncation text is not a completed classification.
        # Never include the provider's refusal or exception text in errors.
        if message.get("refusal") not in (None, ""):
            raise WashUChatResponseError(
                "The model refused the request", category="MODEL_REFUSAL"
            )
        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise WashUChatResponseError(
                "Chat response has no text content"
            )

        return content


def build_washu_classifier(model=None, client=None, response_format_factory=None):
    """Create one classifier and reuse it during the interview.

    For offline tests, provide a fake client.
    For real use, credentials come from environment variables.
    response_format_factory is optional and defaults to the original request.
    """

    if model is None:
        model = os.environ.get(
            "WASHU_MODEL_NAME",
            DEFAULT_MODEL
        )

    if client is None:
        client = WashUApiClient(
            WashUConfig.from_env()
        )

    return MiniLLMClassifier(
        WashUChatModel(client, model=model,
                       response_format_factory=response_format_factory)
    )
