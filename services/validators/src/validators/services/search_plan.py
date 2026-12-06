"""Search words for the deep search: how people with the idea's problem would ask about it.

The model only chooses what to search for. Scouts drops any site that is not on its own list, the
relevance check still judges every complaint found, and nothing here scores or decides.
"""

import asyncio
import html
import logging
import re

from common.contracts.agents import SearchPlan
from common.contracts.base import ContractModel
from common.contracts.core import IdeaInput
from common.contracts.tools import ChatMessage
from common.llm import LLMClient, LLMError
from common.registry import Prompt, RegistryError

log = logging.getLogger("validators")

ALIAS = "agent-cheap"
_SPLIT = "\n<idea>\n"


class PlanReply(ContractModel):
    queries: list[str]
    sites: list[str]


class SearchPlanner:
    def __init__(self, prompt: Prompt, llm: LLMClient, timeout_s: float) -> None:
        if prompt.body.count(_SPLIT) != 1 or "{{idea}}" not in prompt.body:
            raise RegistryError(f"{prompt.id}: needs an <idea> block")
        self.prompt = prompt
        self.llm = llm
        self._timeout_s = timeout_s

    async def plan(self, idea: IdeaInput, run_id: str) -> SearchPlan:
        """An empty plan when the model gave no usable answer: the caller has its own words."""
        system, user = self.prompt.body.split(_SPLIT)
        text = html.escape(f"{idea.title}\n{idea.text}", quote=False)
        messages = [
            ChatMessage(role="system", content=system.strip()),
            ChatMessage(role="user", content=(_SPLIT + user).replace("{{idea}}", text).strip()),
        ]
        try:
            async with asyncio.timeout(self._timeout_s):
                result = await self.llm.chat(
                    ALIAS,
                    messages,
                    PlanReply,
                    agent="validators",
                    run_id=run_id,
                    max_tokens=200,
                    prompt_version=self.prompt.id,
                )
            assert result.data is not None  # chat() raises when the schema is not met
        except (LLMError, TimeoutError, ValueError) as exc:
            log.warning("no search plan: %s", type(exc).__name__)
            return SearchPlan()
        # plain words only, and short: they end up in a source's query string
        queries = [" ".join(q.split()[:4])[:80] for q in result.data.queries]
        sites = [s.strip()[:40] for s in result.data.sites]
        return SearchPlan(
            queries=list(dict.fromkeys(q for q in queries if re.search(r"\w", q)))[:2],
            sites=list(dict.fromkeys(s for s in sites if s))[:3],
        )
