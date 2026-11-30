"""Shared contributor-analysis primitives: identities, eligibility and summaries.

Both contributor_metrics.py and contributor_health_metrics.py use these helpers,
so issue identity, login normalization, bot filtering and event deduplication
behave identically across the base and health reports.
"""
from __future__ import annotations

from collections import Counter
import json
import math
from statistics import median
from typing import Any, Iterable, Iterator
from urllib.parse import urlsplit

TRIAGE_EVENTS = frozenset({'labeled', 'unlabeled', 'assigned', 'unassigned',
                          'closed', 'reopened', 'milestoned', 'demilestoned',
                          'renamed', 'marked_as_duplicate', 'transferred'})
COMMENT_EVENTS = frozenset({'commented', 'comment'})
PARTICIPATION_EVENTS = TRIAGE_EVENTS | COMMENT_EVENTS
DEFAULT_BOTS = frozenset({'dependabot', 'github-actions'})


def login(value: Any) -> str | None:
    """Return a case-insensitive GitHub login, or None when absent/unknown."""
    if not isinstance(value, str) or not value.strip():
        return None
    name = value.strip().casefold()
    return None if name == 'unknown' else name


def issue_identity(issue: dict) -> str:
    """Canonical GitHub repository/number; missing URLs mean one imported repository."""
    url = urlsplit(issue.get('url') or '')
    parts = url.path.strip('/').split('/')
    if url.hostname == 'api.github.com' and parts[0] == 'repos':
        parts = parts[1:]
    if url.hostname in ('github.com', 'api.github.com') and len(parts) >= 2:
        return f"https://github.com/{parts[0].casefold()}/{parts[1].casefold()}/issues/{issue['number']}"
    return f"{issue.get('url') or 'import'}#{issue['number']}"


def bot_set(extra: Iterable[Any] = ()) -> frozenset[str]:
    """Default bot logins plus explicitly configured accounts."""
    return DEFAULT_BOTS | frozenset(x.strip().casefold() for x in extra if isinstance(x, str))


def is_eligible(name: str | None, *, include_bots: bool, bots: frozenset[str]) -> bool:
    """True for a named contributor that is not a recognized bot (unless bots are included)."""
    if not name:
        return False
    return include_bots or not (name.endswith('[bot]') or name in bots)


def distribution(values: Iterable[float], unit: str = 'hours') -> dict:
    """Sample count, median and nearest-rank 90th percentile, rounded to 2 places."""
    ordered = sorted(values)
    return {'samples': len(ordered),
            f'median_{unit}': round(median(ordered), 2) if ordered else None,
            f'p90_{unit}': round(ordered[math.ceil(.9 * len(ordered)) - 1], 2) if ordered else None}


def unique_events(events: Iterable[dict], quality: Counter | None = None) -> Iterator[dict]:
    """Yield events, skipping repeated IDs within one issue.

    JSON-serializable IDs need not be integers. Events without IDs are kept
    because their uniqueness cannot be established. When ``quality`` is given,
    duplicate and ID-less events are counted into it.
    """
    seen = set()
    for event in events:
        event_id = event.get('id')
        if event_id is None:
            if quality is not None:
                quality['events_without_ids'] += 1
            yield event
            continue
        token = json.dumps(event_id, sort_keys=True)
        if token in seen:
            if quality is not None:
                quality['duplicate_events_skipped'] += 1
            continue
        seen.add(token)
        yield event
