"""Static PNG briefing (matplotlib); calculations belong in contributor_metrics.py."""
from datetime import datetime
import io
import math
import textwrap

from contributor_export_series import month_series

INK, MUTED, BLUE, TEAL = '#1d3047', '#62748a', '#2479c4', '#2f8f7a'
LIGHT, LINE = '#c8deef', '#e6edf4'
RESPONSE_BUCKETS = (
    ('recorded_within_target', 'Within target', '#4d9980'),
    ('recorded_after_target', 'After target', '#c4a464'),
    ('no_recorded_response_mature', 'No response recorded¹', '#ae7d84'),
    ('still_in_observation', 'Still observing²', '#b2bdcb'),
)


def short_date(value, fallback='Unavailable'):
    if not value:
        return fallback
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).strftime('%d %b %Y')
    except (ValueError, TypeError):
        return 'Unavailable'


def duration(hours):
    if hours is None:
        return 'Unavailable'
    if hours >= 48:
        return f'{hours / 24:,.1f} days'
    return f'{hours:,.1f} hours'


def share(count, total):
    return f'{count / total:.1%}' if total else 'n/a'


def rolling_mean(values, window=3):
    """Trailing mean over observed values; None where the window has no observations."""
    result = []
    for index in range(len(values)):
        observed = [v for v in values[max(0, index - window + 1):index + 1] if v is not None]
        result.append(sum(observed) / len(observed) if observed else None)
    return result


class _Canvas:
    """Figure-coordinate text, card and axes helpers shared by every panel."""

    def __init__(self, figure, ticker):
        self.figure = figure
        self.ticker = ticker

    def text(self, x, y, content, size=10, color=INK, weight='normal', **options):
        return self.figure.text(x, y, content, fontsize=size, color=color, weight=weight,
                                fontfamily='DejaVu Sans', **options)

    def box(self, x, y, width, height, color='white', border='#e0e8f1'):
        from matplotlib.patches import FancyBboxPatch
        self.figure.add_artist(FancyBboxPatch(
            (x, y), width, height, boxstyle='round,pad=0.006,rounding_size=0.012',
            transform=self.figure.transFigure, linewidth=.8, edgecolor=border,
            facecolor=color, zorder=-1))

    def axes(self, rect, orientation='y'):
        axis = self.figure.add_axes(rect)
        axis.set_facecolor('white')
        for spine in axis.spines.values():
            spine.set_visible(False)
        axis.tick_params(axis='both', length=0, labelsize=9, colors=MUTED, pad=7)
        axis.set_axisbelow(True)
        axis.grid(axis=orientation, color=LINE, linewidth=.8)
        numeric = axis.yaxis if orientation == 'y' else axis.xaxis
        numeric.set_major_locator(self.ticker.MaxNLocator(integer=True, nbins=4))
        numeric.set_major_formatter(self.ticker.FuncFormatter(lambda n, _: f'{n:,.0f}'))
        return axis

    def panel_heading(self, x, y, number, eyebrow, title, subtitle):
        self.text(x, y, f'{number}  /  {eyebrow}', 9, MUTED, 'bold')
        self.text(x, y - .025, title, 14, INK, 'bold')
        self.text(x, y - .045, subtitle, 9, MUTED)

    def card(self, x, label, value, note, primary=False):
        self.box(x, .79, .215, .105, '#1767ae' if primary else 'white', '#1767ae' if primary else '#e0e8f1')
        color, secondary = ('white', '#daebfa') if primary else (INK, MUTED)
        self.text(x + .014, .872, label.upper(), 8.5, secondary, 'bold')
        self.text(x + .014, .826, value, 27, color, 'bold')
        self.text(x + .014, .801, note, 8.2, secondary)

    @staticmethod
    def empty(axis, message):
        axis.set_xticks([])
        axis.set_yticks([])
        axis.text(.5, .5, message, transform=axis.transAxes, ha='center', color=MUTED)


def _header(c, report):
    scope, team = report['scope'], report['team']
    response = team['recorded_external_response']
    backlog = team['health']['quiet_open_backlog']
    c.text(.045, .961, 'CONTRIBUTOR INTELLIGENCE', 9, BLUE, 'bold')
    c.text(.045, .924, 'Participation, response & backlog health', 25, INK, 'bold')
    c.text(.045, .910, f"ACTIVITY  {short_date(scope['since_inclusive'], 'Earliest recorded')} – "
                       f"{short_date(scope['until_inclusive'])}  ·  UTC", 9, MUTED)
    c.text(.955, .959, f"SNAPSHOT  {short_date(scope['snapshot_reference'])}", 9, MUTED, ha='right')
    c.text(.955, .940, bot_note(scope), 9, MUTED, ha='right')
    c.card(.045, 'Contributors represented', f"{team['contributors']:,}", 'Activity participants + current owners', True)
    c.card(.280, 'Median first response', duration(response['median_hours']),
           f"{response['samples']:,} observed external responses")
    c.card(.515, '90th-percentile response', duration(response['p90_hours']),
           '90% of observed times fall at or below this')
    c.card(.750, 'Quiet + no current owner', f"{backlog['without_current_owner']:,}",
           f"Of {backlog['issues']:,} quiet open issues · snapshot")


