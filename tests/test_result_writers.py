"""The result writers of the hydrogen, heat and reservoir operation, on the shipped cases that use them.

The regression solves of test_run.py write no results, so these writers ran in no test. Each case is solved once on its first
week, with its results written, and every balance file must close: the terms of a node, an area or a node and load level
add up to zero, as the balance constraints of the model require.
"""
import os
import shutil

import numpy as np
import pandas as pd
import pytest

from openTEPES.openTEPES import openTEPES_run

CASES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "openTEPES", "cases"))
INDEX     = ['Period', 'Scenario', 'LoadLevel', 'Area', 'Node', 'Technology']
CARRIERS  = {'9nH2': ('Energy', 'Hydrogen'), '9n_heat': ('Energy', 'Heat'), 'sSEP': ('Energy', 'Hydrogen')}


def _first_week(dest_root, case):
    """Case reduced to its first 168 load levels, standing for the year, without its annual RES target and CO2 limit."""
    case_dir = os.path.join(str(dest_root), case)
    shutil.copytree(os.path.join(CASES_DIR, case), case_dir, ignore=shutil.ignore_patterns("openTEPES_*", "oT_Result_*", "oT_Plot_*", "*.html"))
    path = lambda stem: os.path.join(case_dir, f"oT_Data_{stem}_{case}.csv")
    df = pd.read_csv(path('Duration'), index_col=[0, 1, 2])
    df.iloc[168:, df.columns.get_loc('Duration')] = np.nan
    df.to_csv(path('Duration'))
    for stem, column in (('RESEnergy', 'RESEnergy'), ('Emission', 'CO2Emission')):
        df = pd.read_csv(path(stem), index_col=[0, 1])
        df[column] = np.nan
        df.to_csv(path(stem))
    df = pd.read_csv(path('Stage'), index_col=[0])
    df['Weight'] = 52
    df.to_csv(path('Stage'))
    return case_dir


@pytest.fixture(scope='module', params=sorted(CARRIERS))
def solved(request, tmp_path_factory):
    case     = request.param
    case_dir = _first_week(tmp_path_factory.mktemp(case), case)
    mTEPES   = openTEPES_run(os.path.dirname(case_dir), case, 'highs', pIndOutputResults=1, pIndLogConsole=0)
    return case, case_dir, mTEPES


def _residuals(case_dir, case, carrier):
    """Largest sum of the terms of each balance file of a carrier, and the largest term, per file."""
    out = {}
    for layout in ('PerNode', 'PerArea', 'PerTech'):
        df    = pd.read_csv(os.path.join(case_dir, f"oT_Result_Balance{carrier}{layout}_{case}.csv"))
        keys  = [c for c in df.columns if c in INDEX]
        terms = df[[c for c in df.columns if c not in INDEX]]
        if layout == 'PerTech':
            sums = terms.sum(axis=1)
        else:
            sums = pd.concat([df[keys], terms], axis=1).groupby([k for k in keys if k != 'Technology']).sum(numeric_only=True)
        out[layout] = (float(np.abs(sums.to_numpy()).max()), float(np.abs(terms.to_numpy()).max()))
    return out


@pytest.mark.solve
def test_every_balance_file_closes(solved):
    case, case_dir, _ = solved
    for carrier in CARRIERS[case]:
        for layout, (residual, largest) in _residuals(case_dir, case, carrier).items():
            assert largest > 0.0, f"{carrier}{layout} of {case} is empty"
            assert residual <= 1e-9 * largest, f"{carrier}{layout} of {case} is off by {residual} against terms up to {largest}"


@pytest.mark.solve
def test_reservoir_volumes_are_written_as_solved(solved):
    case, case_dir, mTEPES = solved
    if not mTEPES.rs:
        pytest.skip(f"{case} has no reservoir")
    df = pd.read_csv(os.path.join(case_dir, f"oT_Result_ReservoirVolume_{case}.csv"), index_col=[0, 1, 2])
    assert len(df) > 0
    for (p, sc, n), row in df.iterrows():
        for rs, value in row.items():
            assert value == pytest.approx(mTEPES.vReservoirVolume[p, sc, n, rs](), rel=1e-9, abs=1e-9)
