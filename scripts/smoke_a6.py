"""Verify A6 typed endpoints with current M3 Peers and real KB citations."""

import asyncio
import json
from types import SimpleNamespace

import httpx

from analyst.main import build_app as build_analyst
from common.contracts.analyst import (
    GapsResponse,
    NicheListResponse,
    NicheMatchRequest,
    NicheSeriesResponse,
)
from common.contracts.core import Compute, Goal, StudentProfile
from common.contracts.kb import EvidenceResponse
from kb.main import build_app as build_kb
from orchestrator.services.discover import niches as discover_niches
from orchestrator.services.downstream import Peers
from orchestrator.services.state_machine import DiscoverStep
from orchestrator.settings import OrchestratorSettings


async def main() -> None:
    analyst = httpx.ASGITransport(build_analyst())
    kb = build_kb()
    knowledge = httpx.ASGITransport(kb)

    async def forward(request: httpx.Request) -> httpx.Response:
        target = analyst if request.url.host == "analyst" else knowledge
        return await target.handle_async_request(request)

    peers = Peers(
        OrchestratorSettings(analyst_url="http://analyst", kb_url="http://kb"),
        httpx.MockTransport(forward),
    )
    try:
        async with kb.router.lifespan_context(kb):
            listing = await peers.request(
                "analyst", "GET", "/niches", response_model=NicheListResponse
            )
            gaps = await peers.request("analyst", "GET", "/gaps", response_model=GapsResponse)
            assert listing.niches and gaps.gaps
            gap = max(gaps.gaps, key=lambda item: (item.score, item.gap_id))
            niche = next(item for item in listing.niches if item.niche_id == gap.niche_id)
            profile = StudentProfile(
                user_id="a6_smoke", skills=niche.name.split(" / "), hours_per_week=8,
                weeks_available=8,
                team_size=2, compute=Compute.LAPTOP, goal=Goal.COURSE_PROJECT, interests=[],
            )  # fmt: skip
            matched = await peers.request(
                "analyst", "POST", "/niches/match", body=NicheMatchRequest(profile=profile),
                response_model=NicheListResponse,
            )  # fmt: skip
            assert niche.niche_id in {item.niche_id for item in matched.niches}
            series = await peers.request(
                "analyst", "GET", f"/niches/{niche.niche_id}/series",
                response_model=NicheSeriesResponse,
            )  # fmt: skip
            assert len(series.series) == 12
            scoped = await peers.request(
                "analyst", "GET", f"/gaps?niche_id={niche.niche_id}", response_model=GapsResponse,
            )  # fmt: skip
            assert gap in scoped.gaps
            ids = sorted({evidence_id for item in gaps.gaps for evidence_id in item.evidence_ids})
            evidence = await peers.request(
                "kb", "POST", "/evidence", body={"ids": ids}, response_model=EvidenceResponse,
            )  # fmt: skip
            assert not evidence.missing and {row.evidence_id for row in evidence.items} == set(ids)
            empty = await peers.request(
                "analyst", "POST", "/niches/match",
                body=NicheMatchRequest(profile=profile, niche_wish="zzunknownzz"),
                response_model=NicheListResponse,
            )  # fmt: skip
            assert not empty.niches

            async def call(peer, path, *, method="POST", body=None, response_model, **_):
                return await peers.request(
                    peer, method, path, body=body, response_model=response_model
                )

            context = SimpleNamespace(
                cp=SimpleNamespace(profile=profile, niche_wish=None),
                call=call,
                decision=lambda *_: None,
            )
            assert await discover_niches(context) == DiscoverStep.IDEATE
            assert context.cp.gaps
            context.cp.niche_wish = "zzunknownzz"
            assert await discover_niches(context) == DiscoverStep.RESULT
            assert context.cp.note == "No ideas: no matching niche"
            qualifying_niches = {item.niche_id for item in gaps.gaps}
            for candidate in listing.niches:
                if candidate.niche_id in qualifying_niches:
                    continue
                terms = candidate.name.split(" / ")
                context.cp.profile = profile.model_copy(update={"skills": terms})
                context.cp.niche_wish = " ".join(terms)
                step = await discover_niches(context)
                if (
                    step == DiscoverStep.RESULT
                    and context.cp.note == "No ideas: no gap with usable evidence"
                ):
                    break
            else:
                raise AssertionError("Expected a matching niche without qualified evidence")
            print(
                json.dumps(
                    {
                        "niches": len(listing.niches),
                        "gaps": len(gaps.gaps),
                        "niches_with_gaps": len({g.niche_id for g in gaps.gaps}),
                        "resolved_citations": len(ids),
                        "discover": ["ideate", "result: no matching niche", context.cp.note],
                        "example_niche": niche.model_dump(),
                        "example_match": next(
                            item.model_dump()
                            for item in matched.niches
                            if item.niche_id == niche.niche_id
                        ),
                        "example_series": series.model_dump(),
                        "example_gap": gap.model_dump(),
                        "example_citations": [
                            {"id": item.evidence_id, "source": item.source, "url": item.url}
                            for item in evidence.items
                            if item.evidence_id in gap.evidence_ids
                        ],
                    },
                    sort_keys=True,
                )
            )
    finally:
        await peers.aclose()


if __name__ == "__main__":
    asyncio.run(main())
