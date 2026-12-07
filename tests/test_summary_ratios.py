"""The investment cost ratios of the summary when the total investment cost is zero.

Each ratio divides one investment cost by the total investment cost, and was guarded by the numerator only. A solver can return a
binary investment of 1e-9 for a line it did not build, while the total investment cost is exactly zero; the summary then stopped
with a ZeroDivisionError after the solve (#258).
"""
import os

import pandas as pd
import pytest

from openTEPES.openTEPES import openTEPES_run
from openTEPES.openTEPES_OutputResultsSummary import OperationSummaryResults

from case_week import week_of_case

CASE = "9n"


@pytest.mark.solve
def test_the_ratios_are_zero_when_nothing_is_invested(tmp_path):
    case_dir, run_kwargs = week_of_case(CASE, tmp_path)
    m = openTEPES_run(**run_kwargs)
    assert len(m.plc), f"{CASE} has no candidate line"

    # nothing invested, except a line left at the integrality tolerance of the solver
    for var in ('vGenerationInvest', 'vGenerationRetire', 'vNetworkInvest', 'vTotalFElecCost'):
        for v in getattr(m, var).values():
            v.set_value(0.0, skip_validation=True)
    m.vNetworkInvest[m.plc.first()].set_value(1e-9, skip_validation=True)

    OperationSummaryResults(os.path.dirname(case_dir), CASE, m, m)
    kpi = pd.read_csv(os.path.join(case_dir, f"oT_Result_SummaryKPIs_{CASE}.csv"), index_col=0)['Value']
    assert kpi['Ratio Network Investment Cost/Total Investment Cost [%]'] == 0.0
