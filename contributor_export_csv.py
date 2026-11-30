"""Contributor CSV export; calculations belong in contributor_metrics.py."""
import csv
import io
import json


def csv_bytes(report):
    """UTF-8 (BOM) CSV, one row per contributor; spreadsheet formulas are neutralized."""
    fields = ['login', 'issues_reported', 'issues_commented_on', 'comments', 'issues_triaged',
        'triage_events', 'distinct_issues_touched', 'active_days', 'active_months', 'last_recorded_activity',
        'current_open_assignments', 'old_open_assignments', 'first_response_issues', 'response_samples',
        'response_median_hours', 'response_p90_hours', 'first_observed_participation',
        'first_observed_in_selected_window', 'recorded_participation_before_window',
        'distinct_co_commenters', 'sole_external_commenter_issues', 'quiet_open_assignments',
        'open_age_samples', 'open_age_median_days', 'open_age_p90_days', 'triage_actions_json',
        'snapshot_reference', 'activity_since', 'activity_until', 'include_bots', 'old_issue_threshold_days',
        'quiet_days', 'response_target_hours', 'timeline_completeness_unconfirmed_issues']
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    scope, team = report['scope'], report['team']['health']
    for person in report['contributors']:
        login = person['login']
        if login.lstrip().startswith(('=', '+', '-', '@')):
            login = "'" + login
        ownership, response, health = person['snapshot_ownership'], person['first_external_responses'], person['health']
        writer.writerow({'login': login, **person['activity'],
            'current_open_assignments': ownership['open_issues'], 'old_open_assignments': ownership['old_open_issues'],
            'first_response_issues': response['issues'], 'response_samples': response['samples'],
            'response_median_hours': response['median_hours'], 'response_p90_hours': response['p90_hours'],
            **{key: health[key] for key in ('first_observed_participation', 'first_observed_in_selected_window',
                'recorded_participation_before_window', 'distinct_co_commenters',
                'sole_external_commenter_issues', 'quiet_open_assignments')},
            'open_age_samples': health['open_assignment_age']['samples'],
            'open_age_median_days': health['open_assignment_age']['median_days'],
            'open_age_p90_days': health['open_assignment_age']['p90_days'],
            'triage_actions_json': json.dumps(health['triage_actions'], sort_keys=True),
            'snapshot_reference': scope['snapshot_reference'], 'activity_since': scope['since_inclusive'],
            'activity_until': scope['until_inclusive'], 'include_bots': scope['include_bots'],
            'old_issue_threshold_days': scope['stale_days'],
            'quiet_days': team['quiet_open_backlog']['threshold_days'],
            'response_target_hours': team['response_target']['target_hours'],
            'timeline_completeness_unconfirmed_issues': report['data_quality']['issues_without_confirmed_timeline']})
    return output.getvalue().encode('utf-8-sig')
