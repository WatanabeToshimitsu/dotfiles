"""Recommend a frontier worker using only local clients and current quota windows."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time


def remaining(windows, now):
    left = []
    for used, reset, minutes in windows:
        if not all(type(n) in (int, float) and math.isfinite(n) for n in (used, reset, minutes)):
            return None
        if not (0 <= used <= 100 and 0 < reset - now <= minutes * 60):
            return None
        left.append(100 - used)
    return min(left, default=None)


def select(shares, preferred):
    ready = {name: left for name, left in shares.items() if left is not None and 5 < left <= 100}
    if not ready:
        return None
    best = max(ready, key=ready.get)
    if preferred in ready and ready[preferred] >= ready[best] - 10:
        return preferred
    return best


def claude_offer(path, now):
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size - 32768))
        tail = stream.read().splitlines()
    recent = []
    for line in reversed(tail):
        try:
            sample = json.loads(line)
        except ValueError:
            # The first line in a bounded read can be truncated.
            if not recent:
                return None
            continue
        stamp = sample.get('ts') if isinstance(sample, dict) else None
        if type(stamp) not in (int, float) or not math.isfinite(stamp) or stamp > now:
            if not recent:
                return None
            continue
        if now - stamp > 900:
            continue
        # A status update without any quota data is not a new measurement.
        if all(k in sample and sample[k] is None for k in ('h5', 'h5_reset', 'd7', 'd7_reset')):
            continue
        recent.append(sample)
    if not recent:
        return None
    # Parallel sessions timestamp their measurements before appending.
    latest = max(recent, key=lambda s: s['ts'])
    left = 100
    for sample in recent:
        for key, minutes in (('h5', 300), ('d7', 10080)):
            reset = sample.get(key + '_reset')
            if sample is not latest and reset != latest.get(key + '_reset'):
                continue
            share = remaining([(sample.get(key), reset, minutes)], sample['ts'])
            if share is not None and reset > now:
                left = min(left, share)
            elif sample is latest:
                return None
    return 'fable', left


def claude():
    if shutil.which('claude'):
        state = os.environ.get('CLAUDE_PLAN_BUDGET_DIR') or Path.home() / '.claude/plan-budget'
        return claude_offer(Path(state) / 'samples.jsonl', time.time())


def codex_offer(data, models, now):
    buckets = data.get('rateLimitsByLimitId')
    limits = (buckets.get('codex') if buckets else data.get('rateLimits')) or {}
    if data.get('ordinaryUsageAllowed') is False or limits.get('rateLimitReachedType'):
        return None
    windows = [limits.get(k) for k in ('primary', 'secondary')]
    left = remaining([(w.get('usedPercent'), w.get('resetsAt'), w.get('windowDurationMins'))
                      for w in windows if w is not None], now)
    if left is None:
        return None
    # Follow explicit successors only. List order and account defaults are not quality rankings.
    catalog = {m['model']: m for m in models}
    name = 'gpt-6.3-astra'
    seen = set()
    choice = None
    while name in catalog and name not in seen:
        seen.add(name)
        model = catalog[name]
        fast = (any(t['id'] == 'priority' for t in model.get('serviceTiers', []))
                or 'fast' in model.get('additionalSpeedTiers', []))
        if (not model.get('hidden') and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', name)
                and fast and any(e['reasoningEffort'] == 'ultra' for e in model.get('supportedReasoningEfforts', []))):
            choice = name, left
        name = model.get('upgrade') or (model.get('upgradeInfo') or {}).get('model')
    return choice


def model_list(call):
    models = []
    seen = set()
    cursor = None
    while cursor not in seen:
        seen.add(cursor)
        page = call(2 + len(seen), 'model/list', {'includeHidden': True, 'cursor': cursor})
        models.extend(page['data'])
        cursor = page.get('nextCursor')
        if not cursor:
            return models
    raise ValueError('repeated model cursor')


def codex():
    def timeout(*_):
        raise TimeoutError

    with subprocess.Popen(['codex', 'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as proc:
        def call(number, method, params):
            print(json.dumps(dict(id=number, method=method, params=params)), file=proc.stdin, flush=True)
            for line in proc.stdout:
                reply = json.loads(line)
                if reply.get('id') == number and 'method' not in reply:
                    return reply['result']
            raise EOFError

        previous = signal.signal(signal.SIGALRM, timeout)
        signal.alarm(15)
        try:
            call(1, 'initialize', {'clientInfo': {'name': 'dotfiles_route', 'version': '1'}})
            print('{"method":"initialized","params":{}}', file=proc.stdin, flush=True)
            limits = call(2, 'account/rateLimits/read', {})
            models = model_list(call)
            return codex_offer(limits, models, time.time())
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    providers = ('codex', 'claude', 'gemini')
    parser.add_argument('--prefer', choices=providers, default='codex')
    parser.add_argument('--exclude', choices=providers, action='append', default=[])
    parser.add_argument('--gemini', nargs=2, metavar=('MODEL', 'REMAINING_PERCENT'))
    args = parser.parse_args(argv)
    offers = {}
    for name, probe in [('codex', codex), ('claude', claude)]:
        if name in args.exclude:
            continue
        try:
            pair = probe()
            if pair:
                offers[name] = pair
        except (OSError, EOFError, KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
    if args.gemini and 'gemini' not in args.exclude and shutil.which('gemini'):
        name, percent = args.gemini
        if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+', name) or not re.fullmatch(r'100|[0-9]{1,2}', percent):
            parser.error('expected a Gemini model ID and remaining percentage')
        offers['gemini'] = name, int(percent)
    shares = {name: left for name, (_, left) in offers.items()}
    selected = select(shares, args.prefer)
    print(json.dumps({'provider': selected, 'model': offers[selected][0] if selected else None,
                      'remaining_percent': shares}))
    return 0 if selected else 2


if __name__ == '__main__':
    raise SystemExit(main())
