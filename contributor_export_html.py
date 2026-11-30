"""Interactive HTML report (React + Recharts via pinned CDN); no calculations here.

The page is a single self-contained file: a slim, chart-ready view of the report
is embedded as JSON, and React/Recharts UMD builds load from jsDelivr. Opening
the file needs a network connection for those scripts; the CSV and PNG remain
the offline outputs.
"""
import json

from contributor_export_series import month_series

CDN = 'https://cdn.jsdelivr.net/npm'
SCRIPTS = (
    f'{CDN}/react@18.3.1/umd/react.production.min.js',
    f'{CDN}/react-dom@18.3.1/umd/react-dom.production.min.js',
    f'{CDN}/react-is@18.3.1/umd/react-is.production.min.js',
    f'{CDN}/recharts@3.10.1/umd/Recharts.js',
)
TABLE_ROWS = 25
TOP_OWNERS = 10


def _owner_rows(contributors):
    owners = sorted((p for p in contributors if p['snapshot_ownership']['open_issues']),
                    key=lambda p: (-p['snapshot_ownership']['open_issues'], p['login']))[:TOP_OWNERS]
    return [{'login': p['login'],
             'open': p['snapshot_ownership']['open_issues'],
             'old': p['snapshot_ownership']['old_open_issues'],
             'younger': p['snapshot_ownership']['open_issues'] - p['snapshot_ownership']['old_open_issues'],
             'quiet': p['health']['quiet_open_assignments']}
            for p in owners]


def _table_rows(contributors):
    ranked = sorted(contributors, key=lambda p: (-p['activity']['distinct_issues_touched'], p['login']))
    return [{'login': p['login'],
             'touched': p['activity']['distinct_issues_touched'],
             'comments': p['activity']['comments'],
             'triage': p['activity']['triage_events'],
             'reported': p['activity']['issues_reported'],
             'months': p['activity']['active_months'],
             'open': p['snapshot_ownership']['open_issues'],
             'first_responses': p['first_external_responses']['issues'],
             'response_median_hours': p['first_external_responses']['median_hours'],
             'last': p['activity']['last_recorded_activity']}
            for p in ranked[:TABLE_ROWS]]


def report_view(report):
    """The subset of the report the page renders; evidence ID lists are omitted."""
    team, health = report['team'], report['team']['health']
    return {
        'scope': report['scope'],
        'filter': report.get('contributor_filter'),
        'team': {
            'issues_analyzed': team['issues_analyzed'],
            'contributors': team['contributors'],
            'response': team['recorded_external_response'],
            'response_target': health['response_target'],
            'quiet_backlog': health['quiet_open_backlog'],
            'open_without_owner': team['open_without_current_owner'],
            'discussion_concentration': team['discussion_concentration'],
        },
        'monthly': month_series(report['monthly']),
        'owners': _owner_rows(report['contributors']),
        'table': _table_rows(report['contributors']),
        'table_total': len(report['contributors']),
        'unverified_timeline': report['data_quality']['issues_without_confirmed_timeline'],
        'interpretation': report['interpretation'],
    }


def _embedded_json(value):
    """JSON safe inside <script>: no markup-significant characters survive literally."""
    text = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':'))
    return text.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


def html_bytes(report):
    scripts = '\n'.join(f'<script src="{src}" crossorigin="anonymous"></script>' for src in SCRIPTS)
    page = (_TEMPLATE.replace('__SCRIPTS__', scripts)
            .replace('__REPORT_DATA__', _embedded_json(report_view(report))))
    return page.encode('utf-8')


_TEMPLATE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contributor Activity</title>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f7; --surface: #fcfcfb; --ink: #0b0b0b; --ink-2: #52514e; --muted: #898781;
  --grid: #e1e0d9; --axis: #c3c2b7; --ring: rgba(11,11,11,0.10);
  --s1: #2a78d6; --s2: #eb6834; --s3: #1baf7a; --s1-soft: #9ec5f4;
  --good: #0ca30c; --warning: #fab219; --serious: #ec835a; --neutral: #b4b2a9;
  --accent: #1c5cab;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #0d0d0d; --surface: #1a1a19; --ink: #f0efec; --ink-2: #c3c2b7; --muted: #898781;
    --grid: #2c2c2a; --axis: #383835; --ring: rgba(255,255,255,0.10);
    --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s1-soft: #184f95;
    --neutral: #5f5e58; --accent: #86b6ef;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0d0d0d; --surface: #1a1a19; --ink: #f0efec; --ink-2: #c3c2b7; --muted: #898781;
  --grid: #2c2c2a; --axis: #383835; --ring: rgba(255,255,255,0.10);
  --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s1-soft: #184f95;
  --neutral: #5f5e58; --accent: #86b6ef;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 28px 16px 48px; }
header { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 24px; margin-bottom: 20px; }
.eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--accent); margin: 0; }
h1 { font-size: clamp(22px, 4vw, 30px); line-height: 1.15; margin: 4px 0 6px; }
h2 { font-size: 17px; margin: 2px 0 2px; }
.meta, .sub, .note { color: var(--ink-2); margin: 0; }
.sub { font-size: 13px; }
.note { font-size: 12px; color: var(--muted); margin-top: 10px; }
.scope { text-align: right; font-size: 13px; color: var(--ink-2); }
.grid { display: grid; gap: 16px; grid-template-columns: repeat(12, minmax(0, 1fr)); align-items: start; }
.card { background: var(--surface); border: 1px solid var(--ring); border-radius: 12px; padding: 18px; min-width: 0; }
.span-3 { grid-column: span 3; } .span-4 { grid-column: span 4; } .span-6 { grid-column: span 6; }
.span-8 { grid-column: span 8; } .span-12 { grid-column: span 12; }
@media (max-width: 900px) { .span-3 { grid-column: span 6; } .span-4, .span-6, .span-8 { grid-column: span 12; } }
@media (max-width: 520px) { .span-3 { grid-column: span 12; } .scope { text-align: left; } }
.kpi .label { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-2); }
.kpi .value { font-size: 32px; font-weight: 700; margin: 6px 0 2px; }
.kpi .hint { font-size: 12px; color: var(--muted); }
.panel-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 8px; margin-bottom: 12px; }
.toggle { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--ink-2); cursor: pointer; }
.chart { width: 100%; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; color: var(--ink-2); margin: 0 0 10px; padding: 0; list-style: none; }
.legend li { display: inline-flex; align-items: center; gap: 6px; }
.legend button { all: unset; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; border-radius: 4px; padding: 2px 4px; }
.legend button:focus-visible { outline: 2px solid var(--accent); }
.legend button[aria-pressed="false"] { opacity: .4; text-decoration: line-through; }
.swatch { width: 12px; height: 3px; border-radius: 2px; display: inline-block; }
.swatch.block { height: 12px; width: 12px; border-radius: 3px; }
.tip { background: var(--surface); border: 1px solid var(--ring); border-radius: 8px; padding: 8px 10px;
  font-size: 13px; box-shadow: 0 4px 16px rgba(0,0,0,.12); color: var(--ink); }
