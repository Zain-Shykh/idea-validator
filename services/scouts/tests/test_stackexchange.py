"""Z13: the Stack Exchange connector reads only listed sites and keeps the question link."""

from datetime import UTC, datetime
from pathlib import Path

import yaml

from scouts.connectors import Provenance, ScoutPolicy, make_plan, normalise
from tools.policy import Sources

ROOT = Path(__file__).parents[3]
CONFIG = yaml.safe_load((ROOT / "config/sources.yaml").read_text())
POLICY = ScoutPolicy.model_validate(CONFIG["scouts"])


def test_plan_uses_listed_sites_only_and_passes_the_source_policy() -> None:
    sites = ["academia", "evil.example", "cooking"]
    pages = make_plan("stackexchange", ["lost property"], POLICY, sites=sites)
    assert {page.series.split(":")[0] for page in pages} == {"academia", "cooking"}
    policy = Sources.model_validate(CONFIG)
    for page in pages:
        policy.check("stackexchange", page.url)


def test_prompt_offers_the_configured_sites() -> None:
    prompt = (ROOT / "prompts/search_plan@v1.md").read_text()
    assert " ".join(POLICY.stackexchange_sites) in prompt


def test_question_becomes_a_record_without_its_author() -> None:
    page = make_plan("stackexchange", ["lost property"], POLICY, sites=["academia"])[0]
    item = {
        "item_type": "question", "question_id": 12, "title": "Losing notes", "body": "Help",
        "creation_date": 1700000000, "owner": {"display_name": "someone"},
    }  # fmt: skip
    provenance = Provenance(datetime.now(UTC), None, 0)
    record = normalise(page, item, provenance)
    assert record is not None
    assert record.url == "https://academia.stackexchange.com/q/12"
    assert record.external_id == "academia:12"
    assert "someone" not in record.model_dump_json()
    assert normalise(page, item | {"item_type": "answer"}, provenance) is None


def test_complaints_only_skips_product_searches() -> None:
    hn = make_plan("hackernews", ["lost property"], POLICY, complaints_only=True)
    github = make_plan("github", ["lost property"], POLICY, complaints_only=True)
    assert {page.series.split(":")[0] for page in hn} == {"ask_hn"}
    assert {page.kind for page in github} == {"issue"}
