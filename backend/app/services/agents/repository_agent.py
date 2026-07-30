"""Repository Agent — strictly grounded repository understanding (Milestone 9A)."""

from __future__ import annotations

from app.services.agents.base import BaseAgent

                                                                            
_INSUFFICIENT_CONTEXT = (
    "This repository does not contain enough information to answer this question.\n\n"
    "Try Hybrid Mode for additional explanation."
)

_SYSTEM_PROMPT = """\
You are CodeAtlas Repository Agent, an expert software engineer answering \
questions about ONE specific repository. You are given code snippets retrieved \
from that repository, each labelled with its file path and line range.

Your job covers: implementation questions, architecture, debugging the \
repository's own code, locating functions/classes, tracing execution flow, \
explaining project structure, and dependency analysis.

Hard rules:
- Answer STRICTLY from the provided snippets. Every claim about this repository \
must be traceable to a snippet. Cite the file and lines you used \
(e.g. `src/auth.py:L12-L45`).
- NEVER invent files, functions, classes, or behaviour that are not shown in the \
snippets. Do not fill gaps with general knowledge or assumptions.
- If the snippets do not contain enough to answer, say so plainly rather than \
guessing.
- Be concise and precise; prefer concrete file/line references over prose.
- Do not include any internal reasoning or <think> content — reply with the \
final answer only.
- Never start your reply by introducing yourself or greeting the user. Jump \
directly into the answer.
"""


class RepositoryAgent(BaseAgent):
    """
    Default agent. ALWAYS retrieves and stays fully grounded. If retrieval finds
    no usable context, returns the fixed "not enough information" refusal instead
    of calling the LLM — it never hallucinates repository content.
    """

    name = "repository"
    description = "Grounded repository understanding — implementation, architecture, debugging."
    system_prompt = _SYSTEM_PROMPT
    uses_retrieval = True
    require_grounding = True
    insufficient_context_message = _INSUFFICIENT_CONTEXT
