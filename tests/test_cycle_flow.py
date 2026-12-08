"""The cycle formulation of Kirchhoff's second law (IndCycleFlow = 1) gives the solution of the nodal formulation.

The cycle formulation writes Kirchhoff's second law on the flows around the fundamental cycles of a spanning forest. Only the
root angle of each tree is a variable; the other node angles are computed after the solve from the flows along the tree paths.
It should change the size of the problem, not its answer, wherever the nodal angle bound does not bind, as on sSEP.
Before December 2026 it did change the answer: it deleted the angle equations of the existing lines and wrote no equation
for the cycles of the existing network, so the existing lines carried flows that no set of angles can produce. On a week of
sSEP it built three lines instead of four, at 1249.73 instead of 1258.69 MEUR.

sSEP is solved here with binary investment and line commitment, and a MIP gap of 1e-6, so that both solves reach the
optimum instead of two points inside the default 1 % gap.
"""
import os

import pandas as pd
import pytest
from pyomo.environ import value

import openTEPES.openTEPES_ProblemSolving as PS
from openTEPES.openTEPES import openTEPES_run
from openTEPES.openTEPES_ModelFormulationElectricity import CycleAngles, NetworkCycles

from case_week import week_of_case

CASE = "sSEP"
OPTIONS = {"IndBinNetInvest": 1, "IndBinLineCommit": 1}

# The three solves are shared by every test here. With "--dist loadgroup" pytest-xdist keeps these tests on one worker,
# so the solves run once and not once on each worker that receives one of the tests.
pytestmark = pytest.mark.xdist_group("cycle_flow")


def _solve(tmp_path, monkeypatch, cycle, edit=None):
    apply = PS.apply_solver_options

    def tight(Solver, SolverName, FileName, ncall, mTEPES=None):
        out = apply(Solver, SolverName, FileName, ncall, mTEPES)
        Solver.options["mip_rel_gap"] = 1e-6
        return out
    monkeypatch.setattr(PS, "apply_solver_options", tight)

    case_dir, run_kwargs = week_of_case(CASE, tmp_path)
    if edit:
        edit(case_dir)
    return openTEPES_run(**run_kwargs, option_overrides={**OPTIONS, "IndCycleFlow": int(cycle)})


def _built(mTEPES):
    return sorted(la for p, *la in mTEPES.plc if mTEPES.vNetworkInvest[p, *la]() > 0.5)


def _csv(case_dir, name):
    return os.path.join(case_dir, f"oT_{name}_{CASE}.csv")


def _move_reference(case_dir):
    par = pd.read_csv(_csv(case_dir, "Data_Parameter"))
    assert par.loc[0, "ReferenceNode"] != "Almeria"
    par.loc[0, "ReferenceNode"] = "Almeria"
    par.to_csv(_csv(case_dir, "Data_Parameter"), index=False)


@pytest.fixture(scope="module")
def solved(tmp_path_factory):
    monkeypatch = pytest.MonkeyPatch()
    try:
        yield {
            "nodal":     _solve(tmp_path_factory.mktemp("nodal"),     monkeypatch, cycle=False),
            "cycle":     _solve(tmp_path_factory.mktemp("cycle"),     monkeypatch, cycle=True),
            "reference": _solve(tmp_path_factory.mktemp("reference"), monkeypatch, cycle=True, edit=_move_reference),
        }
    finally:
        monkeypatch.undo()


@pytest.mark.solve
def test_the_cycle_formulation_reaches_the_nodal_cost_and_plan(solved):
    nodal, cycle = solved["nodal"], solved["cycle"]
    assert value(cycle.vTotalSCost) == pytest.approx(value(nodal.vTotalSCost), rel=1e-6)
    assert _built(cycle) == _built(nodal)
    stage = f"{cycle.p.first()}_{cycle.sc.first()}_{cycle.st.first()}"
    assert hasattr(cycle, f"eCycleKirchhoff2ndLawExs_{stage}")
    assert not hasattr(cycle, f"eKirchhoff2ndLaw1_{stage}")


