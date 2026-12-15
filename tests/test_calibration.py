"""The colour correction tables: one entry per RGB565 step, never falling, white to the white match."""
import json

from dashboard.calibration import MAX, NEUTRALS, PATCHES, correction


def test_tables_follow_the_neutral_matches(tmp_path):
    matches = {pid: {'srgb': hex_colour, 'steps': [31, 60, 28]} for pid, _, hex_colour in NEUTRALS}
    path = tmp_path / 'matches.json'
    path.write_text(json.dumps({'matches': matches}))
    tables = correction(path)
    assert [len(t) for t in tables] == [m + 1 for m in MAX]
    assert [t[-1] for t in tables] == [31, 60, 28] and [t[0] for t in tables] == [0, 0, 0]
    assert all(a <= b for t in tables for a, b in zip(t, t[1:]))


def test_no_correction_without_a_complete_ramp(tmp_path):
    assert correction(tmp_path / 'missing.json') is None
    path = tmp_path / 'matches.json'
    path.write_text(json.dumps({'matches': {'N0': {'srgb': '#FFFFFF', 'steps': [31, 63, 31]}}}))
    assert correction(path) is None


def test_patch_ids_are_unique():
    ids = [pid for pid, _, _ in PATCHES]
    assert len(ids) == len(set(ids))


def test_device_store_has_one_entry_per_patch():
    import re
    from conftest import ROOT
    text = (ROOT / 'packages' / 'calibration.yaml').read_text()
    assert int(re.search(r'std::array<uint32_t, (\d+)>', text).group(1)) == len(PATCHES)


def test_uncorrected_runs_the_correction_backwards(tmp_path):
    from dashboard.calibration import uncorrected
    # Green and blue need less drive than red for white, so uncorrected they show brighter than red: a cyan white.
    matches = {pid: {'srgb': hex_colour, 'steps': [round(v * 31 / 255), round(v * 50 / 255), round(v * 24 / 255)]}
               for pid, _, hex_colour in NEUTRALS for v in [int(hex_colour[1:3], 16)]}
    path = tmp_path / 'matches.json'
    path.write_text(json.dumps({'matches': matches}))
    tables = uncorrected(path)
    assert [len(t) for t in tables] == [256] * 3
    assert [t[0] for t in tables] == [0, 0, 0]
    assert tables[0][255] < tables[1][255] <= tables[2][255] == 255
    assert all(a <= b for t in tables for a, b in zip(t, t[1:]))
    assert uncorrected(tmp_path / 'missing.json') is None
