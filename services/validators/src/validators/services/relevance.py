"""Which retrieved complaints are about the idea's problem (VE-4a, "no evidence, no claim").

Retrieval similarity cannot tell: unrelated text scores about as high as related text. A model only
picks numbers from the list it was given; counting and the verdict stay in code.
"""

import asyncio
import html
import logging
from collections.abc import Sequence

from common.contracts.base import ContractModel
from common.contracts.core import EvidenceItem, IdeaInput
from common.contracts.tools import ChatMessage
from common.llm import LLMClient, LLMError
from common.registry import Prompt, RegistryError

log = logging.getLogger("validators")

ALIAS = "agent-cheap"
_SPLIT = "\n<idea>\n"


class RelevanceReply(ContractModel):
    relevant: list[int]


class RelevanceJudge:
    def __init__(
        self, prompt: Prompt, llm: LLMClient, timeout_s: float, max_quote_chars: int
    ) -> None:
        marks = ("{{idea}}", "{{complaints}}")
        if prompt.body.count(_SPLIT) != 1 or any(mark not in prompt.body for mark in marks):
            raise RegistryError(f"{prompt.id}: needs an <idea> block and {{{{complaints}}}}")
        self.prompt = prompt
        self.llm = llm
        self._timeout_s = timeout_s
        self._max_quote_chars = max_quote_chars

    def messages(self, idea: IdeaInput, items: Sequence[EvidenceItem]) -> list[ChatMessage]:
        system, user = self.prompt.body.split(_SPLIT)
        complaints = "\n".join(
            f'<complaint n="{n}">\n'
            f"{html.escape(item.quote[: self._max_quote_chars], quote=False)}\n</complaint>"
            for n, item in enumerate(items, 1)
        )
        text = html.escape(f"{idea.title}\n{idea.text}", quote=False)
        # complaints first: text inside the idea cannot then stand in for the second mark
        user = (_SPLIT + user).replace("{{complaints}}", complaints).replace("{{idea}}", text)
        return [
            ChatMessage(role="system", content=system.strip()),
            ChatMessage(role="user", content=user.strip()),
        ]

    async def keep(
        self, idea: IdeaInput, items: Sequence[EvidenceItem], run_id: str
    ) -> set[str] | None:
        """Evidence ids of the relevant items; None when the model gave no usable answer."""
        if not items:
            return set()
        try:
            async with asyncio.timeout(self._timeout_s):
                result = await self.llm.chat(
                    ALIAS,
                    self.messages(idea, items),
                    RelevanceReply,
                    agent="validators",
                    run_id=run_id,
                    max_tokens=300,
                    prompt_version=self.prompt.id,
                )
            assert result.data is not None  # chat() raises when the schema is not met
        except (LLMError, TimeoutError, ValueError) as exc:
            log.warning("no relevance check: %s", type(exc).__name__)
            return None
        return {items[n - 1].evidence_id for n in result.data.relevant if 0 < n <= len(items)}
