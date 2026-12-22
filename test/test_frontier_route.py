import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
route = runpy.run_path(str(ROOT / 'claude/skills/delivery-workflow/scripts/route.py'))
NOW = 1800000000


class RouteTest(unittest.TestCase):
    def test_balance_reserve_and_overrides(self):
        select = route['select']
        self.assertEqual(select({'codex': 60, 'claude': 65}, 'codex'), 'codex')
        self.assertEqual(select({'codex': 12, 'claude': 75}, 'codex'), 'claude')
        self.assertEqual(select({'codex': 75, 'claude': 12}, 'claude'), 'codex')
        self.assertEqual(select({'codex': 60, 'claude': 12, 'gemini': 90}, 'codex'), 'gemini')
        self.assertIsNone(select({'codex': 5, 'claude': None}, 'codex'))

    def test_codex_uses_the_tightest_current_window_and_explicit_upgrade(self):
        limits = {'primary': {'usedPercent': 40, 'resetsAt': NOW + 80, 'windowDurationMins': 60},
                  'secondary': {'usedPercent': 92, 'resetsAt': NOW + 90, 'windowDurationMins': 10080}}
        data = {'rateLimitsByLimitId': {'codex': limits}}
        model = {'model': 'gpt-6.3-astra', 'upgrade': 'new-frontier',
                 'supportedReasoningEfforts': [{'reasoningEffort': 'ultra'}],
                 'additionalSpeedTiers': ['fast']}
        successor = dict(model, model='new-frontier', upgrade=None)
        read = route['codex_offer']
        self.assertEqual(read(data, [model, successor], NOW), ('new-frontier', 8))
        hidden = dict(model, hidden=True)
        self.assertEqual(read(data, [hidden, successor], NOW), ('new-frontier', 8))
        self.assertIsNone(read(data, [hidden], NOW))
        successor['additionalSpeedTiers'] = []
        current = dict(successor, serviceTiers=[{'id': 'priority', 'name': 'Fast'}])
        self.assertEqual(read(data, [hidden, current], NOW), ('new-frontier', 8))
        self.assertEqual(read(data, [model, successor], NOW), ('gpt-6.3-astra', 8))
        self.assertIsNone(read(data, [model], NOW + 81))
        self.assertIsNone(read(dict(data, ordinaryUsageAllowed=False), [model], NOW))
        self.assertIsNone(read({'rateLimitsByLimitId': {'other': limits}}, [model], NOW))
        limits['primary']['resetsAt'] = NOW + 3601
        self.assertIsNone(read(data, [model], NOW))

    def test_model_list_follows_cursors(self):
        def call(number, method, params):
            self.assertEqual(method, 'model/list')
            self.assertTrue(params['includeHidden'])
            if params.get('cursor') == 'second':
                return {'data': ['successor'], 'nextCursor': None}
            return {'data': ['old'], 'nextCursor': 'second'}
        self.assertEqual(route['model_list'](call), ['old', 'successor'])

    def test_stale_or_incomplete_claude_samples_cannot_win(self):
        sample = dict(ts=NOW, h5=1, h5_reset=NOW + 3600, d7=77, d7_reset=NOW + 5000)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'samples.jsonl'
            read = route['claude_offer']
            path.write_text(json.dumps(sample) + '\n')
            self.assertEqual(read(path, NOW), ('fable', 23))
            self.assertIsNone(read(path, NOW + 901))
            path.write_text(json.dumps(dict(sample, h5=None)))
            self.assertIsNone(read(path, NOW))
            path.write_text(json.dumps(dict(sample, d7_reset=NOW + 8 * 86400)))
            self.assertIsNone(read(path, NOW))
            path.write_text(json.dumps(dict(sample, h5_reset=float('nan'))))
            self.assertIsNone(read(path, NOW))

    def test_an_empty_status_line_does_not_refresh_or_hide_a_measurement(self):
        measured = dict(ts=NOW, h5=5, h5_reset=NOW + 1800, d7=6, d7_reset=NOW + 9000)
        empty = dict(ts=NOW + 30, h5=None, h5_reset=None, d7=None, d7_reset=None)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'samples.jsonl'
            path.write_text(json.dumps(measured) + '\n' + json.dumps(empty))
            self.assertEqual(route['claude_offer'](path, NOW + 30), ('fable', 94))
            self.assertIsNone(route['claude_offer'](path, NOW + 901))
            path.write_text(json.dumps(measured) + '\n' + json.dumps(dict(empty, h5=99)))
            self.assertIsNone(route['claude_offer'](path, NOW + 30))
            # The recorder timestamps a sample before it opens the shared log.
            partial = dict(measured, ts=NOW + 1, d7=None)
            path.write_text('\n'.join(map(json.dumps, (partial, measured, empty))))
            self.assertIsNone(route['claude_offer'](path, NOW + 30))

    def test_parallel_sessions_cannot_reopen_a_depleted_window(self):
        newer = dict(ts=NOW, h5=5, h5_reset=NOW + 1800, d7=6, d7_reset=NOW + 9000)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'samples.jsonl'
            for fields, left in [({'h5': 95}, 5), ({'d7': 99, 'h5': None}, 1),
                                 ({'h5': 98, 'h5_reset': NOW}, 94),
                                 ({'h5': 99, 'ts': NOW - 901}, 94)]:
                older = dict(newer, ts=NOW - 30)
                older.update(fields)
                path.write_text(json.dumps(older) + '\n' + json.dumps(newer))
                self.assertEqual(route['claude_offer'](path, NOW), ('fable', left))

    def test_busy_sessions_cannot_hide_a_recent_low_balance(self):
        latest = dict(ts=NOW, h5=29, h5_reset=NOW + 1800, d7=6, d7_reset=NOW + 9000)
        low = dict(latest, ts=NOW - 890, h5=99)
        empty = dict(ts=NOW - 60, h5=None, h5_reset=None, d7=None, d7_reset=None)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'samples.jsonl'
            path.write_text('\n'.join(map(json.dumps, [low] + [empty] * 500 + [latest])))
            self.assertEqual(route['claude_offer'](path, NOW), ('fable', 1))

    def test_excluded_provider_is_never_probed_or_retried(self):
        with patch.dict(route['main'].__globals__, codex=lambda: ('gpt-6.3-astra', 67),
                        claude=lambda: self.fail('server already reported an exhausted limit')):
            self.assertEqual(route['main'](['--exclude', 'claude']), 0)


if __name__ == '__main__':
    unittest.main()
