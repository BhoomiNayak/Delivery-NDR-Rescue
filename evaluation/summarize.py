"""Render the sanitized replay results as Markdown."""
import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
data = json.loads((here/'replay-report.json').read_text())
rows = data['results']
assert len(rows) == len({r['id'] for r in rows}) == 300


def rate(n, size):
    return f'{n}/{size} ({100*n/size:.1f}%)'


def score(group):
    return (rate(sum(r['observed']==r['expected'] for r in group), len(group)),
            rate(sum(r['exact'] for r in group),len(group)))


action, exact = score(rows)
lines = ['# Pilot conversation replay', '',
         f'**Action match** {action} · **Action and required fields** {exact}', '',
         'All 300 pilot cases are included. Errors and handoffs count as misses when a different outcome was expected.',
         'This is an isolated workflow test with production routing and a simulated TMS. It does not establish live delivery recovery or production endpoint reliability.']
for key in ['expected','language']:
    lines += ['', '| '+('Expected outcome' if key=='expected' else 'Language')+' | Action | With required fields |',
              '|---|---:|---:|']
    for k in sorted(set(r[key] for r in rows)):
        a,b=score([r for r in rows if r[key]==k])
        lines.append(f'| {k} | {a} | {b} |')
lines += ['', '## Mismatches', '',
          '| Observed result on failed cases | Count |','|---|---:|']
for k,n in Counter(r['observed'] for r in rows if not r['exact']).most_common():
    lines.append(f'| {k} | {n} |')
lines += ['', '## Interpretation and limits', '',
          f"- Local intent rules run before the configured {data['model']} fallback. External model requests: {data['stats']['requests']}. Provider failures: {data['stats']['model_errors']}. This replay cannot establish provider reliability on novel inputs.",
          '- The supplied examples informed the local rules. This is a regression score on known examples, not a held-out estimate. No sample IDs, gold labels or reference payloads are passed to the agent.',
          '- Addresses are parsed locally. The strict score compares street, landmark and pincode for address updates, and date and slot for re-attempts. Reference date is Monday 21 December 2026 IST.',
          f"- Simulated serviceability accepts syntactically valid six-digit PINs. Observed five-digit PIN clarification turns: {data['stats'].get('invalid_pin_rejections', 0)}.",
          '- The writer uses a simulated success response. Checks require a preceding confirmation state for writes and at most one write per case. Lost responses and remote effects are outside this test.',
          '- STOP checks one acknowledgement, one queued opt-out and silence on repeated STOP. It does not verify remote suppression. Silent cases advance due jobs locally and require one reminder plus human handoff.',
          '- Redirect, polite closure and no-promise outcomes use template matches. No independent translation or free-text safety grading was performed.',
          '- Synthetic shipments, synthetic greeting fields, SQLite and local worker execution. No production shipments were changed.',
          '', '## Reproduce', '', 'With backend and test dependencies installed, the pilot pack in raw/ and a configured model key in backend/.env, run from the repository root. Unrecognized inputs can use the configured Gemini quota. Use only the supplied synthetic dataset.',
          '', '```sh', 'python evaluation/replay.py', 'python evaluation/summarize.py', '```', '',
          'See [sanitized case results](replay-report.json) for the outcome and field-match flag of each case.']
(here/'replay-report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
