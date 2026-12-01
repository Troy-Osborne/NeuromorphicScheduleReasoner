"""Read-only progress snapshot for native batch and OR4 campaign folders."""
import argparse
import json
import math
import re
import statistics
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot(folder):
    manifest = read(folder / 'manifest.json')
    schema = manifest['schema']
    if schema not in ('nsr.batch/1', 'nsr.or4_campaign/1'):
        raise ValueError('unsupported manifest schema')
    ids = [j['id'] for j in manifest['jobs']]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r'[A-Za-z0-9_-]+', i) for i in ids):
        raise ValueError('invalid job identifiers')
    done, durations, warnings = [], [], []
    for job in ids:
        if schema == 'nsr.batch/1':
            found = []
            for p in (folder / job).glob('attempt-*/receipt.json'):
                try:
                    r = read(p)
                    if r['job_id'] != job:
                        raise ValueError('receipt identity')
                    if r['status'] == 'complete':
                        found.append(r['elapsed_seconds'])
                except (OSError, ValueError, KeyError, TypeError):
                    warnings.append(f'{job}: unreadable receipt; retry snapshot')
            if len(found) != 1:
                if len(found) > 1:
                    warnings.append(f'{job}: multiple complete receipts')
                continue
            done.append(job)
            t = found[0]
        else:
            final = folder / (job + '.json')
            if not final.is_file():
                continue
            done.append(job)
            # A promoted final file retains the raw result's write timestamp.
            # Only infer duration if there is exactly one attempt. No guessing
            # across failures, copies or resumed attempts.
            attempts = list((folder / 'attempts' / job).glob('*/intent.json'))
            if len(attempts) != 1:
                continue
            try:
                t = final.stat().st_mtime - attempts[0].stat().st_mtime
            except OSError:
                continue
        if type(t) in (int, float) and math.isfinite(t) and t > 0:
            durations.append(t)
    remaining = len(ids) - len(done)
    estimate = None
    if remaining == 0:
        estimate = 0
    elif len(durations) >= 2:
        estimate = round(statistics.median(durations) * remaining)
    return dict(schema=schema, reported_complete=len(done), total=len(ids),
                remaining=remaining, duration_samples=len(durations),
                median_job_seconds=round(statistics.median(durations), 1) if durations else None,
                estimated_remaining_seconds=estimate, warnings=warnings,
                scope='read_only_progress_not_evidence_verification',
                timing_note='Sequential estimate includes all unfinished jobs; no credit for in-flight work. OR4 file timestamps are approximate and only meaningful in original live folders.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    a = p.parse_args()
    print(json.dumps(snapshot(a.folder), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
