"""The harness's M2 calls against the real Profile service and its database. Needs
``PROFILE_TEST_DATABASE_URL`` (a database ending in ``_test``; it is migrated, not dropped)."""

import os

import httpx
import pytest

import labelled
import run_eval
from common import context
from common.contracts.core import Budget, Workflow
from common.contracts.profile import Idea, IdeaCreate, RunCreate, RunRecord
from common.http import ServiceClient
from profile_service.main import build_app
from profile_service.migrate import upgrade
from profile_service.settings import ProfileSettings

URL = os.environ.get("PROFILE_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not URL, reason="PROFILE_TEST_DATABASE_URL is not set"),
]


async def test_a_new_eval_user_can_store_an_idea_and_a_run() -> None:
    assert URL and URL.rsplit("/", 1)[-1].endswith("_test")
    upgrade(URL)
    app = build_app(ProfileSettings(database_url=URL, demo_mode=False))
    client = ServiceClient("http://profile", transport=httpx.ASGITransport(app), retries=0)
    harness = run_eval.Harness(client, client, client, tag=f"it{os.getpid()}_{os.urandom(4).hex()}")
    idea = labelled.load_ideas()[0]
    token = context.user_id_var.set(None)
    try:
        user = await harness._new_user(idea)
        stored: Idea = await client.post(
            "/internal/ideas",
            IdeaCreate(user_id=user, title=idea.title, text=idea.text, source="own"),
            response_model=Idea,
            idempotency_key=user,
        )
        # what M3 does first: M2 refuses a run of a user without a profile
        run: RunRecord = await client.post(
            "/internal/runs",
            RunCreate(
                run_id=f"run_{user}",
                user_id=user,
                workflow=Workflow.VALIDATE,
                profile_version=1,
                budget=Budget(max_tokens=1, max_cost_usd=0, max_pages=0, max_steps=1),
            ),
            response_model=RunRecord,
        )
    finally:
        context.user_id_var.reset(token)
        await client.aclose()
    assert stored.user_id == user and stored.versions and run.user_id == user
