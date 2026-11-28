#!/usr/bin/env python3
"""Frame-by-frame check of the replayed device scores that the noise-replay
validation of offline_extensions.py reports as "missing from the logs".

offline_extensions.py compares the logged device scores D (confirm_cctv1, C2
true) with the seeded replay of the injected scores. It keeps one logged record
per camera header stamp (drop_duplicates('stamp')), assuming the stamp is unique
per YOLO frame. Replayed values without a logged counterpart were explained as
injected devices the node did not associate with a person (C2 false), "not
verified frame by frame". This script does that check: for every such value it
searches all logged confirm_cctv1 records of the run and reports whether the
value was logged, with which C2, and whether its stamp is shared with another
record of the same track (a second YOLO frame carrying the same header stamp).

  python3 evaluation/scripts/check_noise_replay_gaps.py --manifest M --cache C \\
      --noise-replay <offline_extensions outdir>/noise_replay.csv --out CSV

Uses the frame cache written by offline_extensions.py (--cache, same value).
"""

import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline_extensions as ox  # noqa: E402


def gaps(rep, logged):
    """Replayed values skipped when aligning logged (an ordered subsequence) to rep."""
    i, skipped = 0, []
    for v in logged:
        j = i
        while j < len(rep) and rep[j] != v:
            j += 1
        if j == len(rep):
            break
        skipped += rep[i:j]
        i = j + 1
    return skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifest', action='append', required=True)
    ap.add_argument('--cache', required=True)
    ap.add_argument('--noise-replay', required=True)
    ap.add_argument('--out', required=True)
    cli = ap.parse_args(argv)
    frames, runs = ox.load(cli.manifest, cli.cache)
    runs = runs.set_index('run_id', drop=False)
    replay = pd.read_csv(cli.noise_replay)
    rows = []
    for rid in replay.loc[replay.D_sequence_exact != True, 'run_id']:  # noqa: E712
        seq, _ = ox.replay_scores(runs.loc[rid])
        rep = [s[1] for s in seq if s and s[0] == 'device' and s[1] > ox.BASELINE_DEVICE]
        f1 = frames[(frames.run_id == rid) & (frames.node == 'confirm_cctv1')]
        c2 = f1[f1.C2.astype(bool)]
        logged = c2.drop_duplicates('stamp').sort_values('stamp')['D'].tolist()
        for v in gaps(rep, logged):
            hit = f1[f1.D == v]
            row = {'run_id': rid, 'scenario': runs.loc[rid, 'scenario'], 'replayed_D': v,
                   'logged': len(hit) > 0}
            if len(hit):
                h = hit.iloc[0]
                at = c2[c2.stamp == h.stamp]
                kept = at.iloc[0]
                row.update({'stamp': h.stamp, 't': h.t, 'track': h.track_id, 'C2': bool(h.C2),
                            'C2_records_at_stamp': len(at),
                            'same_track_records_at_stamp': int((at.track_id == h.track_id).sum()),
                            'kept_D_at_stamp': kept.D})
            rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(cli.out, index=False)
    n = len(out)
    if n == 0:
        print('no replayed values are missing from the logs')
        return
    logged = out[out.logged]
    dup = logged[(logged.same_track_records_at_stamp >= 2) & (logged.kept_D_at_stamp != logged.replayed_D)]
    print(f'{n} replayed values reported missing, in {out.run_id.nunique()} runs')
    print(f'logged after all: {len(logged)} (C2 true: {int(logged.C2.sum())})')
    print(f'second record of the same track at a shared camera stamp, dropped by '
          f"drop_duplicates('stamp'): {len(dup)}")
    print(f'not logged at all: {n - len(logged)}')
    print('by scenario: ' + ', '.join(f'{s} {k}' for s, k in out.scenario.value_counts().items()))


if __name__ == '__main__':
    main()