.tip .t { font-weight: 600; margin-bottom: 4px; }
.tip .row { display: flex; align-items: center; gap: 8px; justify-content: space-between; }
.tip .row span:last-child { font-variant-numeric: tabular-nums; font-weight: 600; }
.segbar { display: flex; gap: 2px; height: 28px; margin: 14px 0 10px; }
.seg { border-radius: 4px; min-width: 0; display: flex; align-items: center; padding-left: 6px;
  font-size: 12px; font-weight: 600; color: #fff; overflow: hidden; white-space: nowrap; }
.seg.dark-text { color: #0b0b0b; }
.seglist { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; font-size: 13px; }
.seglist li { display: flex; align-items: center; gap: 8px; }
.seglist .n { margin-left: auto; font-variant-numeric: tabular-nums; font-weight: 600; }
.seglist .pct { color: var(--muted); font-variant-numeric: tabular-nums; width: 52px; text-align: right; }
.hero { font-size: 52px; font-weight: 700; line-height: 1; margin: 12px 0 4px; }
.thinbar { display: flex; gap: 2px; height: 8px; margin: 14px 0 12px; }
.thinbar span { border-radius: 4px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { padding: 8px 10px; text-align: right; border-bottom: 1px solid var(--grid); white-space: nowrap; }
th:first-child, td:first-child { text-align: left; }
th button { all: unset; cursor: pointer; font-weight: 600; color: var(--ink-2); }
th button:focus-visible { outline: 2px solid var(--accent); border-radius: 3px; }
th[aria-sort="descending"] button, th[aria-sort="ascending"] button { color: var(--ink); }
.empty { color: var(--muted); padding: 40px 0; text-align: center; }
.notes { margin: 0; padding-left: 18px; color: var(--ink-2); font-size: 13px; columns: 2 320px; column-gap: 32px; }
.notes li { margin-bottom: 6px; break-inside: avoid; }
#fallback { display: none; }
</style>
</head>
<body>
<main>
  <noscript><p>This report needs JavaScript. The same metrics are in the CSV and PNG exports.</p></noscript>
  <p id="fallback" class="card">Charts could not load: the React/Recharts scripts are fetched from cdn.jsdelivr.net, so this page needs a network connection. The same metrics are in the CSV and PNG exports written beside this file.</p>
  <div id="root"></div>
</main>
<script type="application/json" id="report-data">__REPORT_DATA__</script>
__SCRIPTS__
<script>
(function () {
  'use strict';
  if (!window.React || !window.ReactDOM || !window.Recharts) {
    document.getElementById('fallback').style.display = 'block';
    return;
  }
  var h = React.createElement, useState = React.useState, useEffect = React.useEffect, useMemo = React.useMemo;
  var R = Recharts;
  var data = JSON.parse(document.getElementById('report-data').textContent);
  var num = new Intl.NumberFormat();
  var pctFmt = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 1 });

  function fmt(n) { return n == null ? '—' : num.format(n); }
  function pct(n, d) { return d ? pctFmt.format(n / d) : 'n/a'; }
  function duration(hours) {
    if (hours == null) return 'Unavailable';
    return hours >= 48 ? (hours / 24).toFixed(1) + ' days' : hours.toFixed(1) + ' hours';
  }
  function shortDate(iso, fallback) {
    if (!iso) return fallback || 'Unavailable';
    var d = new Date(iso);
    return isNaN(d) ? 'Unavailable' : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  }
  function monthLabel(m) {
    var p = m.split('-');
    return new Date(Date.UTC(+p[0], +p[1] - 1, 1)).toLocaleDateString(undefined, { month: 'short', year: '2-digit', timeZone: 'UTC' });
  }
  function rolling(rows, key, w) {
    return rows.map(function (_, i) {
      var vals = rows.slice(Math.max(0, i - w + 1), i + 1).map(function (r) { return r[key]; })
        .filter(function (v) { return v != null; });
      return vals.length ? Math.round(vals.reduce(function (a, b) { return a + b; }, 0) / vals.length * 10) / 10 : null;
    });
  }

  // Recharts takes concrete colors; read the CSS tokens and re-read on theme change.
  var TOKENS = ['surface', 'ink', 'ink-2', 'muted', 'grid', 'axis', 's1', 's2', 's3', 's1-soft',
    'good', 'warning', 'serious', 'neutral', 'accent'];
  function readTheme() {
    var cs = getComputedStyle(document.documentElement), t = {};
    TOKENS.forEach(function (k) { t[k] = cs.getPropertyValue('--' + k).trim(); });
    return t;
  }
  function useTheme() {
    var s = useState(readTheme), theme = s[0], set = s[1];
    useEffect(function () {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var update = function () { set(readTheme()); };
      mq.addEventListener('change', update);
      var mo = new MutationObserver(update);
      mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
      return function () { mq.removeEventListener('change', update); mo.disconnect(); };
    }, []);
    return theme;
  }

  function Tip(props) {
    if (!props.active || !props.payload || !props.payload.length) return null;
    var row = props.payload[0].payload;
    return h('div', { className: 'tip' },
      h('div', { className: 't' }, props.title ? props.title(row) : props.label),
      props.payload.map(function (p) {
        return h('div', { className: 'row', key: p.dataKey },
          h('span', null, h('span', { className: 'swatch', style: { background: p.color, marginRight: 6 } }), p.name),
          h('span', null, p.value == null ? 'no recorded activity' : fmt(p.value)));
      }),
      props.extra ? props.extra(row) : null);
  }

  function Legend(props) {
    return h('ul', { className: 'legend' }, props.items.map(function (it) {
      return h('li', { key: it.key }, h('button', {
        type: 'button', 'aria-pressed': String(!props.hidden[it.key]),
        onClick: function () { props.onToggle(it.key); }
      }, h('span', { className: 'swatch' + (it.block ? ' block' : ''), style: { background: it.color } }), it.label));
    }));
  }

  function axisProps(theme) {
    return { stroke: theme.axis, tick: { fill: theme.muted, fontSize: 12 }, tickLine: false };
  }

  function TrendChart(props) {
    var theme = props.theme, rows = data.monthly;
    var s1 = useState({}), hidden = s1[0], setHidden = s1[1];
    var s2 = useState(true), smooth = s2[0], setSmooth = s2[1];
    var chartRows = useMemo(function () {
      if (!smooth) return rows;
      var cols = {};
      props.series.forEach(function (s) { cols[s.key] = rolling(rows, s.key, 3); });
      return rows.map(function (r, i) {
        var out = { month: r.month };
        props.series.forEach(function (s) { out[s.key] = cols[s.key][i]; });
        return out;
      });
    }, [smooth, rows]);
    var items = props.series.map(function (s) { return { key: s.key, label: s.label, color: theme[s.color] }; });
    var body;
    if (!rows.length) {
      body = h('div', { className: 'empty' }, 'No eligible recorded activity');
    } else {
      body = h('div', { className: 'chart', style: { height: 300 } },
        h(R.ResponsiveContainer, { width: '100%', height: '100%' },
          h(R.LineChart, { data: chartRows, margin: { top: 8, right: 12, bottom: 0, left: 0 } },
            h(R.CartesianGrid, { stroke: theme.grid, vertical: false }),
            h(R.XAxis, Object.assign({ dataKey: 'month', tickFormatter: monthLabel, minTickGap: 28 }, axisProps(theme))),
            h(R.YAxis, Object.assign({ width: 48, allowDecimals: false, tickFormatter: fmt, axisLine: false }, axisProps(theme))),
            h(R.Tooltip, {
              cursor: { stroke: theme.axis, strokeWidth: 1 },
              content: h(Tip, { title: function (r) { return monthLabel(r.month) + (smooth ? ' · 3-month avg' : ''); } })
            }),
            props.series.map(function (s) {
              return h(R.Line, {
                key: s.key, type: 'monotone', dataKey: s.key, name: s.label, stroke: theme[s.color],
                strokeWidth: 2, dot: false, activeDot: { r: 4, strokeWidth: 2, stroke: theme.surface },
                hide: !!hidden[s.key], connectNulls: false, isAnimationActive: false
              });
            }),
            rows.length > 12 ? h(R.Brush, {
              dataKey: 'month', height: 24, stroke: theme.axis, fill: theme.surface,
              travellerWidth: 8, tickFormatter: monthLabel
            }) : null)));
    }
    return h('section', { className: 'card ' + props.span, 'aria-label': props.title },
      h('div', { className: 'panel-head' },
        h('div', null,
          h('p', { className: 'eyebrow' }, props.eyebrow),
          h('h2', null, props.title),
          h('p', { className: 'sub' }, props.sub)),
        rows.length ? h('label', { className: 'toggle' },
          h('input', { type: 'checkbox', checked: smooth, onChange: function (e) { setSmooth(e.target.checked); } }),
          '3-month average') : null),
      rows.length ? h(Legend, { items: items, hidden: hidden, onToggle: function (k) {
        var next = Object.assign({}, hidden); next[k] = !next[k]; setHidden(next);
      } }) : null,
      body,
      h('p', { className: 'note' }, props.note));
  }

  function Ownership(props) {
    var theme = props.theme, rows = data.owners, stale = data.scope.stale_days;
    var items = [
      { key: 'old', label: 'Issue age ' + stale + '+ days', color: theme.s1, block: true },
      { key: 'younger', label: 'Younger or age unavailable', color: theme['s1-soft'], block: true }
    ];
    // The row total is printed once, after whichever segment ends the bar.
    function totalLabel(onOld) {
      return function (p) {
        var row = rows[p.index];
        if (!row || (onOld ? row.younger > 0 : row.younger === 0)) return null;
        return h('text', { x: p.x + p.width + 6, y: p.y + p.height / 2, dy: 4, fill: theme.ink,
          fontSize: 12, fontWeight: 600 }, fmt(row.open));
      };
    }
    var body = !rows.length ? h('div', { className: 'empty' }, 'No eligible current open assignments') :
      h('div', { className: 'chart', style: { height: 40 + rows.length * 36 } },
        h(R.ResponsiveContainer, { width: '100%', height: '100%' },
          h(R.BarChart, { data: rows, layout: 'vertical', margin: { top: 0, right: 40, bottom: 0, left: 0 }, barCategoryGap: 8 },
            h(R.CartesianGrid, { stroke: theme.grid, horizontal: false }),
            h(R.XAxis, Object.assign({ type: 'number', allowDecimals: false, tickFormatter: fmt }, axisProps(theme))),
            h(R.YAxis, Object.assign({ type: 'category', dataKey: 'login', width: 130, axisLine: false }, axisProps(theme))),
            h(R.Tooltip, {
              cursor: { fill: theme.grid, opacity: .5 },
              content: h(Tip, {
                title: function (r) { return r.login + ' · ' + fmt(r.open) + ' open'; },
                extra: function (r) { return h('div', { className: 'row' }, h('span', null, 'Quiet assignments'), h('span', null, fmt(r.quiet))); }
              })
            }),
            h(R.Bar, { dataKey: 'old', name: items[0].label, stackId: 'own', fill: theme.s1, stroke: theme.surface, strokeWidth: 1,
              maxBarSize: 24, isAnimationActive: false, label: totalLabel(true) }),
            h(R.Bar, { dataKey: 'younger', name: items[1].label, stackId: 'own', fill: theme['s1-soft'], stroke: theme.surface, strokeWidth: 1,
              radius: [0, 4, 4, 0], maxBarSize: 24, isAnimationActive: false, label: totalLabel(false) }))));
    return h('section', { className: 'card span-6', 'aria-label': 'Current ownership' },
      h('p', { className: 'eyebrow' }, '03 · Current ownership'),
      h('h2', null, 'Where is open work concentrated?'),
      h('p', { className: 'sub' }, data.filter ? 'Selected contributor' : 'Up to 10 contributors with the most open assignments · snapshot'),
      h('div', { style: { height: 10 } }),
      rows.length ? h('ul', { className: 'legend' }, items.map(function (it) {
        return h('li', { key: it.key }, h('span', { className: 'swatch block', style: { background: it.color } }), it.label);
      })) : null,
      body,
      h('p', { className: 'note' }, 'Assignments are a snapshot, not fixes completed or time spent working.'));
  }

  function SegmentList(props) {
    return h('ul', { className: 'seglist' }, props.parts.map(function (p) {
      return h('li', { key: p.key },
        h('span', { className: 'swatch block', style: { background: p.color } }),
        h('span', null, p.label),
        h('span', { className: 'n' }, fmt(p.value)),
        h('span', { className: 'pct' }, pct(p.value, props.total)));
    }));
  }

  function ResponseCoverage(props) {
    var t = data.team.response_target, theme = props.theme;
    var parts = [
      { key: 'in', label: 'Within target', value: t.recorded_within_target, color: theme.good },
      { key: 'after', label: 'After target', value: t.recorded_after_target, color: theme.warning, dark: true },
      { key: 'none', label: 'No response recorded¹', value: t.no_recorded_response_mature, color: theme.serious },
      { key: 'obs', label: 'Still observing²', value: t.still_in_observation, color: theme.neutral }
    ];
    return h('section', { className: 'card span-6', 'aria-label': 'Response coverage' },
      h('p', { className: 'eyebrow' }, '04 · Observed response coverage'),
      h('h2', null, 'A ' + t.target_hours + '-hour response review target'),
      h('p', { className: 'sub' }, 'Cohort: ' + fmt(t.cohort) + ' issues created in the activity period'),
      t.cohort ? h('div', { className: 'segbar', role: 'img',
        'aria-label': parts.map(function (p) { return p.label + ' ' + fmt(p.value) + ' (' + pct(p.value, t.cohort) + ')'; }).join(', ') },
        parts.filter(function (p) { return p.value > 0; }).map(function (p) {
          var share = p.value / t.cohort;
          return h('div', { key: p.key, className: 'seg' + (p.dark ? ' dark-text' : ''),
            title: p.label + ': ' + fmt(p.value) + ' (' + pct(p.value, t.cohort) + ')',
            style: { flex: share + ' 1 0', background: p.color } }, share >= .08 ? pct(p.value, t.cohort) : '');
        })) : h('div', { className: 'empty' }, 'No issues in the response cohort'),
      h(SegmentList, { parts: parts, total: t.cohort }),
      h('p', { className: 'note' }, '¹ Full target interval elapsed; incomplete history may hide a response. ',
        h('br'), '² Not yet observed for a full target interval. A target is not an SLA.'));
  }

  function QuietBacklog(props) {
    var b = data.team.quiet_backlog, theme = props.theme;
    var owned = b.issues - b.without_current_owner;
    var parts = [
      { key: 'un', label: 'No current owner', value: b.without_current_owner, color: theme.s1 },
      { key: 'own', label: 'Has a current owner', value: owned, color: theme['s1-soft'] }
    ];
    return h('section', { className: 'card span-4', 'aria-label': 'Quiet open backlog' },
      h('p', { className: 'eyebrow' }, '05 · Quiet open backlog'),
      h('h2', null, 'Which quiet issues have no owner?'),
      h('p', { className: 'sub' }, 'Open issues with no recorded eligible participation for ' + b.threshold_days + '+ days'),
      h('div', { className: 'hero' }, fmt(b.issues)),
      h('div', { className: 'sub' }, 'quiet open issues · snapshot'),
      b.issues ? h('div', { className: 'thinbar', role: 'img',
        'aria-label': parts.map(function (p) { return p.label + ' ' + fmt(p.value); }).join(', ') },
        parts.filter(function (p) { return p.value > 0; }).map(function (p) {
          return h('span', { key: p.key, style: { flex: (p.value / b.issues) + ' 1 0', background: p.color } });
        })) : null,
      h(SegmentList, { parts: parts, total: b.issues }),
      h('p', { className: 'note' }, 'Quiet time falls back to issue creation when no participation is recorded. Missing activity reference: ' +
        fmt(b.without_activity_reference) + ' issues.'));
  }

  var COLUMNS = [
    { key: 'login', label: 'Contributor', text: true },
    { key: 'touched', label: 'Issues touched' },
    { key: 'comments', label: 'Comments' },
    { key: 'triage', label: 'Triage events' },
    { key: 'reported', label: 'Reported' },
    { key: 'months', label: 'Active months' },
    { key: 'first_responses', label: 'First responses' },
    { key: 'response_median_hours', label: 'Median response', render: duration },
    { key: 'open', label: 'Open assigned' },
    { key: 'last', label: 'Last activity', render: function (v) { return shortDate(v, '—'); } }
  ];

  function ContributorTable() {
    var s = useState({ key: 'touched', dir: -1 }), sort = s[0], setSort = s[1];
    var rows = useMemo(function () {
      return data.table.slice().sort(function (a, b) {
        var x = a[sort.key], y = b[sort.key];
        if (x == null && y == null) return 0;
        if (x == null) return 1;
        if (y == null) return -1;
        return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
      });
    }, [sort]);
    return h('section', { className: 'card span-8', 'aria-label': 'Contributor table' },
      h('p', { className: 'eyebrow' }, '06 · Contributors'),
      h('h2', null, 'Who carries the discussion?'),
      h('p', { className: 'sub' }, 'Top ' + fmt(rows.length) + ' of ' + fmt(data.table_total) +
        ' contributors by distinct issues touched · select a column to sort'),
      h('div', { className: 'table-wrap', style: { marginTop: 12 } },
        h('table', null,
          h('thead', null, h('tr', null, COLUMNS.map(function (c) {
            var active = sort.key === c.key;
            return h('th', { key: c.key, scope: 'col', 'aria-sort': active ? (sort.dir < 0 ? 'descending' : 'ascending') : 'none' },
              h('button', { type: 'button', onClick: function () {
                setSort(active ? { key: c.key, dir: -sort.dir } : { key: c.key, dir: c.text ? 1 : -1 });
              } }, c.label + (active ? (sort.dir < 0 ? ' ↓' : ' ↑') : '')));
          }))),
          h('tbody', null, rows.map(function (r) {
            return h('tr', { key: r.login }, COLUMNS.map(function (c) {
              return h('td', { key: c.key }, c.render ? c.render(r[c.key]) : c.text ? r[c.key] : fmt(r[c.key]));
            }));
          })))),
      h('p', { className: 'note' }, 'Participation counts are not proof of fixes, effort, maintainer status or productivity.'));
  }

  function Kpi(props) {
    return h('section', { className: 'card kpi span-3' },
      h('div', { className: 'label' }, props.label),
      h('div', { className: 'value' }, props.value),
      h('div', { className: 'hint' }, props.hint));
  }

  function App() {
    var theme = useTheme(), scope = data.scope, team = data.team;
    var conc = team.discussion_concentration;
    return h(React.Fragment, null,
      h('header', null,
        h('div', null,
          h('p', { className: 'eyebrow' }, 'Contributor intelligence'),
          h('h1', null, 'Participation, response & backlog health'),
          h('p', { className: 'meta' }, 'Activity ' + shortDate(scope.since_inclusive, 'earliest recorded') + ' – ' +
            shortDate(scope.until_inclusive) + ' · UTC')),
        h('div', { className: 'scope' },
          h('div', null, 'Snapshot ' + shortDate(scope.snapshot_reference)),
          h('div', null, scope.include_bots ? 'Recognized bots included' : 'Recognized bots excluded'),
          data.filter ? h('div', null, 'Filtered to ' + data.filter) : null)),
      h('div', { className: 'grid' },
        h(Kpi, { label: 'Contributors', value: fmt(team.contributors), hint: fmt(team.issues_analyzed) + ' issues analyzed' }),
        h(Kpi, { label: 'Median first response', value: duration(team.response.median_hours), hint: fmt(team.response.samples) + ' observed external responses' }),
        h(Kpi, { label: '90th-pct response', value: duration(team.response.p90_hours), hint: '90% of observed times fall at or below' }),
        h(Kpi, { label: 'Top-3 discussion share', value: conc.top_three_share_percent == null ? 'n/a' : conc.top_three_share_percent.toFixed(1) + '%',
          hint: 'of contributor-issue discussion pairs' }),
        h(TrendChart, {
          theme: theme, span: 'span-12', eyebrow: '01 · Participation over time', title: 'Is participation growing or shrinking?',
          sub: 'Distinct people and issues with recorded activity each month', series: [
            { key: 'active_contributors', label: 'Active contributors', color: 's1' },
            { key: 'distinct_issues_touched', label: 'Issues touched', color: 's2' },
            { key: 'issues_reported', label: 'Issues reported', color: 's3' }],
          note: 'Gaps are months with no recorded activity, not proof of inactivity. Boundary months may be partial. Drag the handles below the chart to zoom.'
        }),
        h(TrendChart, {
          theme: theme, span: 'span-12', eyebrow: '02 · Activity mix', title: 'Is the work discussion or triage?',
          sub: 'Comments vs recorded triage events (labels, assignment, closing, …) per month', series: [
            { key: 'comments', label: 'Comments', color: 's1' },
            { key: 'triage_events', label: 'Triage events', color: 's2' }],
          note: 'Triage events are recorded timeline actions; their completeness is unconfirmed for ' +
            fmt(data.unverified_timeline) + ' of ' + fmt(team.issues_analyzed) + ' issues.'
        }),
        h(Ownership, { theme: theme }),
        h(ResponseCoverage, { theme: theme }),
        h(QuietBacklog, { theme: theme }),
        h(ContributorTable),
        h('section', { className: 'card span-12', 'aria-label': 'Evidence notes' },
          h('p', { className: 'eyebrow' }, 'Evidence notes'),
          h('h2', { style: { marginBottom: 10 } }, 'How to read these numbers'),
          h('ul', { className: 'notes' }, data.interpretation.map(function (t, i) { return h('li', { key: i }, t); })))));
  }

  ReactDOM.createRoot(document.getElementById('root')).render(h(App));
})();
</script>
</body>
</html>
'''