def bot_note(scope):
    return 'Recognized bots included' if scope['include_bots'] else 'Recognized bots excluded'


def _participation(c, report):
    """Line graph: monthly contributors and issues touched with a 3-month trend."""
    c.box(.045, .445, .44, .305)
    c.panel_heading(.061, .726, '01', 'PARTICIPATION OVER TIME', 'Is participation growing or shrinking?',
                    'Monthly distinct contributors and issues touched · bold line = 3-month average')
    axis = c.axes([.085, .522, .375, .128])
    series = month_series(report['monthly'])
    if not series:
        c.empty(axis, 'No eligible recorded activity')
    else:
        positions = range(len(series))
        nan = float('nan')
        top = 1
        endpoints = []
        for key, label, color in (('active_contributors', 'Active contributors', BLUE),
                                  ('distinct_issues_touched', 'Issues touched', TEAL)):
            raw = [row[key] for row in series]
            trend = rolling_mean(raw)
            top = max(top, max(v for v in raw if v is not None))
            axis.plot(positions, [nan if v is None else v for v in raw], color=color,
                      linewidth=1, alpha=.35, marker='o', markersize=2.2, zorder=3)
            axis.plot(positions, [nan if v is None else v for v in trend], color=color,
                      linewidth=2.2, label=label, zorder=4)
            last = next(i for i in reversed(positions) if trend[i] is not None)
            endpoints.append((trend[last], last, color))
        # Direct-label each line's latest 3-month average, nudged apart when they collide.
        endpoints.sort()
        for rank, (value, last, color) in enumerate(endpoints):
            gap = endpoints[1][0] - endpoints[0][0] if len(endpoints) == 2 else top
            nudge = (rank * 2 - 1) * 5 if gap < top * .08 else 0
            axis.annotate(f'{value:,.0f}', (last, value), xytext=(6, nudge),
                          textcoords='offset points', va='center', fontsize=8.5,
                          color=color, weight='bold')
        januaries = [i for i, row in enumerate(series) if row['month'].endswith('-01')]
        if len(januaries) >= 3:
            ticks = januaries[::max(1, math.ceil(len(januaries) / 8))]
        else:
            ticks = list(positions)[::max(1, math.ceil(len(series) / 8))]
        axis.set_xticks(ticks, [datetime.strptime(series[i]['month'], '%Y-%m').strftime('%b %y') for i in ticks])
        axis.set_xlim(-.5, len(series) - .5 + max(1, len(series) * .06))
        axis.set_ylim(0, top * 1.12)
        axis.legend(loc='upper left', frameon=False, fontsize=8.5, ncol=2, labelcolor=MUTED,
                    bbox_to_anchor=(0, 1.2), handlelength=1.6)
    c.text(.061, .461, 'Faint line = monthly value. Gaps = no recorded activity, not proof of inactivity. '
                       'Boundary months may be partial.', 8.2, MUTED)


def _ownership(c, report):
    scope = report['scope']
    c.box(.515, .445, .44, .305)
    label = ('Selected contributor' if report.get('contributor_filter')
             else 'Up to 10 contributors with the most open assignments')
    c.panel_heading(.531, .726, '02', 'CURRENT OWNERSHIP', 'Where is open work concentrated?', label)
    axis = c.axes([.635, .505, .295, .145], 'x')
    owners = top_owners(report['contributors'])
    if owners:
        total = [p['snapshot_ownership']['open_issues'] for p in owners]
        old = [p['snapshot_ownership']['old_open_issues'] for p in owners]
        newer = [n - aged for n, aged in zip(total, old)]
        axis.barh(range(len(owners)), newer, color=LIGHT, height=.58, zorder=3)
        axis.barh(range(len(owners)), old, left=newer, color=BLUE, height=.58, zorder=3)
        axis.set_yticks(range(len(owners)),
                        [textwrap.shorten(p['login'], width=21, placeholder='…') for p in owners])
        axis.invert_yaxis()
        axis.set_xlim(0, max(total) * 1.17)
        for index, count in enumerate(total):
            axis.text(count + max(total) * .025, index, f'{count:,}', va='center',
                      fontsize=9, color=INK, weight='bold')
    else:
        c.empty(axis, 'No eligible current open assignments')
    c.text(.531, .477, '■', 10, BLUE)
    c.text(.543, .477, f"Issue age {scope['stale_days']}+ days", 8.5, MUTED)
    c.text(.705, .477, '■', 10, LIGHT)
    c.text(.717, .477, 'Younger or age unavailable', 8.5, MUTED)
    c.text(.531, .461, 'Assignments are not fixes completed or time spent working.', 8.5, MUTED)


