"""Tests for compare_analyses.py (seed-paired comparison with the published analyses).

Run: python3 -m pytest evaluation/tests/test_compare_analyses.py -q
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import compare_analyses as ca  # noqa: E402


def write_set(root, tag, seeds, decision='confirmed', outcome='complied', t_sus='41.0'):
    """Minimal output of the three analyses for scenario A, cctv1 events only."""
    ids = [f'{tag}/A/{s}' for s in seeds]
    for sub in ('sensitivity', 'offline_extensions', 'fsm_replay'):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    ev = dict(run_id=ids, node='confirm_cctv1', scenario='A', ground_truth='violation',
              positive='True')
    pd.DataFrame({**ev, 'baseline@0.60': decision, 'balanced@0.60': 'confirmed'}).to_csv(
        os.path.join(root, 'sensitivity', 'event_decisions.csv'), index=False)
    pd.DataFrame({**ev, 'confirmed_baseline': 'True', 'confirmed_deployment': 'True',
                  'could_confirm': 'False', 'devices_03_06': '0'}).to_csv(
        os.path.join(root, 'offline_extensions', 'deployment_events.csv'), index=False)
    pd.DataFrame({**ev, 'escalates_baseline': 'True', 'escalates_sustained': 'True',
                  't_first_conf': '31.0', 't_baseline': '36.0', 't_sustained': t_sus,
                  'd2i_baseline': '5.0', 'd2i_sustained': '10.0', 'first_window': '0.8'}).to_csv(
        os.path.join(root, 'offline_extensions', 'sustained_events.csv'), index=False)
    pd.DataFrame({'run_id': ids, 'scenario': 'A', 'matched_frames': '174', 'dropped': '8',
                  'dropout_counts_match': 'True', 'D_ordered_subsequence': 'True',
                  'devices_in_(0.3,0.6]': '0'}).to_csv(
        os.path.join(root, 'offline_extensions', 'noise_replay.csv'), index=False)
    run = {'run_id': ids, 'scenario': 'A', 'ground_truth': 'violation',
           'default_reproduces_log': 'True'}
    for v in ca.VARIANTS:
        run.update({f'{v}_outcome': outcome, f'{v}_stage': 'S3', f'{v}_approached': 'True',
                    f'{v}_holds': '0', f'{v}_deferred': '0', f'{v}_t_outcome': '74.8'})
    pd.DataFrame(run).to_csv(os.path.join(root, 'fsm_replay', 'replay_runs.csv'), index=False)


def test_identical_sets_have_no_differences(tmp_path):
    write_set(tmp_path / 'pub', 'baseline', range(3))
    write_set(tmp_path / 'new', 'baseline_wsl', range(3))
    ca.main([str(tmp_path / 'new'), '--published', str(tmp_path / 'pub')])
    d = pd.read_csv(tmp_path / 'new' / 'comparison_differences.csv')
    assert d.empty and list(d.columns) == ca.DIFF_COLUMNS
    md = (tmp_path / 'new' / 'comparison.md').read_text()
    assert '**0 differing values in total**' in md
    assert 'identical in **6 / 6**' in md


def test_pairs_by_scenario_and_seed_and_reports_each_difference(tmp_path):
    write_set(tmp_path / 'pub', 'baseline', range(20))           # published: 20 seeds
    write_set(tmp_path / 'new', 'baseline_wsl', [3, 4], decision='rejected',
              outcome='target_lost', t_sus='42.5')
    ca.main([str(tmp_path / 'new'), '--published', str(tmp_path / 'pub')])
    d = pd.read_csv(tmp_path / 'new' / 'comparison_differences.csv')
    sens = d[d.analysis == 'sensitivity']
    assert sorted(sens.seed) == [3, 4] and set(sens.field) == {'baseline@0.60'}
    assert set(sens.published) == {'confirmed'} and set(sens.new) == {'rejected'}
    fsm = d[(d.analysis == 'fsm_replay') & (d.field == 'hold_s1_outcome')]
    assert sorted(fsm.seed) == [3, 4] and set(fsm.new_run_id) == {'baseline_wsl/A/3',
                                                                  'baseline_wsl/A/4'}
    md = (tmp_path / 'new' / 'comparison.md').read_text()
    assert '2 events paired (0 new events without a published partner)' in md
    assert 'confirmed | 2 → 0' not in md          # header text, not a count
    assert '| baseline@0.60 | 2 → 0 | 0 → 0 | 0 → 2 |' in md
    assert '`t_sustained` (sim time): median +1.50 s' in md


def test_formatting_only_differences_are_not_counted(tmp_path):
    write_set(tmp_path / 'pub', 'baseline', [0])
    write_set(tmp_path / 'new', 'repro_wsl', [0], t_sus='41.000')
    ca.main([str(tmp_path / 'new'), '--published', str(tmp_path / 'pub')])
    md = (tmp_path / 'new' / 'comparison.md').read_text()
    assert '**0 differing values in total**' in md
