import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contributor_export_html import html_bytes, report_view
from contributor_export_series import month_series
from contributor_metrics import analyze_contributors
import run


def _report(login='author'):
    issues = [{'number': 1, 'state': 'open', 'creator': login, 'assignees': [login],
               'created': '2024-01-01T00:00:00Z', 'updated': '2024-03-03T00:00:00Z',
               'labels': [], 'events': [
                   {'id': 1, 'type': 'commented', 'author': 'helper', 'date': '2024-03-02T00:00:00Z'}]}]
    return analyze_contributors(issues)


def _embedded(page):
    match = re.search(r'<script type="application/json" id="report-data">(.*?)</script>', page, re.S)
    return json.loads(match.group(1))


class HtmlReportTests(unittest.TestCase):
    def test_markup_in_logins_is_escaped(self):
        page = html_bytes(_report('</script><img src=x onerror=alert(1)>')).decode('utf-8')
        self.assertEqual(page.count('</script>'), page.count('<script'))
        self.assertNotIn('<img', page)
        logins = [row['login'] for row in _embedded(page)['table']]
        self.assertIn('</script><img src=x onerror=alert(1)>', logins)

    def test_view_omits_evidence_and_fills_month_gaps(self):
        view = report_view(_report())
        self.assertNotIn('"evidence":', json.dumps(view))
        self.assertEqual([r['month'] for r in view['monthly']], ['2024-01', '2024-02', '2024-03'])
        self.assertIsNone(view['monthly'][1]['active_contributors'])
        self.assertEqual(view['owners'][0]['login'], 'author')

    def test_month_series_empty(self):
        self.assertEqual(month_series({}), [])
        rows = month_series({'2023-12': dict.fromkeys(('active_contributors', 'distinct_issues_touched',
                             'comments', 'triage_events', 'issues_reported'), 1), '2024-01': dict.fromkeys(
                             ('active_contributors', 'distinct_issues_touched', 'comments', 'triage_events',
                              'issues_reported'), 2)})
        self.assertEqual([r['month'] for r in rows], ['2023-12', '2024-01'])


class AutoOpenTests(unittest.TestCase):
    def _run(self, *extra):
        with TemporaryDirectory() as d:
            root = Path(d)
            source = root / 'input.json'
            source.write_text(json.dumps([{'number': 1, 'state': 'open', 'creator': 'author',
                'created_date': '2024-01-01T00:00:00Z', 'updated_date': '2024-01-03T00:00:00Z', 'events': []}]))
            with patch.dict('os.environ', {}, clear=False) as env, patch('webbrowser.open', return_value=True) as opener:
                env.pop('CI', None)
                run.main(['--feature', '2', '--data', str(source), '--output-dir', str(root), '--no-png', *extra])
            return opener, root

    def test_opens_html_once_by_default(self):
        opener, root = self._run()
        opener.assert_called_once()
        self.assertTrue(opener.call_args[0][0].endswith('/contributor_activity.html'))

    def test_no_open_and_no_html_skip_browser(self):
        self.assertFalse(self._run('--no-open')[0].called)
        self.assertFalse(self._run('--no-html')[0].called)


if __name__ == '__main__':
    unittest.main()
