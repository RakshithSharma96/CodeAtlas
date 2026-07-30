"""
Multi-agent chat layer (Milestone 9A).

Five agents share ONE chat endpoint and all the same underlying services
(embedding, Qdrant retrieval, reranking, LLM). The :class:`AgentRouter`
dispatches the selected agent; each :class:`Agent` owns only its behaviour and
system prompt.
"""

from app.services.agents.base import Agent, BaseAgent
from app.services.agents.generate_agent import GenerateAgent
from app.services.agents.hybrid_agent import HybridAgent
from app.services.agents.knowledge_agent import KnowledgeAgent
from app.services.agents.repository_agent import RepositoryAgent
from app.services.agents.router import DEFAULT_AGENT, AgentRouter
from app.services.agents.tutor_agent import TutorAgent

__all__ = [
    "Agent",
    "BaseAgent",
    "AgentRouter",
    "DEFAULT_AGENT",
    "RepositoryAgent",
    "KnowledgeAgent",
    "HybridAgent",
    "TutorAgent",
    "GenerateAgent",
]
