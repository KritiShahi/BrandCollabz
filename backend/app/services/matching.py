"""Ranks creators for a campaign: hard filters first, then a weighted score.

The score says how well a creator fits the brief. It is not a probability."""

import math
import re
from datetime import UTC, date, datetime

from app.schemas import (
    Campaign,
    Creator,
    ExcludedCreator,
    Match,
    MatchComponent,
    MatchResult,
    PreferenceKey,
)
from app.services.llm import LLM
from app.services.terms import dollars

# Judgement calls, not fitted to outcomes.
WEIGHTS = {
    "niche": 20, "audience": 20, "pay": 15, "format": 10, "engagement": 10,
    "value": 10, "preferences": 10, "response": 5,
}
CATEGORIES = [
    "Skincare", "Beauty", "Fashion", "Wellness", "Food", "Fitness", "Outdoors", "Travel",
    "Lifestyle", "Parenting", "Technology", "Gaming", "Finance", "Education", "Entertainment",
    "Alcohol",  # a campaign category only: no creator has it as a niche
]
FORMATS = ["Instagram reel", "Instagram story", "TikTok video", "YouTube video"]
RELATED = {
    "Skincare": {"Beauty", "Wellness", "Lifestyle"},
    "Beauty": {"Skincare", "Fashion", "Lifestyle"},
    "Fashion": {"Beauty", "Lifestyle"},
    "Wellness": {"Skincare", "Fitness", "Lifestyle"},
    "Food": {"Lifestyle", "Wellness", "Travel"},
    "Fitness": {"Wellness", "Outdoors"},
    "Outdoors": {"Fitness", "Travel", "Lifestyle"},
    "Travel": {"Outdoors", "Food", "Lifestyle"},
    "Lifestyle": {"Beauty", "Fashion", "Food", "Wellness", "Travel", "Parenting", "Entertainment"},
    "Parenting": {"Lifestyle", "Education"},
    "Technology": {"Gaming", "Education", "Finance"},
    "Gaming": {"Technology", "Entertainment"},
    "Finance": {"Education", "Technology"},
    "Education": {"Finance", "Technology", "Parenting"},
    "Entertainment": {"Gaming", "Lifestyle"},
    "Alcohol": {"Food", "Lifestyle", "Entertainment"},
}
NEUTRAL = 0.5
# Cost per 1,000 views, in dollars: full marks at or below the first, none at or above the second.
GOOD_COST, HIGH_COST = 15, 45
FAST_REPLY_HOURS = 12
COUNTRIES = {
    "us": "US", "usa": "US", "uk": "UK", "gb": "UK", "canada": "CA", "ca": "CA", "australia": "AU", "au": "AU",
    "ireland": "IE", "ie": "IE", "germany": "DE", "de": "DE",
}

# Creator vectors by model, since vectors from different models can't be compared.
_vectors: dict[tuple[str, str], list[float]] = {}


def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


def text_similarity(llm: LLM, campaign: Campaign, creators: list[Creator]) -> dict[str, float]:
    """Similarity of each bio to the brief, scaled 0-1 within this group. Empty if unavailable."""
    missing = [c for c in creators if (llm.name, c.id) not in _vectors]
    brief = f"{campaign.title}. {campaign.category} product for {campaign.audience or 'a general audience'}."
    vectors = llm.embed([brief, *[f"{c.niche}. {c.bio}" for c in missing]])
    if not vectors:
        return {}
    _vectors.update({(llm.name, c.id): v for c, v in zip(missing, vectors[1:], strict=True)})
    raw = {c.id: _cosine(vectors[0], _vectors[(llm.name, c.id)]) for c in creators}
    low, high = min(raw.values(), default=0), max(raw.values(), default=0)
    return {k: (v - low) / (high - low) if high > low else NEUTRAL for k, v in raw.items()}


def _too_young_for_alcohol(audience: str) -> bool:
    """True when the main age band ends by 24, so much of it is under 21. Wider bands
    such as 18-34 pass, because the profile doesn't say how many are under 21."""
    band = re.search(r"\b(\d{2})-(\d{2})\b", audience)
    return band is not None and int(band[1]) < 21 and int(band[2]) <= 24


def exclusion(creator: Creator, campaign: Campaign) -> str | None:
    if creator.min_rate > campaign.budget:
        return f"Minimum rate is {dollars(creator.min_rate)}, above the {dollars(campaign.budget)} budget"
    if campaign.category in creator.refused_categories:
        return f"Doesn't take {campaign.category.lower()} campaigns"
    if campaign.category == "Alcohol" and _too_young_for_alcohol(creator.audience):
        return "Audience is too young for an alcohol campaign"
    if creator.monthly_capacity is not None and (creator.current_bookings or 0) >= creator.monthly_capacity:
        return f"Fully booked, with {creator.current_bookings} of {creator.monthly_capacity} brand deals taken this month"
    if creator.available_from > campaign.deadline:
        return "Not available before the deadline"
    return None


def _niche(creator: Creator, campaign: Campaign, similarity: float | None) -> tuple[float, str]:
    if creator.niche == campaign.category:
        base, note = 1.0, f"Covers {creator.niche.lower()} directly"
    elif creator.niche in RELATED.get(campaign.category, set()):
        base, note = 0.6, f"{creator.niche} sits close to {campaign.category.lower()}"
    else:
        base, note = 0.1, f"{creator.niche} is far from {campaign.category.lower()}"
    value = base if similarity is None else 0.75 * base + 0.25 * similarity
    if creator.preferred_industries:
        wants = campaign.category in creator.preferred_industries
        value = 0.8 * value + 0.2 * wants
        note += f", and wants {campaign.category.lower()} brands" if wants else ""
    return value, note


