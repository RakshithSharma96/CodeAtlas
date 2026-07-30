"""
AgentRouter — dispatches a selected agent name to its implementation (Milestone 9A).

This is the single decision point behind the unified chat endpoint. The API
accepts ``repository_id``, ``message``/``question`` and ``agent``; the router
maps ``agent`` → the correct :class:`Agent`. There is exactly ONE chat pipeline
entry point — no per-agent endpoints.

Agents are cheap to construct (their sub-services are lightweight), so a fresh
instance is returned per call, mirroring the existing per-request ``ChatService``
lifecycle.
"""

from __future__ import annotations

from app.schemas.chat import AgentType
from app.services.agents.base import Agent
from app.services.agents.generate_agent import GenerateAgent
from app.services.agents.hybrid_agent import HybridAgent
from app.services.agents.knowledge_agent import KnowledgeAgent
from app.services.agents.repository_agent import RepositoryAgent
from app.services.agents.tutor_agent import TutorAgent

                                                                           
                                       
DEFAULT_AGENT: AgentType = AgentType.REPOSITORY

                                                                               
                                                           
_AGENT_CLASSES: dict[AgentType, type[Agent]] = {
    AgentType.REPOSITORY: RepositoryAgent,
    AgentType.KNOWLEDGE: KnowledgeAgent,
    AgentType.HYBRID: HybridAgent,
    AgentType.TUTOR: TutorAgent,
    AgentType.GENERATE: GenerateAgent,
}


class AgentRouter:
    """Resolves an :class:`AgentType` to a ready-to-use :class:`Agent` instance."""

    def get(self, agent: AgentType | None = None) -> Agent:
        """
        Return the agent for ``agent``. Falls back to :data:`DEFAULT_AGENT` when
        ``agent`` is ``None`` (backwards compatibility with the pre-agent API).
        """
        selected = agent or DEFAULT_AGENT
        agent_cls = _AGENT_CLASSES.get(AgentType(selected))
        if agent_cls is None:                                                    
            agent_cls = _AGENT_CLASSES[DEFAULT_AGENT]
        return agent_cls()
