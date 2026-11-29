"""M4 A1 endpoint for the empty scout fixture."""

from common.contracts.scouts import ScoutRequest, ScoutResponse
from common.service import create_app

app = create_app("scouts")


@app.post("/scout")
async def scout(_request: ScoutRequest) -> ScoutResponse:
    return ScoutResponse(fetched=0, ingested_card_ids=[])
