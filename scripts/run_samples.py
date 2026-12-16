"""Run all sample scenarios and print a results table.

Runs every scenario in data/raw/samples.json that has an `input` through
estimate_story(), then compares the verdicts with section 8 of
docs/PROJECT_SPEC.md.

Run from the project root:
    python scripts/run_samples.py
"""

import sys
from pathlib import Path

# Make src/ importable when running as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from estimator import estimate_story
from load_data import load_json

# Section 8 expectations: scenario id -> (allowed flags, allowed confidences)
EXPECTED = {
    'scenario-estimation': (['likely_under'], ['high']),
    'scenario-followup': (['likely_under'], ['high']),
    'scenario-location-search': (['likely_under'], ['high']),
    'scenario-risk': (['likely_under'], ['high']),
    'scenario-small-change': (['likely_under', 'consistent'], ['medium']),
    'scenario-large-feature': (['consistent', 'likely_under'], ['medium', 'low']),
    'scenario-new-feature': (['insufficient_history'], ['low']),
}


def main():
    samples = load_json('samples.json')

    rows = []
    for scenario in samples:
        if 'input' not in scenario:
            continue

        result = estimate_story(scenario['input'])

        top_expert = result['experts'][0] if result['experts'] else None

        rows.append({
            'scenario': scenario['id'],
            'proposed': result['proposed_hours'],
            'flag': result['flag'],
            'confidence': result['confidence'],
            'median': result['neighbour_stats']['median'],
            'risk': result['risk']['level'],
            'top_expert': top_expert['name'] if top_expert else '-',
            'top_expert_id': top_expert['engineer_id'] if top_expert else '',
        })

    print('Sample scenario results (compare with section 8 of the spec):')
    print()
    print(f"{'scenario':<26} {'h':>4}  {'flag':<22} {'conf':<8} {'median':>7}  {'risk':<7} top expert")
    print('-' * 95)
    for r in rows:
        median = f"{r['median']:.1f}h" if r['median'] else '-'
        print(f"{r['scenario']:<26} {r['proposed']:>3}h  {r['flag']:<22} {r['confidence']:<8} {median:>7}  {r['risk']:<7} {r['top_expert']}")

    # Compare with section 8
    print()
    print('Comparison with section 8:')
    by_id = {r['scenario']: r for r in rows}
    all_ok = True

    for scenario_id, (flags, confs) in EXPECTED.items():
        r = by_id.get(scenario_id)
        if r is None:
            print(f"  [FAIL] {scenario_id}: no input scenario found")
            all_ok = False
            continue
        ok = r['flag'] in flags and r['confidence'] in confs
        all_ok = all_ok and ok
        print(f"  [{'OK  ' if ok else 'FAIL'}] {scenario_id}: flag={r['flag']} confidence={r['confidence']}")

    risk_row = by_id.get('scenario-risk')
    if risk_row:
        ok = risk_row['risk'] == 'high'
        all_ok = all_ok and ok
        print(f"  [{'OK  ' if ok else 'FAIL'}] scenario-risk: risk={risk_row['risk']} (expected high)")

    est_row = by_id.get('scenario-estimation')
    if est_row:
        ok = est_row['top_expert_id'] == 'eng-001'
        all_ok = all_ok and ok
        print(f"  [{'OK  ' if ok else 'FAIL'}] scenario-expertise: top expert is eng-001 (found {est_row['top_expert_id'] or 'nobody'})")

    print()
    if all_ok:
        print('All section 8 checks pass.')
    else:
        print('MISMATCH: some checks failed. See section 8 of docs/PROJECT_SPEC.md.')
        sys.exit(1)


if __name__ == '__main__':
    main()