def top_owners(contributors, limit=10):
    return sorted((p for p in contributors if p['snapshot_ownership']['open_issues']),
                  key=lambda p: (-p['snapshot_ownership']['open_issues'], p['login']))[:limit]


def _response(c, report):
    target = report['team']['health']['response_target']
    c.box(.045, .105, .44, .305)
    c.panel_heading(.061, .386, '03', 'OBSERVED RESPONSE COVERAGE',
                    f"A {target['target_hours']:g}-hour response review target",
                    f"Cohort: {target['cohort']:,} issues created in the activity period")
    axis = c.axes([.218, .178, .235, .130], 'x')
    values = [target[key] for key, _, _ in RESPONSE_BUCKETS]
    axis.barh(range(4), values, color=[color for _, _, color in RESPONSE_BUCKETS], height=.55, zorder=3)
    axis.set_yticks(range(4), [label for _, label, _ in RESPONSE_BUCKETS])
    axis.invert_yaxis()
    axis.set_xlim(0, max(1, max(values)) * 1.60)
    for index, value in enumerate(values):
        axis.text(value + max(1, max(values)) * .025, index, f"{value:,}  ({share(value, target['cohort'])})",
                  va='center', fontsize=8.5, color=INK)
    c.text(.061, .138, '¹ Full target interval elapsed; incomplete history may hide a response.', 8, MUTED)
    c.text(.061, .121, '² Not yet observed for a full target interval. A target is not an SLA.', 8, MUTED)


def _quiet_backlog(c, report):
    backlog = report['team']['health']['quiet_open_backlog']
    c.box(.515, .105, .44, .305)
    c.panel_heading(.531, .386, '04', 'QUIET OPEN BACKLOG', 'Which quiet issues have no owner?',
                    f"No recorded eligible participation for {backlog['threshold_days']}+ days · snapshot")
    axis = c.figure.add_axes([.537, .162, .140, .153])
    unowned = backlog['without_current_owner']
    owned = backlog['issues'] - unowned
    if backlog['issues']:
        axis.pie([unowned, owned], colors=[BLUE, LIGHT], startangle=90, counterclock=False,
                 wedgeprops={'width': .22, 'edgecolor': 'white', 'linewidth': 2})
    else:
        axis.pie([1], colors=[LINE], wedgeprops={'width': .22, 'edgecolor': 'white'})
    axis.text(0, .08, f"{backlog['issues']:,}", ha='center', va='center', fontsize=28, weight='bold', color=INK)
    axis.text(0, -.27, 'quiet issues', ha='center', fontsize=9, color=MUTED)
    axis.set_aspect('equal')
    for y, label, count, color in ((.287, 'No current owner', unowned, BLUE),
                                   (.215, 'Has a current owner', owned, LIGHT)):
        c.text(.705, y, '■', 11, color)
        c.text(.721, y, label, 10, MUTED)
        c.text(.721, y - .027, f"{count:,}  ·  {share(count, backlog['issues'])}", 19, INK, 'bold')
    c.text(.531, .138, 'Quiet time falls back to issue creation if no participation is recorded.', 8, MUTED)
    c.text(.531, .121, f"Missing activity reference: {backlog['without_activity_reference']:,} issues.", 8, MUTED)


def _footer(c, report):
    unverified = report['data_quality']['issues_without_confirmed_timeline']
    analyzed = report['team']['issues_analyzed']
    c.text(.045, .070, f'EVIDENCE NOTE  Timeline completeness unconfirmed for {unverified:,} of {analyzed:,} issues.',
           9, MUTED, 'bold')
    c.text(.045, .051, 'Response timings exclude unobserved responses. Participation does not establish '
                       'productivity, fixes, or maintainer status.', 8.5, MUTED)
    tail = ('Contributor rows filtered; team metrics retain the full cohort.' if report.get('contributor_filter')
            else bot_note(report['scope']) + '.')
    c.text(.045, .032, 'Period charts follow the selected activity window; ownership and quiet backlog use the '
                       'snapshot. ' + tail, 8.5, MUTED)


def png_bytes(report):
    """Render a shareable briefing with explicit scope, direct counts and units."""
    try:
        from matplotlib.figure import Figure
        from matplotlib import ticker
    except ImportError as exc:
        raise RuntimeError('PNG export requires matplotlib: install requirements.txt or use --no-png.') from exc
    canvas = _Canvas(Figure(figsize=(16, 12), facecolor='#f3f6fa'), ticker)
    for panel in (_header, _participation, _ownership, _response, _quiet_backlog, _footer):
        panel(canvas, report)
    output = io.BytesIO()
    canvas.figure.savefig(output, format='png', dpi=180)
    return output.getvalue()