def _words(audience: str) -> set[str]:
    text = audience.lower().replace("united states", "us").replace("united kingdom", "uk")
    return set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text))


def _audience(creator: Creator, campaign: Campaign) -> tuple[float, str, bool]:
    """Weighted average of who they are, where they live, what they like, and the campaign goal.
    A part the brief or the profile says nothing about is left out."""
    wanted, have = _words(campaign.audience), _words(creator.audience)
    note, missing = f"Reaches {creator.audience}", not wanted
    parts: list[tuple[float, float]] = []
    places = {COUNTRIES[w] for w in wanted if w in COUNTRIES} if creator.audience_countries else set()
    people = {w for w in wanted if COUNTRIES.get(w) not in places}
    if missing:
        parts.append((0.55, NEUTRAL))
        note = "The offer doesn't say who it's for"
    if people:
        parts.append((0.35, len(people & have) / len(people)))
    if places:
        share = sum(creator.audience_countries.get(p, 0.0) for p in places)
        parts.append((0.2, min(1.0, share / 0.5)))  # half the audience in the right place is enough
        note += f", with {share:.0%} in {' or '.join(sorted(places))}"
    if creator.audience_interests:
        parts.append((0.15, float(campaign.category in creator.audience_interests)))
    reach = min(1.0, max(0.0, (math.log10(creator.followers) - 4) / 1.3))
    active = min(1.0, creator.engagement_rate / 0.1)
    goal = {"awareness": reach, "sales": active}.get(campaign.objective, (reach + active) / 2)
    parts.append((0.3, goal))
    return sum(w * v for w, v in parts) / sum(w for w, _ in parts), note, missing


def _value(creator: Creator) -> tuple[float, str, bool]:
    if not creator.average_views:
        return NEUTRAL, "Views per post aren't known", True
    cost = 1000 * creator.usual_rate / creator.average_views
    points = (HIGH_COST - cost) / (HIGH_COST - GOOD_COST)
    return min(1.0, max(0.0, points)), f"About {dollars(round(cost))} per 1,000 views at their usual rate", False


def _response(creator: Creator, campaign: Campaign) -> tuple[float, str, bool]:
    """A slow reply costs more when the deadline is within two weeks."""
    hours = creator.response_hours
    if hours is None:
        return NEUTRAL, "Reply time isn't known", True
    days_left = (date.fromisoformat(campaign.deadline) - datetime.now(UTC).date()).days
    slowest = 48 if days_left <= 14 else 96
    points = (slowest - hours) / (slowest - FAST_REPLY_HOURS)
    return min(1.0, max(0.0, points)), f"Usually replies within {hours} hours", False


def _preferences(stated: set[str], campaign: Campaign) -> tuple[float, str, bool]:
    checks = {
        PreferenceKey.PERFORMANCE_PAY: campaign.allows_incentives,
        PreferenceKey.FEWER_DELIVERABLES: sum(d.count for d in campaign.deliverables) <= 1,
    }
    known = [ok for key, ok in checks.items() if key in stated]
    if not known:
        return NEUTRAL, "No stated preferences that affect this offer", True
    return sum(known) / len(known), "Based on what they told you before", False


def score(
    creator: Creator, campaign: Campaign, similarity: float | None = None, stated: set[str] = frozenset()
) -> Match:
    niche, niche_note = _niche(creator, campaign, similarity)
    audience, audience_note, no_audience = _audience(creator, campaign)
    wanted = [d.format for d in campaign.deliverables]
    makes = sum(f in creator.formats for f in wanted) / len(wanted) if wanted else NEUTRAL
    preferences, preference_note, no_preferences = _preferences(stated, campaign)
    value, value_note, no_views = _value(creator)
    response, response_note, no_response = _response(creator, campaign)
    rows = [
        ("niche", "Niche and product", niche, niche_note, False),
        ("audience", "Audience and goal", audience, audience_note, no_audience),
        ("pay", "Pay", min(1.0, campaign.budget / creator.usual_rate),
         f"Usually charges {dollars(creator.usual_rate)}", False),
        ("format", "Content format", makes,
         "Makes every format requested" if makes == 1 else "Doesn't make every format requested", not wanted),
        ("engagement", "Engagement", min(1.0, creator.engagement_rate / 0.1),
         f"{creator.engagement_rate:.1%} engagement", False),
        ("value", "Value for money", value, value_note, no_views),
        ("preferences", "Stated preferences", preferences, preference_note, no_preferences),
        ("response", "Reply speed", response, response_note, no_response),
    ]
    components = [
        MatchComponent(key=k, label=label, weight=WEIGHTS[k], points=round(WEIGHTS[k] * v), note=note, missing=m)
        for k, label, v, note, m in rows
    ]
    best = sorted((c for c in components if not c.missing), key=lambda c: -c.points / c.weight)[:2]
    return Match(
        creator=creator, score=sum(c.points for c in components), components=components,
        reason=" ".join(f"{c.note}." for c in best),
    )


def match_creators(
    llm: LLM, campaign: Campaign, creators: list[Creator], stated: dict[str, set[str]]
) -> MatchResult:
    excluded, eligible = [], []
    for c in creators:
        reason = exclusion(c, campaign)
        if reason:
            excluded.append(ExcludedCreator(creator=c, reason=reason))
        else:
            eligible.append(c)
    similarity = text_similarity(llm, campaign, eligible) if eligible else {}
    matches = [score(c, campaign, similarity.get(c.id), stated.get(c.id, set())) for c in eligible]
    return MatchResult(
        campaign=campaign, excluded=excluded, matches=sorted(matches, key=lambda m: (-m.score, m.creator.id))
    )
