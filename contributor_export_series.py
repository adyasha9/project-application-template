"""Chart-ready views of a contributor report, shared by the PNG and HTML renderers."""

MONTHLY_FIELDS = ('active_contributors', 'distinct_issues_touched', 'comments',
                  'triage_events', 'issues_reported')


def _next_month(month):
    year, number = map(int, month.split('-'))
    year, number = (year + 1, 1) if number == 12 else (year, number + 1)
    return f'{year:04d}-{number:02d}'


def month_series(monthly):
    """Continuous first-to-last month rows; unobserved months carry None, never zero.

    The report lists observed months only, and an absent month is not evidence of
    inactivity, so charts draw gaps there instead of a fabricated zero.
    """
    if not monthly:
        return []
    months = sorted(monthly)
    rows, month = [], months[0]
    while month <= months[-1]:
        observed = monthly.get(month)
        rows.append({'month': month, **{key: observed[key] if observed else None for key in MONTHLY_FIELDS}})
        month = _next_month(month)
    return rows
