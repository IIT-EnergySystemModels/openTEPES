"""The two Benders decompositions against the joint solve of the same case.

Stage decomposition (IndCompleteProblem = 0) and sector decomposition (IndSectorDecomposition = 1) solve the same
model as the joint problem, so their total cost must agree with it. The tolerance is 2%: each solve stops within its
own MIP gap (1% for the joint problem, 3% for the stage master before it converges), so a tighter one would fail on
solver noise. A decomposition that is broken, or that stops before converging, is outside it; an error worth less than
2% of the total cost is not caught here. The sector tests also check the lower bound, which no valid cut can raise
above the optimum.
"""
import os

import numpy as np
import pandas as pd
import pytest

from case_week import week_of_case
from openTEPES.openTEPES import openTEPES_run

TOLERANCE = 0.02


def _case(case_name, dest_root, hours=None, outflows=None):
    """A copy of the case on its first week, or on its first ``hours``; ``outflows`` replaces the OutflowsType of every unit that has one."""
    case_dir, run_kwargs = week_of_case(case_name, dest_root)
    if hours is not None:
        duration_csv = os.path.join(case_dir, f"oT_Data_Duration_{case_name}.csv")
        df = pd.read_csv(duration_csv, index_col=[0, 1, 2])
        df.iloc[hours:, df.columns.get_loc("Duration")] = np.nan
        df.to_csv(duration_csv)
    if outflows is not None:
        generation_csv = os.path.join(case_dir, f"oT_Data_Generation_{case_name}.csv")
        df = pd.read_csv(generation_csv)
        df.loc[df["OutflowsType"].notna(), "OutflowsType"] = outflows
        df.to_csv(generation_csv, index=False)
    run_kwargs["SolverName"] = "highs"
    return case_dir, run_kwargs


@pytest.mark.solve
def test_stage_decomposition_matches_the_joint_solve(tmp_path, capfd):
    # 9n has one candidate line, so the stage path has an investment master problem to solve
    _, run_kwargs = _case("9n", tmp_path / "joint")
    mJoint = openTEPES_run(**run_kwargs)
    capfd.readouterr()
    _, run_kwargs = _case("9n", tmp_path / "stage")
    mStage = openTEPES_run(**run_kwargs, option_overrides={"IndCompleteProblem": 0})

    # the loop prints this line only once the bounds have met; without it, the cost is that of the last of 22 iterations
    assert "Iteration Final" in capfd.readouterr().out
    assert mStage.vTotalSCost() == pytest.approx(mJoint.vTotalSCost(), rel=TOLERANCE)


@pytest.mark.solve
@pytest.mark.parametrize("case_name,hours,outflows", [
    # electrolyzer without storage, feeding the hydrogen network. On 48 hours, HiPO fails with "NaN detected" on two
    # subproblems, at least on macOS, and they are solved again with another method; Pyomo before 6.10 stopped there.
    ("9nH2",   48, None),
    # electrolyzer as storage with energy outflows and no hydrogen network; daily, so that one day contains a whole cycle
    ("9n_ELZ", 24, "Daily"),
])
def test_sector_decomposition_matches_the_joint_solve(tmp_path, case_name, hours, outflows):
    _, run_kwargs = _case(case_name, tmp_path / "joint", hours=hours, outflows=outflows)
    mJoint = openTEPES_run(**run_kwargs)
    case_dir, run_kwargs = _case(case_name, tmp_path / "sector", hours=hours, outflows=outflows)
    mSector = openTEPES_run(**run_kwargs, option_overrides={"IndSectorDecomposition": 1})

    pConvergence = pd.read_csv(os.path.join(case_dir, f"openTEPES_highs_BendersConvergence_{case_name}.csv"))
    pLower, pUpper = pConvergence["LowerBound_[MEUR]"], pConvergence["UpperBound_[MEUR]"]
    assert len(pConvergence) > 1
    assert abs(pConvergence["ConvergenceError_[p.u.]"].iloc[-1]) < 1e-4
    assert (pLower <= pUpper * (1 + 1e-6)).all()
    assert pLower.iloc[-1] <= mJoint.vTotalSCost() * (1 + 1e-6)
    assert mSector.vTotalSCost() == pytest.approx(mJoint.vTotalSCost(), rel=TOLERANCE)
