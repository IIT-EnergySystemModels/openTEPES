"""A variable TTC with a line in the network table that is not a real line of the case.

The variable TTC is multiplied by the security factor of each line. The factor came from the column of the network table, so a line
in the table but not in the real lines (la), here one retired before the first period, made pandas align the two by a join, which
failed with "cannot join with no overlapping index names" (#257).
"""
import os

import pandas as pd
import pytest
from pyomo.environ import value

from openTEPES.openTEPES import openTEPES_run

from case_week import week_of_case

CASE = "9n_PTDF"


def _csv(case_dir, name):
    return os.path.join(case_dir, f"oT_Data_{name}_{CASE}.csv")


def _add_retired_line(case_dir):
    net = pd.read_csv(_csv(case_dir, "Network"))
    retired = net.iloc[[0]].assign(Circuit="dc1", FinalPeriod=2020)
    pd.concat([net, retired]).to_csv(_csv(case_dir, "Network"), index=False)


@pytest.mark.solve
def test_a_line_outside_the_real_lines_leaves_the_variable_ttc_unchanged(tmp_path):
    case_dir, run_kwargs = week_of_case(CASE, tmp_path / "plain")
    plain = openTEPES_run(**run_kwargs)

    case_dir, run_kwargs = week_of_case(CASE, tmp_path / "retired")
    _add_retired_line(case_dir)
    m = openTEPES_run(**run_kwargs)

    assert ("Node_1", "Node_6", "dc1") not in m.la
    assert value(m.vTotalSCost) == pytest.approx(value(plain.vTotalSCost), rel=1e-9)
    # first load level of Node_1-Node_6: 400 MW in the variable TTC file, times the security factor 0.67
    p, sc, n = m.psn.first()
    assert value(m.pMaxNTCFrw[p, sc, n, "Node_1", "Node_6", "ac1"]) == pytest.approx(0.4 * 0.67)
