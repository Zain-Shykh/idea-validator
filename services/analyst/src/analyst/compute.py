"""Deterministic analytics over a materialized KB read snapshot."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from hashlib import sha256

import numpy as np
from sklearn.cluster import KMeans  # type: ignore[import-untyped]
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer  # type: ignore[import-untyped]
from sklearn.metrics import silhouette_score  # type: ignore[import-untyped]
from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

from common.contracts.analyst import Gap, Niche, NicheMonth, NicheSeriesResponse
from common.injection import scan_text

SEED = 4032
GAP_GROUP_COSINE = 0.80
MAX_PRODUCT_COSINE = 0.75


@dataclass(frozen=True)
class Card:
    id: str
    name: str
    text: str
    complaint: bool
    vector: list[float]
    events: tuple[tuple[str, str, date], ...]
    summary_vector: list[float] | None = None


def months(as_of: date) -> list[str]:
    end = as_of.year * 12 + as_of.month - 1
    return [f"{i // 12:04d}-{i % 12 + 1:02d}" for i in range(end - 12, end)]


def shares(values: list[int], totals: list[int]) -> list[float]:
    """A niche's part of each month's items. Scouts read newest first, so raw counts rise for
    every niche; the share shows which niches grow faster than the collection."""
    return [v / t if t else 0.0 for v, t in zip(values, totals, strict=True)]


def trend(values: Sequence[float], size: int, upper_quartile: float) -> tuple[float, str]:
    average = float(np.mean(values))
    if sum(value > 0 for value in values) < 3 or average == 0:
        return 0.0, "flat"
    x = np.arange(len(values), dtype=float)
    x -= x.mean()
    slope = float(x @ np.asarray(values) / (x @ x) / average)
    label = (
        "rising"
        if slope > 0.05
        else "saturated"
        if size >= upper_quartile and slope <= 0.02
        else "flat"
    )
    return round(slope, 8), label


def series_for(niche_id: str, cards: list[Card], as_of: date) -> NicheSeriesResponse:
    launches: Counter[str] = Counter()
    mentions: Counter[str] = Counter()
    for card in cards:
        launched = set()
        for source, kind, published in card.events:
            month = published.strftime("%Y-%m")
            if source == "hackernews" or kind in {"issue", "question"}:
                mentions[month] += 1
            if kind in {"repo", "company"}:
                launched.add(published)
        if launched:
            launches[min(launched).strftime("%Y-%m")] += 1
    return NicheSeriesResponse(
        niche_id=niche_id,
        series=[
            NicheMonth(month=m, launches=launches[m], mentions=mentions[m]) for m in months(as_of)
        ],
    )


def terms_for(groups: list[list[Card]]) -> list[list[str]]:
    corpus = [" ".join(f"{c.name} {c.text[:600]}" for c in group) for group in groups]
    try:
        vocabulary = CountVectorizer(
            stop_words=sorted(ENGLISH_STOP_WORDS | {"https", "http", "www", "com", "github"}),
            max_features=5000,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9]{2,}\b",
        )
        counts = vocabulary.fit_transform(corpus).toarray()
    except ValueError:
        return [[] for _ in groups]
    terms = vocabulary.get_feature_names_out()
    average = float(counts.sum(axis=1).mean())
    idf = np.log1p(average / np.maximum(1, counts.sum(axis=0)))
    scores = counts / np.maximum(1, counts.sum(axis=1, keepdims=True)) * idf
    return [
        [
            str(terms[i])
            for i in sorted(range(len(terms)), key=lambda i: (-row[i], terms[i]))[:50]
            if row[i] > 0
        ]
        for row in scores
    ]


def gap_groups(niche_id: str, cards: list[Card], vectors: np.ndarray) -> list[Gap]:
    products = [i for i, card in enumerate(cards) if not card.complaint]
    if not products:
        return []
    groups: list[list[int]] = []
    for i, card in enumerate(cards):
        if not card.complaint or scan_text(card.name):
            continue
        for group in groups:
            if float(vectors[group[0]] @ vectors[i]) >= GAP_GROUP_COSINE:
                group.append(i)
                break
        else:
            groups.append([i])
    summaries = np.asarray(
        [cards[i].summary_vector or cards[i].vector for i in products], dtype=float
    )
    summaries /= np.maximum(np.linalg.norm(summaries, axis=1, keepdims=True), 1e-12)
    result = []
    for group in groups:
        similarity = max(0.0, float((vectors[group] @ summaries.T).max()))
        if similarity >= MAX_PRODUCT_COSINE:
            continue
        members = sorted(cards[i].id for i in group)
        gap_id = "gap_" + sha256("|".join(members).encode()).hexdigest()[:16]
        result.append(
            Gap(
                gap_id=gap_id,
                niche_id=niche_id,
                statement=f"Reported issue: {cards[group[0]].name}",
                evidence_ids=[f"{card_id}#c0" for card_id in members[:5]],
                score=round(len(group) * (1 - similarity), 8),
            )
        )
    return sorted(result, key=lambda item: (-item.score, item.gap_id))


def build(cards: list[Card], as_of: date) -> dict:
    cards = sorted(cards, key=lambda card: card.id)
    if not cards:
        return {"niches": {}, "coverage": {}, "as_of": as_of.isoformat()}
    with threadpool_limits(limits=1):
        vectors = np.asarray([card.vector for card in cards], dtype=np.float64)
        vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
        best_score, labels = -2.0, np.zeros(len(cards), dtype=int)
        for k in range(20, min(60, len(cards) - 1) + 1, 5):
            fitted = KMeans(n_clusters=k, random_state=SEED, n_init=3, max_iter=100)
            candidate = fitted.fit_predict(vectors)
            sample = np.random.default_rng(SEED).permutation(len(cards))[:600]
            unique = len(set(candidate[sample]))
            if not 1 < unique < len(sample):
                continue
            score = silhouette_score(vectors[sample], candidate[sample], metric="cosine")
            if score > best_score:
                best_score, labels = float(score), candidate
        groups = [np.flatnonzero(labels == label).tolist() for label in sorted(set(labels))]
        members = [[cards[i] for i in group] for group in groups]
        vocabulary = terms_for(members)
        upper = float(np.percentile([len(group) for group in groups], 75))
        output = {}
        everything = series_for("all", cards, as_of).series
        totals = [m.launches + m.mentions for m in everything]
        for group, assigned, terms in zip(groups, members, vocabulary, strict=True):
            identity = (
                "niche_" + sha256("|".join(card.id for card in assigned).encode()).hexdigest()[:16]
            )
            series = series_for(identity, assigned, as_of)
            counts = [m.launches + m.mentions for m in series.series]
            slope, label = trend(shares(counts, totals), len(group), upper)
            niche = Niche(
                niche_id=identity,
                name=" / ".join(terms[:3]) or "Unclassified products",
                size=len(group),
                trend_slope=slope,
                trend_label=label,
            )
            output[identity] = {
                "niche": niche.model_dump(),
                "terms": terms,
                "series": series.model_dump(),
                "gaps": [g.model_dump() for g in gap_groups(identity, assigned, vectors[group])],
            }
        coverage = Counter(source for card in cards for source, _, _ in card.events)
    return {"niches": output, "coverage": dict(coverage), "as_of": as_of.isoformat()}
