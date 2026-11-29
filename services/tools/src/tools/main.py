"""M5 contracts for A1. External execution starts in A2."""

from common.contracts.tools import FetchRequest, FetchResponse, LlmChatRequest, LlmChatResponse
from common.service import ApiError, create_app

app = create_app("tools")


@app.post("/fetch")
async def fetch(_request: FetchRequest) -> FetchResponse:
    raise ApiError(501, "A1_STUB", "External fetching starts in A2")


@app.post("/llm/chat")
async def chat(_request: LlmChatRequest) -> LlmChatResponse:
    raise ApiError(501, "A1_STUB", "Model routing starts in A2")