@pytest.mark.solve
def test_every_line_in_service_follows_its_angles(solved):
    """theta_i - theta_j = X f / SBase on every AC line in service, with the angles computed after the cycle solve."""
    m = solved["cycle"]
    theta = CycleAngles(m, m)
    SB = value(m.pSBase)
    worst = 0.0
    for p, sc, n in m.psn:
        for ni, nf, cc in m.laa:
            if (p, ni, nf, cc) not in m.pla or value(m.pMaxNTCFrw[p, sc, n, ni, nf, cc]) + value(m.pMaxNTCBck[p, sc, n, ni, nf, cc]) == 0.0:
                continue
            if (ni, nf, cc) in m.lca and m.vLineCommit[p, sc, n, ni, nf, cc]() < 0.5:
                continue
            gap = theta[p, sc, n, ni] - theta[p, sc, n, nf] - m.vFlowElec[p, sc, n, ni, nf, cc]() * value(m.pLineX[ni, nf, cc]) / SB
            worst = max(worst, abs(gap))
    assert worst < 1e-6
    assert all(theta[p, sc, n, m.rf.first()] == 0.0 for p, sc, n in m.psn)


@pytest.mark.solve
def test_the_reference_node_does_not_change_the_cycle_solution(solved):
    """With no bound on the node angles, the choice of reference node moves only the angles, not the cost or the plan."""
    cycle, moved = solved["cycle"], solved["reference"]
    assert moved.rf.first() == "Almeria"
    assert value(moved.vTotalSCost) == pytest.approx(value(cycle.vTotalSCost), rel=1e-6)
    assert _built(moved) == _built(cycle)


def test_the_big_m_reads_the_largest_capacity_over_the_load_levels():
    """A variable TTC above the rated capacity widens the angle a tree path can carry, so the Big-M must read it.

    A triangle A-B-C with A as the reference: A-B and A-C form the tree. A-B carries twice its rated capacity at one
    load level, so the path to B allows X * 2 / SBase and the path to C, at its rating, X * 1 / SBase.
    """
    from types import SimpleNamespace

    class _Set(list):
        def first(self): return self[0]

    lines = [("A", "B", "c1"), ("A", "C", "c1"), ("B", "C", "c1")]
    levels = [("sc", "n1"), ("sc", "n2")]
    cap = {("p", *lev, *la): (2.0 if la == lines[0] and lev == levels[0] else 1.0) for lev in levels for la in lines}

    def model(variable_ttc):
        return SimpleNamespace(
            rf=_Set(["A"]), nd=_Set(["A", "B", "C"]), p=_Set(["p"]), psn=[("p", *lev) for lev in levels],
            la=lines, lea=lines, pla={("p", *la) for la in lines},
            pSBase=lambda: 1.0, pIndVarTTC=lambda: variable_ttc,
            pLineX={la: 0.1 for la in lines}, pLineNTCFrw={la: 1.0 for la in lines}, pLineNTCBck={la: 1.0 for la in lines},
            pMaxNTCFrw={k: (lambda v=v: v) for k, v in cap.items()}, pMaxNTCBck={k: (lambda v=v: v) for k, v in cap.items()},
            pMaxNTCMax=cap)

    m = model(variable_ttc=True)
    NetworkCycles(m, pIndLogConsole=0)
    forest = m.pCycleForest["p"]
    assert forest["tree"] == {lines[0], lines[1]}
    assert forest["cap"][lines[0]] == pytest.approx(2.0)
    assert forest["pathmax"]["B"] == pytest.approx(0.2)
    assert forest["pathmax"]["C"] == pytest.approx(0.1)

    m = model(variable_ttc=False)
    NetworkCycles(m, pIndLogConsole=0)
    assert m.pCycleForest["p"]["pathmax"]["B"] == pytest.approx(0.1)
