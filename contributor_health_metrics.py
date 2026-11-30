"""Response, assignment, discussion and snapshot backlog health.

Targets are review policies, not contractual service levels. Missing timeline
history prevents claims about true unanswered issues or first assignments.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import math

from analytics import timestamp
from contributor_common import (
    COMMENT_EVENTS, PARTICIPATION_EVENTS, bot_set, distribution, is_eligible,
    issue_identity, login, unique_events,
)


def enrich_contributor_report(issues, report, *, response_target_hours=24,
                              quiet_days=30, bot_accounts=()):
    """Return a separate report with richer metrics and role-specific evidence."""
    if (isinstance(response_target_hours, bool)
            or not isinstance(response_target_hours, (int, float))
            or not math.isfinite(response_target_hours) or response_target_hours <= 0):
        raise ValueError('response_target_hours must be positive and finite')
    if isinstance(quiet_days, bool) or not isinstance(quiet_days, int) or quiet_days < 0:
        raise ValueError('quiet_days must be a nonnegative integer')
    result = deepcopy(report)
    scope = result['scope']
    start, end = timestamp(scope['since_inclusive']), timestamp(scope['until_inclusive'])
    observed = timestamp(scope['snapshot_reference'])
    bots = bot_set(bot_accounts)

    def eligible(name):
        return is_eligible(name, include_bots=scope['include_bots'], bots=bots)

    def in_window(value):
        return value is not None and (start is None or value >= start) and (end is None or value <= end)

    profiles = defaultdict(lambda: {'first_seen': None, 'co_commenters': set(),
        'sole_external_commenter_issues': set(), 'quiet_open_assignments': set(),
        'open_age_days': [], 'triage_actions': Counter()})
    targets = {key: [] for key in ('recorded_within_target', 'recorded_after_target',
                                  'no_recorded_response_mature', 'still_in_observation')}
    assignment_delays, quiet_open, quiet_unassigned, no_activity_reference = [], [], [], []
    assignment_cohort = assignments_without_target = 0
    seen_issues = set()

    def observe(name, when):
        if eligible(name) and when is not None:
            first = profiles[name]['first_seen']
            if first is None or when < first:
                profiles[name]['first_seen'] = when

    for issue in issues:
        key = issue_identity(issue)
        if key in seen_issues:
            continue
        seen_issues.add(key)
        created, reporter = timestamp(issue.get('created')), login(issue.get('creator'))
        if created and (end is None or created <= end):
            observe(reporter, created)
        events = []
        for event in unique_events(issue.get('events', [])):
            when = timestamp(event.get('date'))
            if when is None or (created and when < created) or (observed and when > observed):
                continue
            events.append((when, login(event.get('author')), event))
        responses, assignment_dates = [], []
        commenters, external_commenters = set(), set()
        last_participation = created
        for when, actor, event in events:
            kind = event.get('type')
            if kind == 'assigned' and (end is None or when <= end):
                assignment_dates.append(when)
                assignments_without_target += not bool(event.get('assignee'))
            if kind not in PARTICIPATION_EVENTS or not eligible(actor):
                continue
            if last_participation is None or when > last_participation:
                last_participation = when
            if end is None or when <= end:
                observe(actor, when)
            if kind in COMMENT_EVENTS and created and reporter and actor != reporter and (end is None or when <= end):
                responses.append(when)
            if not in_window(when):
                continue
            if kind in COMMENT_EVENTS:
                commenters.add(actor)
                if reporter and actor != reporter:
                    external_commenters.add(actor)
            else:
                profiles[actor]['triage_actions'][kind] += 1
        for actor in commenters:
            profiles[actor]['co_commenters'].update(commenters - {actor})
        if len(external_commenters) == 1:
            profiles[next(iter(external_commenters))]['sole_external_commenter_issues'].add(key)
        if in_window(created):
            assignment_cohort += 1
            if assignment_dates:
                assignment_delays.append((min(assignment_dates) - created).total_seconds()/3600)
            if eligible(reporter):
                if responses:
                    delay = (min(responses) - created).total_seconds()/3600
                    bucket = 'recorded_within_target' if delay <= response_target_hours else 'recorded_after_target'
                elif end and (end - created).total_seconds() >= response_target_hours * 3600:
                    bucket = 'no_recorded_response_mature'
                else:
                    bucket = 'still_in_observation'
                targets[bucket].append(key)
        if issue['state'] != 'open':
            continue
        owners = {login(x) for x in issue.get('assignees', [])} - {None}
        for owner in owners:
            if eligible(owner) and created and observed and observed >= created:
                profiles[owner]['open_age_days'].append((observed-created).total_seconds()/86400)
        if last_participation is None or observed is None:
            no_activity_reference.append(key)
        elif (observed-last_participation).total_seconds()/86400 >= quiet_days:
            quiet_open.append(key)
            if not owners:
                quiet_unassigned.append(key)
            for owner in owners:
                if eligible(owner):
                    profiles[owner]['quiet_open_assignments'].add(key)
    for contributor in result['contributors']:
        profile = profiles[contributor['login']]
        first = profile['first_seen']
        contributor['health'] = {
            'first_observed_participation': first.isoformat() if first else None,
            'first_observed_in_selected_window': in_window(first) if start and first else None,
            'recorded_participation_before_window': first < start if start and first else None,
            'distinct_co_commenters': len(profile['co_commenters']),
            'sole_external_commenter_issues': len(profile['sole_external_commenter_issues']),
            'quiet_open_assignments': len(profile['quiet_open_assignments']),
            'open_assignment_age': distribution(profile['open_age_days'], 'days'),
            'triage_actions': dict(sorted(profile['triage_actions'].items())),
        }
        contributor['evidence'].update({key: sorted(profile[key]) for key in
            ('sole_external_commenter_issues', 'quiet_open_assignments')})
    result['team']['health'] = {
        'response_target': {'target_hours': response_target_hours,
            'cohort': sum(map(len, targets.values())), **{key: len(values) for key, values in targets.items()}},
        'first_observed_assignment': {'creation_cohort': assignment_cohort,
            **distribution(assignment_delays, 'hours'),
            'without_observed_assignment': assignment_cohort-len(assignment_delays),
            'observed_assignment_events_missing_target': assignments_without_target},
        'quiet_open_backlog': {'threshold_days': quiet_days, 'issues': len(quiet_open),
            'without_current_owner': len(quiet_unassigned), 'without_activity_reference': len(no_activity_reference)},
    }
    result['evidence'].update({'response_target': {key: sorted(values) for key, values in targets.items()},
        'quiet_open_issues': sorted(quiet_open), 'quiet_open_without_owner': sorted(quiet_unassigned)})
    result['interpretation'].extend([
        'Targets are observational review policies, not contractual SLA measurements.',
        'Still-in-observation issues have not had a complete target interval by the period end.',
        'First observed assignment is not necessarily the first actual assignment or work start.',
        'Quiet backlog uses snapshot-wide recorded eligible participation, falling back to creation.',
        'First observed participation is not a real join date; earlier history may be absent.',
        'Co-commenters shared a discussion; direct collaboration is not established.',
        'Sole external commenter counts apply only to collected comments in the selected window.',
    ])
    return result
