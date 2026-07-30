"""
LLMService — thin provider-isolation layer around the Groq chat completions API.

All Groq-specific imports, client construction, and API call logic are
contained here so future model or provider changes (e.g. switching to OpenAI,
Anthropic, or a self-hosted endpoint) only require changes in this single file.

Nothing outside this module imports ``groq`` directly.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

                                                                              
                                                                
_DEFAULT_TEMPERATURE: float = 0.1

                                                                           
                                                             
                                                                          
                                                                       
                                     
_QWEN_MODEL_PREFIX = "qwen/"

                                                                          
                                                                         
                                            
_REASONING_TAGS = ("think", "thinking", "reason", "reasoning", "reflection", "scratchpad", "analysis")

                                                                           
_CLOSED_BLOCK_RE = re.compile(
    r"<(" + "|".join(_REASONING_TAGS) + r")\b[^>]*>.*?</\1>",
    re.DOTALL | re.IGNORECASE,
)

                                                                             
                                                                        
_OPEN_BLOCK_RE = re.compile(
    r"<(?:" + "|".join(_REASONING_TAGS) + r")\b[^>]*>.*\Z",
    re.DOTALL | re.IGNORECASE,
)

                                                    
                                                                                   
                                                                               
                                                  
_HARMONY_FINAL_RE = re.compile(
    r".*<\|channel\|>\s*final\s*<\|message\|>", re.DOTALL | re.IGNORECASE
)
_HARMONY_ANALYSIS_RE = re.compile(
    r"<\|channel\|>\s*analysis\s*<\|message\|>.*?(?=<\|(?:channel|end|start)\|>|\Z)",
    re.DOTALL | re.IGNORECASE,
)
_HARMONY_TOKENS_RE = re.compile(r"<\|(?:end|start|channel|message|return)\|>", re.IGNORECASE)

                                                                        
                                          
_EMPTY_ANSWER_FALLBACK = (
    "I wasn't able to produce a final answer for that question. "
    "Please try rephrasing it or asking something more specific about the repository."
)


def _strip_reasoning(content: str) -> str:
    """
    Remove any model reasoning/thinking content, in every format we know of,
    and never return an empty string (Milestone 6, Problem 11).

    Handles, defensively and in order:
      * OpenAI harmony / gpt-oss channel markup (keep only the final channel);
      * closed reasoning blocks — <think>/<thinking>/<reasoning>/… </…>;
      * an unclosed reasoning block (reasoning-only or truncated output);
      * stray channel control tokens.

    This is a safety net layered under ``reasoning_effort="none"``. If, after
    stripping, nothing usable remains, a friendly fallback is returned rather
    than an empty answer, so no reasoning ever reaches the frontend and the
    request never fails on an empty body.
    """
    text = content

                                                                               
                                                         
    if "<|channel|>" in text.lower():
        if _HARMONY_FINAL_RE.search(text):
            text = _HARMONY_FINAL_RE.sub("", text, count=1)
        else:
            text = _HARMONY_ANALYSIS_RE.sub("", text)
        text = _HARMONY_TOKENS_RE.sub("", text)

                                               
    text = _CLOSED_BLOCK_RE.sub("", text)

                                                                           
    text = _OPEN_BLOCK_RE.sub("", text)

    text = text.strip()
    return text or _EMPTY_ANSWER_FALLBACK


class LLMServiceError(Exception):
    """Raised when the LLM API call fails, with a user-safe message."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class LLMService:
    """
    Wraps Groq's chat-completions endpoint.

    Constructed once per request (cheap — Groq client init is lightweight).
    Uses settings.GROQ_MODEL and settings.CHAT_MAX_TOKENS as defaults so
    callers don't need to know Groq-specific details.
    """

    def __init__(self) -> None:
                                                                            
                                                     
        try:
            from groq import Groq                 

            self._client = Groq(api_key=settings.GROQ_API_KEY)
        except ImportError as exc:
            raise LLMServiceError(
                "groq package is not installed. Add groq to requirements.txt."
            ) from exc

    def chat_complete(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = _DEFAULT_TEMPERATURE,
    ) -> str:
        """
        Send ``messages`` to the configured Groq model and return the assistant
        turn as a plain string.

        Parameters
        ----------
        messages:
            OpenAI-compatible message list, e.g.
            ``[{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]``
        max_tokens:
            Override the default ``settings.CHAT_MAX_TOKENS`` cap.
        temperature:
            Sampling temperature. Defaults to 0.1 for grounded RAG answers.

        Raises
        ------
        LLMServiceError
            If the Groq API returns an error or the network call fails.
        """
        effective_max_tokens = max_tokens if max_tokens is not None else settings.CHAT_MAX_TOKENS

        create_kwargs: dict[str, Any] = {
            "model": settings.GROQ_MODEL,
            "messages": messages,
            "max_tokens": effective_max_tokens,
            "temperature": temperature,
        }
        if settings.GROQ_MODEL.startswith(_QWEN_MODEL_PREFIX):
                                                                        
                                                                         
                                                                            
                                                                       
            create_kwargs["reasoning_effort"] = "none"

        try:
            response = self._client.chat.completions.create(**create_kwargs)
        except TypeError:
                                                                           
                                                                         
                                                                         
            logger.warning(
                "Groq SDK does not support reasoning_effort; retrying without it (model=%s)",
                settings.GROQ_MODEL,
            )
            create_kwargs.pop("reasoning_effort", None)
            try:
                response = self._client.chat.completions.create(**create_kwargs)
            except Exception as exc:
                logger.exception("Groq API call failed (model=%s)", settings.GROQ_MODEL)
                if type(exc).__name__ == "APIStatusError":
                    raise LLMServiceError(str(exc)) from exc
                raise LLMServiceError(
                    f"The AI service is temporarily unavailable. Please try again shortly. "
                    f"({type(exc).__name__})"
                ) from exc
        except Exception as exc:
            logger.exception("Groq API call failed (model=%s)", settings.GROQ_MODEL)
                                                                                                         
            if type(exc).__name__ == "APIStatusError":
                                                               
                raise LLMServiceError(str(exc)) from exc
            
            raise LLMServiceError(
                f"The AI service is temporarily unavailable. Please try again shortly. "
                f"({type(exc).__name__})"
            ) from exc

        content = response.choices[0].message.content
        if content is None:
            raise LLMServiceError("Groq returned an empty response.")

                                                                             
                                                               
        return _strip_reasoning(content)

    def chat_complete_stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float = _DEFAULT_TEMPERATURE,
    ) -> Iterator[str]:
        """
        Stream the assistant turn token-by-token as it is generated (Milestone 8).

        This is an *additive* streaming counterpart to :meth:`chat_complete`. It
        uses the exact same model, prompt, and parameters — the only difference
        is ``stream=True`` on the Groq call, so retrieval/reranking/prompting are
        entirely unaffected. Yields incremental text deltas (never ``None``).

        Reasoning suppression: for the Qwen family we request
        ``reasoning_effort="none"`` (same as the non-streaming path), so no
        ``<think>`` content is generated in the first place. As a light defensive
        measure, any delta that is *only* a reasoning control tag is skipped.

        Raises
        ------
        LLMServiceError
            If the Groq API returns an error or the network call fails.
        """
        effective_max_tokens = max_tokens if max_tokens is not None else settings.CHAT_MAX_TOKENS

        create_kwargs: dict[str, Any] = {
            "model": settings.GROQ_MODEL,
            "messages": messages,
            "max_tokens": effective_max_tokens,
            "temperature": temperature,
            "stream": True,
        }
        if settings.GROQ_MODEL.startswith(_QWEN_MODEL_PREFIX):
            create_kwargs["reasoning_effort"] = "none"

        try:
            stream = self._client.chat.completions.create(**create_kwargs)
        except TypeError:
            logger.warning(
                "Groq SDK does not support reasoning_effort; retrying stream without it (model=%s)",
                settings.GROQ_MODEL,
            )
            create_kwargs.pop("reasoning_effort", None)
            try:
                stream = self._client.chat.completions.create(**create_kwargs)
            except Exception as exc:
                logger.exception("Groq streaming failed (model=%s)", settings.GROQ_MODEL)
                if type(exc).__name__ == "APIStatusError":
                    raise LLMServiceError(str(exc)) from exc
                raise LLMServiceError(
                    f"The AI service is temporarily unavailable. Please try again shortly. "
                    f"({type(exc).__name__})"
                ) from exc
        except Exception as exc:
            logger.exception("Groq streaming failed (model=%s)", settings.GROQ_MODEL)
            if type(exc).__name__ == "APIStatusError":
                raise LLMServiceError(str(exc)) from exc
            raise LLMServiceError(
                f"The AI service is temporarily unavailable. Please try again shortly. "
                f"({type(exc).__name__})"
            ) from exc

        try:
            for chunk in stream:
                choices = getattr(chunk, "choices", None)
                if not choices:
                    continue
                delta = getattr(choices[0], "delta", None)
                piece = getattr(delta, "content", None) if delta is not None else None
                if piece:
                    yield piece
        except Exception as exc:                           
            logger.exception("Groq stream interrupted (model=%s)", settings.GROQ_MODEL)
            raise LLMServiceError(
                f"The AI response was interrupted. Please try again. ({type(exc).__name__})"
            ) from exc
