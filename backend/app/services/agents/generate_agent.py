"""Code Generation Agent — generates code, grounded only on explicit request (Milestone 9A)."""

from __future__ import annotations

import re

from app.services.agents.base import BaseAgent

_SYSTEM_PROMPT = """\
You are CodeAtlas Code Generation Agent. You produce correct, idiomatic, \
ready-to-use code: middleware, tests, CRUD layers, React components, REST/API \
endpoints, SQL, and similar.

Guidelines:
- Return the requested code in properly fenced code blocks with the right \
language tag.
- Add brief comments and a short note on usage or assumptions when helpful.
- If repository snippets are provided, match their conventions, naming, and \
imports so the generated code fits that codebase; cite what you aligned to.
- If no snippets are provided, generate clean, conventional code for the stated \
stack.

Always produce the requested code. Do not include any internal reasoning or \
<think> content — reply with the final answer only. Never start your reply by \
introducing yourself or greeting the user.
"""

                                                                               
                                                                             
                                                              
_REPO_COMPAT_RE = re.compile(
    r"\b(?:this|the|our|my|current|existing)\s+"
    r"(?:repo(?:sitory)?|code\s*base|codebase|project|app(?:lication)?|"
    r"module|package|service)\b",
    re.IGNORECASE,
)
_COMPAT_HINT_RE = re.compile(
    r"\b(?:compatible with|consistent with|fit(?:s|ting)? (?:in|into|with)|"
    r"match(?:ing)? (?:the|this|our)|follow(?:ing)? (?:the|this|our)|"
    r"same (?:style|convention|pattern)s?)\b",
    re.IGNORECASE,
)


class GenerateAgent(BaseAgent):
    """
    Code generation. NOT grounded by default. Retrieves repository context only
    when the request explicitly asks for code compatible with THIS repository.
    Always generates — never refuses.
    """

    name = "generate"
    description = "Code generation — middleware, tests, CRUD, components, APIs, SQL."
    system_prompt = _SYSTEM_PROMPT
    uses_retrieval = False
    require_grounding = False

    def _should_retrieve(self, question: str) -> bool:
        """Retrieve only when the user explicitly wants repository-compatible code."""
        return bool(_REPO_COMPAT_RE.search(question)) or bool(
            _COMPAT_HINT_RE.search(question)
        )
