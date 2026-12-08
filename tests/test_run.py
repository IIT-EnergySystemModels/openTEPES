import os
import shutil
import pytest
import pyomo.environ as pyo
import numpy as np
import pandas as pd

from openTEPES.openTEPES import openTEPES_run
from openTEPES.openTEPES_ProblemSolvingBenders import lshaped
from openTEPES.openTEPES_ProblemSolvingResolve import resolve, overlay_scaled
from openTEPES import openTEPES_Runner, openTEPES_Cases
from openTEPES.openTEPES_ResultAggregate import aggregate
from openTEPES.openTEPES_OutputResultsSink import ResultSink, set_active_sink, clear_active_sink, get_active_sink


# === Fixture: single-stage 7-day system ===
def _private_case_copy(case_name, tmp_path):
    """Copy a bundled case into ``tmp_path`` and return its folder.

    The 7-day fixtures used to edit the bundled case in place and put it back in a ``finally``. That works until the
    run does not reach the finally: a timeout, a Ctrl-C or a crash leaves the case truncated on disk. It then gets
    worse, because the next run reads the CORRUPTED file as its "original" and restores to that, so the damage
    becomes permanent and silent. It happened here -- sSEP was left with StageWeight 52 and a rewritten Duration
    table after a suite run was killed on a timeout.

    A private copy has no restore step to miss. It also gives each test its own folder for solver logs, which is
    why ``case_7d_binary`` already worked this way.
    """
    src = os.path.abspath(os.path.join(os.path.dirname(__file__), "../openTEPES/cases", case_name))
    dst = os.path.join(str(tmp_path), case_name)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("openTEPES_*", "oT_Result_*", "oT_Plot_*", "*.html"))
    return dst


@pytest.fixture
def case_7d_system(request, tmp_path):
    """
    Temporarily modify the input files of a single-stage case to simulate a 7-day system, then restore the originals
    afterwards. Duration is truncated globally to the first 168 hours; StageWeight is forced to 52 (one stage stands
    in for the full year); RESEnergy is wiped to disable the annual RES-energy constraint.

    Use ``case_multi_stage_system`` for cases with multiple stages (the global Duration truncation here zeroes out
    stages 2..N, which causes ``pStorageTimeStep`` to fail against ``PositiveIntegers``).
    """
    case_name = request.param
    case_dir  = _private_case_copy(case_name, tmp_path)
    data = dict(DirName=str(tmp_path), CaseName=case_name, SolverName="highs", pIndLogConsole=0, pIndOutputResults=0)

    duration_csv  = os.path.join(case_dir, f"oT_Data_Duration_{case_name}.csv")
    RESEnergy_csv = os.path.join(case_dir, f"oT_Data_RESEnergy_{case_name}.csv")
    emission_csv  = os.path.join(case_dir, f"oT_Data_Emission_{case_name}.csv")
    stage_csv     = os.path.join(case_dir, f"oT_Data_Stage_{case_name}.csv")

    df = pd.read_csv(duration_csv, index_col=[0, 1, 2])
    df.iloc[168:, df.columns.get_loc("Duration")] = np.nan
    df.to_csv(duration_csv)

    df = pd.read_csv(RESEnergy_csv, index_col=[0, 1])
    df["RESEnergy"] = df["RESEnergy"].astype(float)
    df["RESEnergy"] = np.nan
    df.to_csv(RESEnergy_csv)

    # The annual CO2 cap goes the same way, and for the same reason. sSEP is the only bundled case that
    # sets one, 4.6 MtCO2 for 2030, and holding a whole year of emissions against a single week decides the
    # result by which week is chosen: the cap binds in the January, August and December weeks and not in the
    # April, June or October ones, and April emits nothing at all. Left in place it cost the January week
    # 10.57 % of its electricity demand as unserved energy and every tonne of its hydrogen, and 97 % of the
    # expected cost of sSEP was the reliability penalty rather than the dispatch.
    df = pd.read_csv(emission_csv, index_col=[0, 1])
    df["CO2Emission"] = df["CO2Emission"].astype(float)
    df["CO2Emission"] = np.nan
    df.to_csv(emission_csv)

    df = pd.read_csv(stage_csv, index_col=[0])
    df.iloc[:, df.columns.get_loc("Weight")] = 52
    df.to_csv(stage_csv)

    yield data


@pytest.fixture
def case_multi_stage_system(request, tmp_path):
    """
    Multi-stage variant of ``case_7d_system``. Keeps the first 72 hours of each ``(Period, Scenario, Stage)`` group
    in the Duration table, three representative days per stage, and leaves ``StageWeight`` as authored. RESEnergy is
    wiped to disable the annual constraint. Three days instead of a week keep every stage and period, and solve 9n7y
    in 34 s instead of 117 s; that solve was the longest test of the suite and set the time of every solve job. With
    fewer than 72 hours, 9n7y builds no generating unit, so the investment would no longer be part of the test.

    Required for cases with multi-stage rolling layouts such as ``9n7y`` (13 stages × 672 h) and ``RTS-GMLC_6y`` —
    the single-stage fixture's global Duration truncation zeroes out stages 2..N and crashes them at
    ``pStorageTimeStep``.
    """
    case_name = request.param
    case_dir  = _private_case_copy(case_name, tmp_path)
    data = dict(DirName=str(tmp_path), CaseName=case_name, SolverName="highs", pIndLogConsole=0, pIndOutputResults=0)

    duration_csv  = os.path.join(case_dir, f"oT_Data_Duration_{case_name}.csv")
    RESEnergy_csv = os.path.join(case_dir, f"oT_Data_RESEnergy_{case_name}.csv")
    emission_csv  = os.path.join(case_dir, f"oT_Data_Emission_{case_name}.csv")

    # Per-stage truncation: keep first 72 rows of each (Period, Scenario, Stage) group; NaN the rest.
    df = pd.read_csv(duration_csv, index_col=[0, 1, 2]).reset_index()
    df["__rownum"] = df.groupby(["Period", "Scenario", "Stage"]).cumcount()
    df.loc[df["__rownum"] >= 72, "Duration"] = np.nan
    df.drop(columns="__rownum").set_index(["Period", "Scenario", "LoadLevel"]).to_csv(duration_csv)

    df = pd.read_csv(RESEnergy_csv, index_col=[0, 1])
    df["RESEnergy"] = df["RESEnergy"].astype(float)
    df["RESEnergy"] = np.nan
    df.to_csv(RESEnergy_csv)

    # The annual CO2 cap goes the same way, and for the same reason. sSEP is the only bundled case that
    # sets one, 4.6 MtCO2 for 2030, and holding a whole year of emissions against a single week decides the
    # result by which week is chosen: the cap binds in the January, August and December weeks and not in the
    # April, June or October ones, and April emits nothing at all. Left in place it cost the January week
    # 10.57 % of its electricity demand as unserved energy and every tonne of its hydrogen, and 97 % of the
    # expected cost of sSEP was the reliability penalty rather than the dispatch.
    df = pd.read_csv(emission_csv, index_col=[0, 1])
    df["CO2Emission"] = df["CO2Emission"].astype(float)
    df["CO2Emission"] = np.nan
    df.to_csv(emission_csv)

    yield data


# === Fixture: 7-day system on a private copy, with one or more Option-file overrides ===
@pytest.fixture
def case_7d_binary(request, tmp_path):
    """
    Like ``case_7d_system``, but runs on a private copy of the case in a
    temporary folder and also overrides one or more columns of the ``oT_Data_Option_*`` file. Used to switch
    on a binary investment decision so the integer-investment (MILP) code path is exercised.

    Running on a copy (instead of editing the case in place) gives this test its own folder for the solver
    log files. On Windows the solver can still hold a log file open after a solve, so when several 9n tests
    reuse the shared case folder one of them fails trying to delete the stale log ("file in use"); a private
    folder per test avoids that. The copy is removed automatically with ``tmp_path``, so there is no restore.

    ``request.param`` is a dict: ``{"case": <name>, "multi_stage": <bool>, "options": {<column>: <value>}}``.
    The Duration / RESEnergy / Stage truncation matches ``case_7d_system``; with ``multi_stage`` it keeps one week
    per stage, not the three days of ``case_multi_stage_system``.
    """
    cfg = request.param
    case_name = cfg["case"]
    multi = cfg.get("multi_stage", False)
    options = cfg.get("options", {})

    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../openTEPES/cases", case_name))
    case_dir = os.path.join(str(tmp_path), case_name)
    # Copy only the input data; skip any run artifacts (logs, results, plots) left in the source folder.
    shutil.copytree(src_dir, case_dir,
                    ignore=shutil.ignore_patterns("openTEPES_*", "oT_Result_*", "oT_Plot_*", "*.html"))

    duration_csv = os.path.join(case_dir, f"oT_Data_Duration_{case_name}.csv")
    RESEnergy_csv = os.path.join(case_dir, f"oT_Data_RESEnergy_{case_name}.csv")
    emission_csv  = os.path.join(case_dir, f"oT_Data_Emission_{case_name}.csv")
    stage_csv = os.path.join(case_dir, f"oT_Data_Stage_{case_name}.csv")
    option_csv = os.path.join(case_dir, f"oT_Data_Option_{case_name}.csv")

    if multi:
        df = pd.read_csv(duration_csv, index_col=[0, 1, 2]).reset_index()
        df["__rownum"] = df.groupby(["Period", "Scenario", "Stage"]).cumcount()
        df.loc[df["__rownum"] >= 168, "Duration"] = np.nan
        df.drop(columns="__rownum").set_index(["Period", "Scenario", "LoadLevel"]).to_csv(duration_csv)
    else:
        df = pd.read_csv(duration_csv, index_col=[0, 1, 2])
        df.iloc[168:, df.columns.get_loc("Duration")] = np.nan
        df.to_csv(duration_csv)

    df = pd.read_csv(RESEnergy_csv, index_col=[0, 1])
    df["RESEnergy"] = df["RESEnergy"].astype(float)
    df["RESEnergy"] = np.nan
    df.to_csv(RESEnergy_csv)

    # The annual CO2 cap goes the same way, and for the same reason. sSEP is the only bundled case that
    # sets one, 4.6 MtCO2 for 2030, and holding a whole year of emissions against a single week decides the
    # result by which week is chosen: the cap binds in the January, August and December weeks and not in the
    # April, June or October ones, and April emits nothing at all. Left in place it cost the January week
    # 10.57 % of its electricity demand as unserved energy and every tonne of its hydrogen, and 97 % of the
    # expected cost of sSEP was the reliability penalty rather than the dispatch.
    df = pd.read_csv(emission_csv, index_col=[0, 1])
    df["CO2Emission"] = df["CO2Emission"].astype(float)
    df["CO2Emission"] = np.nan
    df.to_csv(emission_csv)

    if not multi:
        df = pd.read_csv(stage_csv, index_col=[0])
        df.iloc[:, df.columns.get_loc("Weight")] = 52
        df.to_csv(stage_csv)

    df = pd.read_csv(option_csv)
    for col, val in options.items():
        df[col] = val
    df.to_csv(option_csv, index=False)

    yield dict(
        DirName=str(tmp_path),
        CaseName=case_name,
        SolverName="highs",
        pIndLogConsole=0,
        pIndOutputResults=0,
    )


# === Parametrized single-stage test ===
#
# Feature coverage matrix (single-stage block):
#
#   case        electricity   hydrogen   reservoir   heat   PTDF   UC binaries   single-node
#   9n          ✓ losses
#   sSEP        ✓             ✓ (H2 demand+network+9 H2 gens)  ✓ (7 reservoirs + pumped hydro)  ramps+min-time
#               and a candidate solar farm, 8000 MW offered and 5614.9 MW built; 9n7y carries candidate units too
#   9n_PTDF     ✓ losses                                       ✓ (multi-level headers)
#   9n_heat     ✓ losses                                              ✓ (pIndHeat=1)
#   9n_ELZ       ✓ losses     ✓ (2 electrolyzers as ESS with energy outflows + storage; pIndHydrogen=0)
#   NG2030      ✓ losses                                                                                ✓
#   RTS-GMLC    ✓                                                                  ramps+min-time
#   RTS-GMLC_Oper ✓                                                                ramps+min-time, no investment
#
# All single-stage cases use TimeStep ≥ 2 (rolling-mean time aggregation; openTEPES's representative-time-block
# mechanism). The 7-day fixture truncates Duration globally to the first 168 h and forces StageWeight=52 so one
# representative week stands in for the full year. For multi-stage rolling (representative weeks per stage), see
# the test_openTEPES_run_multi_stage block below.
# Totals of the same solves, next to the cost: energy not served [GWh], CO2 emissions [MtCO2] and energy by technology
# [GWh], all weighted by the stage weight. A change in the dispatch at the same cost then fails as well. The totals were
# measured with four HiGHS methods (hipo twice, choose as on Windows CI, and simplex), and only those that agree to 1e-6
# are kept. Units with no variable cost can swap output at equal cost, so their energy is not unique and is left out:
# wind, solar and cogeneration in sSEP (up to 3.5 % apart), hydro, solar and wind in RTS-GMLC, and solar and wind in
# RTS-GMLC_Oper. A technology with no output is left out as well.
EXPECTED_TOTALS = {
    "9n"            : {"ENS": 0, "CO2": 0, "ESS": 535.7246575, "Gas": 2971.76347, "Nuclear": 6740.6976, "RES": 722.9382375},
    "sSEP"          : {"ENS": 0, "CO2": 3.977508858, "CCGT": 7955.017715, "CL_PumpedStorage_Hydro": 391.8129212, "Hydro_UGH": 1157.794081, "Hydropower": 3.582374081, "Nuclear": 8736, "OL_PumpedStorage_Hydro": 3432.965319},
    "9n_PTDF"       : {"ENS": 0, "CO2": 0, "ESS": 3.942335903, "Gas": 7749.690835, "Nuclear": 1531.926522, "RES": 722.9382368},
    "9n_heat"       : {"ENS": 0, "CO2": 0.06158255634, "ESS": 534.2151275, "Gas": 2795.543714, "GasCHP": 205.2751878, "Nuclear": 6740.6976, "RES": 722.9382375},
    "9n_ELZ"        : {"ENS": 0, "CO2": 0, "ESS": 538.0400725, "Gas": 3130.857102, "Nuclear": 6740.6976, "RES": 722.9382375},
    "NG2030"        : {"ENS": 0, "CO2": 28.92070458, "CCGT": 17620.512, "Hard_Coal": 37974.41214, "Hydro": 50841.3555},
    "RTS-GMLC"      : {"ENS": 27.93503379, "CO2": 6.474189008, "Coal": 2898.614184, "NG": 6926.091727, "Nuclear": 3062.99136, "Oil": 98.98277593, "Storage": 66.01783399},
    "RTS-GMLC_Oper" : {"ENS": 0, "CO2": 14.41566423, "Coal": 3392.970481, "Hydro": 4645.8048, "NG": 25407.30421, "Nuclear": 3073.966564, "Storage": 47.00773603},
}


def _totals(mTEPES):
    """Energy not served, CO2 emissions and energy by technology of a solved model, weighted by the stage weight."""
    duration = {psn: mTEPES.pLoadLevelDuration[psn]() for psn in mTEPES.psn}
    technology = {g: gt for gt, g in mTEPES.t2g}
    totals = {"ENS": sum(mTEPES.vENS[p,sc,n,nd]() * duration[p,sc,n] for p,sc,n,nd in mTEPES.psnnd), "CO2": 0.0}
    for p,sc,n,g in mTEPES.psng:
        energy = mTEPES.vTotalOutput[p,sc,n,g]() * duration[p,sc,n]
        totals[technology[g]] = totals.get(technology[g], 0.0) + energy
        totals["CO2"] += energy * mTEPES.pEmissionRate[g] * 1e-3    # [MtCO2] = [GWh] * [tCO2/MWh] * 1e-3
    return totals


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system,expected_cost", [
    # 9n — minimal 9-node electricity case; reference for new cases per the openTEPES QA page.
    ("9n",        238.5141906543151),
    # sSEP — small Spanish system. Exercises the hydrogen sector (DemandHydrogen + NetworkHydrogen + 9 H2-related
    # generators) AND water-reservoir hydropower (7 reservoirs, reservoir maps, inflows/outflows/MaxVolume, pumped
    # hydro). pIndHydrogen / pIndHydroSystem code paths live here. It also offers a candidate solar farm, so a
    # binding CO2 cap is met by building rather than by shedding; 9n7y is the other case with candidate units.
    # 1457.889993652516 until sSEP gained a candidate solar farm and a hydrogen penalty above the cost of
    # producing hydrogen. The case now builds 5614.9 MW of the 8000 MW offered, 70.19 % of it, so this
    # number pins an investment decision as well as a dispatch. Before the candidate it was
    # 45085.415882683425, when the annual CO2 cap was still applied to a single week and 97 % of the
    # figure was the penalty on unserved energy, and 38573.44601930286 before the hydrogen reliability
    # cost was given its stage weight. 1256.097034021233 until the minimum up and down time constraints summed
    # the full window of UpTime/DwTime load levels instead of one fewer. A tightening, so the cost rises 0.001 %.
    ("sSEP",      1256.109040355552),
    # 9n_PTDF exercises the multi-level-header tables (VariableTTCFrw/Bck, VariablePTDF).
    ("9n_PTDF",   500.1114692260149),
    # 9n_heat exercises the heat-sector code path (pIndHeat=1). Added in PR #121.
    ("9n_heat",   234.5040485349081),
    # 9n_ELZ exercises the documented electrolyzer archetype on the minimal 9-node system: an ESS with electric
    # energy outflows, a storage buffer and a weekly outflow cycle. The hydrogen demand is expressed as the
    # electricity the electrolyzers must draw to make it, so the H2 network sector is off (pIndHydrogen=0) and
    # the hydrogen network path is covered by sSEP. Added in PR #128, changed to this archetype later.
    ("9n_ELZ",     242.89492215294186),
    # NG2030 — Nigeria 2030 baseline, multi-area state-level network (~37 nodes). Single-node mode active.
    pytest.param("NG2030", 1041.3415582681946, marks=pytest.mark.large),
    # RTS-GMLC — single-stage variant of the GMLC reference system; exercises ramp and min-up/down-time binaries.
    pytest.param("RTS-GMLC", 1091.0943444941825, marks=pytest.mark.large),
    # RTS-GMLC_Oper — the same system with investment switched off, so the operation-only path is covered on a case
    # with commitment binaries. About 30 s and 1.1 GB peak under this fixture, and reproducible across reruns.
    # 1902.3351794278512 until its 19 weekly hydro units kept their own inventory interval, 24 load levels instead of
    # one. A relaxation, so the cost falls 0.010 %. The two expansion cases do not move; the balance is slack there.
    pytest.param("RTS-GMLC_Oper", 1902.1380580752227, marks=pytest.mark.large),
    # RTS24 (single area of RTS-GMLC) shows HiGHS non-determinism — three identical runs returned 1107.185,
    # 1107.400, and 1110.174. Covered indirectly by RTS-GMLC; not parametrised here.
], indirect=["case_7d_system"])
def test_openTEPES_run(case_7d_system, expected_cost):
    """
    Parametrized test for running openTEPES with 7-day modification.
    Asserts that total system cost matches expected value, and so do the totals in EXPECTED_TOTALS.
    """
    print("Running test case:", case_7d_system["CaseName"])
    mTEPES = openTEPES_run(**case_7d_system)

    assert mTEPES is not None, "Model instance returned is None."

    actual_cost = pyo.value(mTEPES.eTotalSCost)
    print(f"Expected cost: {expected_cost:.5f}, Actual cost: {actual_cost:.5f}")

    np.testing.assert_approx_equal(actual_cost, expected_cost)

    totals = _totals(mTEPES)
    for name, expected in EXPECTED_TOTALS[case_7d_system["CaseName"]].items():
        assert totals[name] == pytest.approx(expected, rel=1e-6, abs=1e-6), f"{name}: {totals[name]} against {expected}"


# === 9n_ELZ: the electrolyzer archetype ===
#
# 9n_ELZ models its two electrolyzers the way the documentation defines the "Electrolyzer (ELZ)" unit type: an ESS
# with electric energy outflows, a storage buffer, and an outflow cycle longer than one hour. The hydrogen demand
# is expressed as the electricity the electrolyzers must draw to make it, so the H2 network sector is off here and
# the hydrogen network path is covered by sSEP instead.
#
# The four tests below pin the parts that make the archetype actually do something. Without them the case can keep
# solving and keep matching a cost while the storage quietly becomes dead weight, which is the failure mode these
# guard against.


def _electrolyzer_names(mTEPES):
    """Names of the electrolyzer units in a solved model."""
    return [el for el in mTEPES.el]


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n_ELZ"], indirect=["case_7d_system"])
def test_9n_ELZ_outflow_constraint_is_built(case_7d_system):
    """
    The energy-outflow constraint must exist.

    ``eEnergyOutflows`` is only written at load levels that are a whole multiple of the outflow cycle. If the cycle
    is longer than the horizon, no load level qualifies and the constraint is skipped everywhere, silently removing
    the electrolyzers' obligation to produce anything. The case would still solve, and the cost would simply fall to
    the one for a system with no electrolyzers at all, so nothing else in the suite would notice.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    outflow_constraints = [
        c for c in mTEPES.component_objects(pyo.Constraint)
        if c.name.startswith("eEnergyOutflows")
    ]
    assert outflow_constraints, "no eEnergyOutflows constraint was built at all"

    rows = sum(len(c) for c in outflow_constraints)
    assert rows > 0, (
        "eEnergyOutflows was built but has no rows, so the outflow cycle is longer than the horizon "
        "and the electrolyzers have no production obligation"
    )


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n_ELZ"], indirect=["case_7d_system"])
def test_9n_ELZ_energy_outflows_are_met(case_7d_system):
    """Over the horizon, each electrolyzer withdraws exactly the energy the case asks it to withdraw."""
    mTEPES = openTEPES_run(**case_7d_system)

    for el in _electrolyzer_names(mTEPES):
        withdrawn = sum(
            mTEPES.vEnergyOutflows[p, sc, n, es].value * mTEPES.pDuration[p, sc, n]()
            for p, sc, n, es in mTEPES.psnes if es == el
        )
        required = sum(
            mTEPES.pEnergyOutflows[p, sc, n, es]() * mTEPES.pDuration[p, sc, n]()
            for p, sc, n, es in mTEPES.psnes if es == el
        )
        assert required > 0.0, f"{el} has no outflow requirement, so the archetype is not being exercised"
        np.testing.assert_allclose(withdrawn, required, rtol=1e-6)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n_ELZ"], indirect=["case_7d_system"])
def test_9n_ELZ_electrolyzer_consumption_is_flexible(case_7d_system):
    """
    The electrolyzer must be free to choose when it draws its electricity, and must stay inside its buffer.

    This is the behaviour the archetype exists to provide: the outflow fixes how much energy is withdrawn over a
    cycle, not when it is drawn, so consumption should vary across the week rather than track a flat profile.

    Note this test does not assert the buffer actually fills. The 7-day fixture is exactly one weekly cycle, and
    within a single cycle the withdrawal is free to move too, so the electrolyzer can shift its charging without
    ever storing anything. Storage only becomes necessary to move energy between cycles, which needs a horizon
    longer than one week.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    for el in _electrolyzer_names(mTEPES):
        charge = [
            mTEPES.vESSTotalCharge[p, sc, n, es].value
            for p, sc, n, es in mTEPES.psnes if es == el
        ]
        inventory = [
            mTEPES.vESSInventory[p, sc, n, es].value
            for p, sc, n, es in mTEPES.psnes if es == el
        ]
        capacity = max(
            mTEPES.pMaxStorage[p, sc, n, es]()
            for p, sc, n, es in mTEPES.psnes if es == el
        )

        assert capacity > 0.0, f"{el} has no storage capacity"
        assert max(charge) > 0.0, f"{el} never consumes anything"
        assert max(charge) - min(charge) > 1e-6, (
            f"{el} draws a flat profile, so its consumption is not being shifted in time"
        )
        assert max(inventory) <= capacity + 1e-6, f"{el} inventory exceeds its storage capacity"
        assert min(inventory) >= -1e-6, f"{el} inventory goes negative"


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n_ELZ"], indirect=["case_7d_system"])
def test_9n_ELZ_electrolyzers_do_not_spill(case_7d_system):
    """
    An electrolyzer must not spill the electricity it consumes.

    With no storage and no outflows, the inventory balance is satisfied by sending the whole charge to
    ``vESSSpillage``, which carries no cost. The case still solves and the reported spillage equals every unit of
    electricity the electrolyzer drew. Real outflows give that energy somewhere to go, so spillage returns to zero.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    for el in _electrolyzer_names(mTEPES):
        spilled = sum(
            mTEPES.vESSSpillage[p, sc, n, es].value * mTEPES.pDuration[p, sc, n]()
            for p, sc, n, es in mTEPES.psnes if es == el
        )
        assert spilled == pytest.approx(0.0, abs=1e-6), f"{el} spills {spilled} GWh of the electricity it consumed"


# === Solve from a DuckDB input ===
#
# The DuckDB input backend is only tested at read time (input parity) elsewhere; no other test solves a model
# from a .duckdb. This writes the 7-day-trimmed 9n case to a .duckdb and solves straight from it, asserting the
# same total cost as the CSV run above, so the whole input -> model -> solve path through the DuckDB backend is
# covered. It reuses the case_7d_system fixture (which trims the CSV case and restores it afterwards); the .duckdb
# is written into the test's tmp dir, so the tracked example case is untouched.
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_openTEPES_run_from_duckdb(case_7d_system, tmp_path):
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "openTEPES_DuckDB"))
    from Tool_CSV_to_DuckDB import write_case

    case_dir = os.path.join(case_7d_system["DirName"], case_7d_system["CaseName"])
    db_path = write_case(case_dir, tmp_path / "9n.duckdb")

    mTEPES = openTEPES_run(str(tmp_path), db_path.name, case_7d_system["SolverName"], 0, 0)

    assert mTEPES is not None, "Model instance returned is None."
    actual_cost = pyo.value(mTEPES.eTotalSCost)
    np.testing.assert_approx_equal(actual_cost, 238.5141906543151)  # same reference as the CSV 9n run above


# === Parametrized multi-stage test (one representative week per stage) ===
#
# Covers the "representative stages" temporal-reduction pattern that the openTEPES QA page documents — i.e. each
# period is decomposed into N stages of K weeks each, with per-stage weight in the Stage table scaling the
# stage's costs back up to a full year. 9n7y is the canonical example named in QA.html.
#
# Feature coverage matrix (multi-stage block):
#
#   case        electricity   multi-year (dynamic)   multi-stage rolling   representative weeks
#   9n7y        ✓ losses      ✓ (7 periods 2020-2050) ✓ (13 stages × 4w)    ✓ (one week per stage)
#
@pytest.mark.solve
@pytest.mark.parametrize("case_multi_stage_system,expected_cost", [
    # 9n7y exercises the multi-stage rolling layout (13 stages per period × 7 periods), three days per stage.
    # 9047.829359499794 with one week per stage.
    pytest.param("9n7y", 4334.438483946065, marks=pytest.mark.large),
    # RTS-GMLC_6y stays out, and the measurement the earlier note asked for is why. Reading and configuring it costs
    # 5.3 GB and 85 s BEFORE the solve, and a solve peaked at 11.4 GB without finishing in seven minutes on a 24 GB
    # machine. Runners have 16 GB (14 GB on macOS), so it would sit near the ceiling or exceed it.
    #
    # No horizon trick fixes that, because the floor is reading the case, not solving it: the model is small at this
    # horizon, 546 load levels and 3276 (period, scenario, level) combinations, while the input is six periods of
    # full-year tables. Two further routes are closed. Dropping stages raises IndexError in openTEPES_InputData,
    # which sizes pDuration from the sets and indexes it positionally, so the Duration table has to stay a complete
    # Period x Scenario x LoadLevel grid; zeroing whole stages instead hits the pStorageTimeStep crash this fixture
    # exists to avoid. Zeroing four periods through pPeriodWeight is supported and does not help either, since
    # mTEPES.n keeps every load level any period still uses.
    #
    # Making this case run in CI needs a smaller case shipped as data, not a fixture. 9n7y covers the multi-stage
    # rolling layout; what stays uncovered is that layout at RTS-GMLC scale.
], indirect=["case_multi_stage_system"])
def test_openTEPES_run_multi_stage(case_multi_stage_system, expected_cost, monkeypatch):
    """
    Parametrized test for multi-stage cases, three days per stage.
    Asserts that total system cost matches expected value.

    HiGHS chooses the method here instead of using HiPO. On some Linux CI runners HiPO took 20 to 27 min on 9n7y
    and ended with model status Unknown and a cost 6e-3 MEUR too low (December 2026). Locally it solves in 20 s.
    The other solve tests still use HiPO.
    """
    monkeypatch.setenv("OTEPES_HIGHS_SOLVER", "choose")
    print("Running multi-stage test case:", case_multi_stage_system["CaseName"])
    mTEPES = openTEPES_run(**case_multi_stage_system)

    assert mTEPES is not None, "Model instance returned is None."

    actual_cost = pyo.value(mTEPES.eTotalSCost)
    print(f"Expected cost: {expected_cost:.5f}, Actual cost: {actual_cost:.5f}")

    np.testing.assert_approx_equal(actual_cost, expected_cost)


# === Classical L-shaped Benders compatibility test ===
#
# Reuses the single-stage 7-day fixture, parametrised on the 9n case (the only bundled case with a single
# candidate transmission line: Node_1 ↔ Node_4 dc1, FixedInvestmentCost=100). Solves the case as the joint
# LP via openTEPES_run, then runs L-shaped Benders on the same model and asserts both total costs match.
#
# This is a compatibility guard for the layered-architecture restructure: every future refactor must keep
# vNetworkInvest cleanly separable as a master decision and the rest of the model usable as an LP
# subproblem with valid duals on the fixing constraint. If a refactor breaks this, the test fails.
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_benders_lshaped_matches_joint_lp(case_7d_system):
    """L-shaped Benders on 9n must converge to the joint-LP total cost within 1e-4 relative tolerance."""
    mTEPES = openTEPES_run(**case_7d_system)
    joint_cost = float(pyo.value(mTEPES.eTotalSCost))

    result = lshaped(mTEPES, solver_name="highs", max_iter=20, tol=1e-4, verbose=False)

    print(f"Joint LP cost : {joint_cost:.6f} MEUR")
    print(f"Benders cost  : {result['total_cost']:.6f} MEUR  ({result['num_iterations']} iters, "
          f"{result['wall_clock_s']:.1f} s)")

    assert result["converged"], (
        f"Benders failed to converge within {result['num_iterations']} iterations "
        f"(history: {result['history']})"
    )
    rel_err = abs(result["total_cost"] - joint_cost) / max(abs(joint_cost), 1.0)
    assert rel_err < 1e-4, (
        f"Benders total cost diverges from joint LP by {rel_err:.2e} "
        f"(Benders={result['total_cost']:.6f}, joint={joint_cost:.6f})"
    )


# === Mode C hot-swap re-solve test ===
#
# Builds 9n once via openTEPES_run, then re-solves it under parameter overlays without rebuilding
# (openTEPES_ProblemSolvingResolve.resolve). An identity overlay must reproduce the from-build
# objective exactly: this is the Mode C parity guarantee, since the hot-swap path feeds the same
# mutable Param into the same constraint expressions as the build path — there is no separate
# "baked-in" code path. A +10% demand overlay must raise total cost, and restoring the baseline
# must return the objective to its original value (store_values reversibility).
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_c_resolve_demand_hot_swap(case_7d_system):
    """Mode C: re-solve 9n under demand overlays without rebuilding; identity == build, +10% > build."""
    mTEPES = openTEPES_run(**case_7d_system)
    base = mTEPES.vTotalSCost()

    identity = resolve(mTEPES, "highs", [{}])
    assert identity[0]["status"] == "optimal"
    assert identity[0]["total_cost_meur"] == pytest.approx(base, rel=1e-7)

    # Two overlays in one sweep: overlays must be independent (each applied relative to the
    # baseline, not to the previous overlay), so the empty second overlay must reproduce the
    # baseline cost even though the first overlay raised demand.
    sweep = resolve(mTEPES, "highs", [overlay_scaled(mTEPES, "pDemandElec", 1.10), {}], restore=True)
    assert sweep[0]["status"] == "optimal"
    assert sweep[0]["total_cost_meur"] > base
    assert sweep[1]["total_cost_meur"] == pytest.approx(base, rel=1e-7)

    restored = resolve(mTEPES, "highs", [{}])
    assert restored[0]["total_cost_meur"] == pytest.approx(base, rel=1e-7)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_c_resolve_reoptimises_investment(case_7d_system):
    """A demand rise in a Mode C sweep must move the investment plan, not just add unserved energy.

    The solve fixes the plan to read the duals; resolve releases it first. Without that release the line
    investment stays at its baseline value and the reported cost is too high (issue #148).
    """
    mTEPES = openTEPES_run(**case_7d_system)
    line = next(iter(mTEPES.vNetworkInvest))
    base_invest = mTEPES.vNetworkInvest[line]()

    resolve(mTEPES, "highs", [overlay_scaled(mTEPES, "pDemandElec", 1.5)], restore=False)
    assert mTEPES.vNetworkInvest[line]() > base_invest + 1e-3
    assert not any(mTEPES.vNetworkInvest[i].fixed for i in mTEPES.vNetworkInvest)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_c_resolve_rejects_unreachable_overlay(case_7d_system):
    """resolve refuses an overlay the built model does not read live, instead of swapping it silently.

    ``pEFOR`` is mutable but 9n has no generation candidates, so the adequacy constraint that reads it is
    skipped and no live constraint references it; a misspelt name is unreachable too. Both must raise rather
    than return an unchanged cost.
    """
    mTEPES = openTEPES_run(**case_7d_system)
    with pytest.raises(ValueError, match="does not read them live"):
        resolve(mTEPES, "highs", [{"pEFOR": mTEPES.pEFOR.extract_values()}])
    with pytest.raises(ValueError, match="does not read them live"):
        resolve(mTEPES, "highs", [{"pDemandElecc": {}}])


# === Mode C --warm-resolve parity test ===
#
# --warm-resolve routes Mode C through a persistent Gurobi solver (resolve_persistent): the model is exported
# once and each overlay pushes only the changed constraints, instead of re-exporting the whole model per
# overlay. It must return the SAME costs as the default non-persistent path. Both sides here run Gurobi, so
# the comparison isolates persistent-vs-not, not a solver difference. Skipped when Gurobi is unavailable, as
# the rest of the suite runs on HiGHS.
def _gurobi_unrestricted():
    """True only if Gurobi is importable AND its licence can solve past the size-limited (free) 2000-variable
    cap. openTEPES ships gurobipy, so CI has it but only a size-limited licence; the 9n solve here has ~500k
    variables, so this returns False on CI and the parity test skips rather than failing on the size limit.
    """
    try:
        import gurobipy as gp
        m = gp.Model()
        m.Params.OutputFlag = 0
        m.addVars(2500)   # over the 2000-variable size-limited cap
        m.optimize()
        return True
    except Exception:
        return False


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_c_resolve_warm_resolve_parity(case_7d_system, monkeypatch):
    """--warm-resolve (persistent Gurobi) must reproduce the default non-persistent Mode C costs on 9n."""
    if not _gurobi_unrestricted():
        pytest.skip("Gurobi with an unrestricted (non-size-limited) licence not available")

    mTEPES = openTEPES_run(**case_7d_system)
    overlays = [overlay_scaled(mTEPES, "pDemandElec", f) for f in (1.00, 1.05, 1.10)]

    monkeypatch.delenv("OTEPES_WARM_RESOLVE", raising=False)          # flag OFF: non-persistent baseline
    off = resolve(mTEPES, "gurobi", overlays, restore=True)

    # Spy on resolve_persistent so the flag-ON run is proven to take the persistent path; without this a flag
    # that silently did nothing would still pass the cost comparison.
    import openTEPES.openTEPES_ProblemSolvingResolve as _resolve_mod
    calls = {"n": 0}
    _real = _resolve_mod.resolve_persistent
    monkeypatch.setattr(_resolve_mod, "resolve_persistent",
                        lambda *a, **k: (calls.__setitem__("n", calls["n"] + 1), _real(*a, **k))[1])

    monkeypatch.setenv("OTEPES_WARM_RESOLVE", "1")                    # flag ON: -> resolve_persistent (barrier)
    on = resolve(mTEPES, "gurobi", overlays, restore=True)

    assert calls["n"] == 1, "the --warm-resolve flag did not route through resolve_persistent"
    assert [r["status"] for r in on] == ["optimal"] * len(overlays)
    for i, (base, warm) in enumerate(zip(off, on)):
        assert warm["total_cost_meur"] == pytest.approx(base["total_cost_meur"], rel=1e-6), (
            f"overlay {i}: warm-resolve cost {warm['total_cost_meur']} != baseline {base['total_cost_meur']}"
        )


# === Binary (MILP) investment test ===
#
# Every other case here solves the investment variables as a continuous relaxation, so no other test
# exercises an integer investment decision — the defining feature of an expansion-planning model. This
# switches on a binary network-investment decision: vNetworkInvest becomes a {0,1} build/don't-build
# variable on 9n's single candidate line (Node_1 <-> Node_4 dc1). The result differs from the continuous
# case (238.823 vs 238.514 MEUR) because the binary decision forces a full line build. It also guards the
# MIP dual recovery in ProblemSolving: a binary first solve must not ask HiGHS for duals it cannot give,
# and the fix-and-resolve LP pass must still produce the shadow prices the economic outputs need.
#
# Binary GENERATION investment (IndBinGenInvest on 9n7y, the only bundled case with generation candidates:
# CCGT_5..) is the natural companion, but 9n7y is multi-stage and the resulting MIP runs many minutes under
# HiGHS — too slow for CI. It is deferred until a small single-stage case with generation candidates exists;
# the binary network case below already covers the integer-investment code path and the MIP dual recovery.
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_binary,expected_cost", [
    ({"case": "9n", "multi_stage": False, "options": {"IndBinNetInvest": 1}}, 238.82295305023092),
], indirect=["case_7d_binary"])
def test_binary_investment(case_7d_binary, expected_cost):
    """A binary (MILP) investment decision solves and matches the expected total cost."""
    print("Running binary-investment test case:", case_7d_binary["CaseName"])
    mTEPES = openTEPES_run(**case_7d_binary)

    assert mTEPES is not None, "Model instance returned is None."

    actual_cost = pyo.value(mTEPES.eTotalSCost)
    print(f"Expected cost: {expected_cost:.5f}, Actual cost: {actual_cost:.5f}")

    np.testing.assert_approx_equal(actual_cost, expected_cost)


# === Mode A sweep-runner tests ===
#
# openTEPES_Runner.run drives many cases through openTEPES_run with a chosen backend (Mode A,
# RFC §4.1: each worker loads its own source, builds, solves, writes). The runner never returns
# the Pyomo model — that cannot cross a process boundary — so it reads back the per-case
# openTEPES_run_status_*.json and returns one summary dict per case, in input order, regardless of
# backend. A case that raises is captured as status="error" so one bad pathway does not lose the
# rest of the sweep.
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_a_runner_serial_parity(case_7d_system, tmp_path):
    """A single-case serial sweep reproduces a direct openTEPES_run cost and echoes the label."""
    d = case_7d_system
    base_model = openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], 0, 0)
    base_cost  = base_model.vTotalSCost()

    records = openTEPES_Runner.run(
        [openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "c1"), label="first")],
        d["SolverName"], mode="pre-build", backend="serial",
        pIndOutputResults=0, pIndLogConsole=0,
    )
    assert len(records) == 1
    assert records[0]["status"] == "optimal"
    assert records[0]["label"] == "first"
    assert records[0]["total_cost_meur"] == pytest.approx(base_cost, rel=1e-6)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_run_status_separates_solver_time_from_reading_and_building(case_7d_system, tmp_path):
    """solve_seconds counts only the solver. Reading, building, solving and writing add up to the run time."""
    import json
    d = case_7d_system
    openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], 0, 0, out_path=str(tmp_path))
    with open(tmp_path / f"openTEPES_run_status_{d['CaseName']}.json") as f:
        status = json.load(f)
    parts = [status[k] for k in ("read_seconds", "build_seconds", "solve_seconds", "output_seconds")]
    assert all(t >= 0 for t in parts)
    assert status["read_seconds"] > 0 and status["solve_seconds"] > 0
    assert sum(parts) == pytest.approx(status["total_seconds"], abs=0.05)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_out_path_receives_the_logs_and_the_case_directory_is_left_unchanged(case_7d_system, tmp_path):
    """With out_path, the version log and the solver log are written there, and nothing is added to the case directory."""
    d = case_7d_system
    case_dir = os.path.join(d["DirName"], d["CaseName"])
    out_dir  = tmp_path / "out"
    before = set(os.listdir(case_dir))
    openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], 0, 0, out_path=str(out_dir))
    assert set(os.listdir(case_dir)) == before
    assert (out_dir / f"openTEPES_version_{d['CaseName']}.log").is_file()
    assert list(out_dir.glob(f"openTEPES_{d['SolverName']}_{d['CaseName']}_*.log"))


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_a_runner_multi_case_and_error(case_7d_system, tmp_path):
    """A multi-case serial sweep preserves input order, isolates outputs, and captures a bad case."""
    d = case_7d_system
    cases = [
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "good1"), label="good1"),
        openTEPES_Cases.Case(str(tmp_path), "DOES_NOT_EXIST", out_path=str(tmp_path / "broken"), label="broken"),
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "good2"), label="good2"),
    ]
    records = openTEPES_Runner.run(cases, d["SolverName"], mode="pre-build", backend="serial",
                                   pIndOutputResults=0, pIndLogConsole=0)

    assert [r["label"] for r in records] == ["good1", "broken", "good2"]
    assert records[0]["status"] == "optimal"
    assert records[2]["status"] == "optimal"
    assert records[1]["status"] == "error"
    assert "error" in records[1]
    # The two good cases solved to the same cost from independent output directories.
    assert records[0]["total_cost_meur"] == pytest.approx(records[2]["total_cost_meur"], rel=1e-9)


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_the_sweep_command_solves_a_case_and_writes_duckdb_results(case_7d_system, tmp_path):
    """python -m openTEPES.openTEPES_Runner with --output-format duckdb writes a result DuckDB file, no result CSV,
    and the merged tables."""
    d = case_7d_system
    code = openTEPES_Runner.main([d["CaseName"], "--dir", d["DirName"], "--solver", d["SolverName"],
                                  "--out", str(tmp_path), "--output-format", "duckdb",
                                  "--aggregate-to", str(tmp_path / "sweep")])
    assert code == 0
    assert (tmp_path / d["CaseName"] / f"oT_Results_{d['CaseName']}.duckdb").is_file()
    assert not list((tmp_path / d["CaseName"]).glob("oT_Result_*.csv"))
    assert (tmp_path / "sweep" / "oT_Sweep.duckdb").is_file()

@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_a_runner_multiprocessing(case_7d_system, tmp_path):
    """The multiprocessing backend returns the same per-case summaries, in input order."""
    d = case_7d_system
    cases = [
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "w1"), label="w1"),
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "w2"), label="w2"),
    ]
    records = openTEPES_Runner.run(cases, d["SolverName"], mode="pre-build",
                                   backend="multiprocessing", n_workers=2,
                                   pIndOutputResults=0, pIndLogConsole=0)
    assert [r["label"] for r in records] == ["w1", "w2"]
    assert all(r["status"] == "optimal" for r in records)
    assert records[0]["total_cost_meur"] == pytest.approx(records[1]["total_cost_meur"], rel=1e-9)


# === Mode B — in-memory overlay sweep (RFC §4.2) ===
# openTEPES_Runner.run(mode="in-memory") reads the baseline case once into an InMemorySource, then
# runs every case from it through openTEPES_run(input_source=...). An empty (identity) overlay must
# reproduce the direct-build cost — it reads exactly the same baseline frames — proving the in-memory
# path is faithful to reading from disk. A +10% demand overlay must strictly raise total system cost.
@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_mode_b_runner_overlay_parity(case_7d_system, tmp_path):
    """Mode B: identity overlay == direct build cost; a +10% demand overlay raises it."""
    d = case_7d_system
    base_model = openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], 0, 0)
    base_cost = base_model.vTotalSCost()

    cases = [
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "identity"), label="identity"),
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "demand_110"),
                             label="demand_110", overlay={"Demand": 1.10}),
    ]
    records = openTEPES_Runner.run(cases, d["SolverName"], mode="in-memory", backend="serial",
                                   pIndOutputResults=0, pIndLogConsole=0)

    assert [r["label"] for r in records] == ["identity", "demand_110"]
    assert all(r["status"] == "optimal" for r in records)
    # The identity overlay reads the same baseline frames as a direct build → same cost.
    assert records[0]["total_cost_meur"] == pytest.approx(base_cost, rel=1e-6)
    # Scaling every demand value up by 10% strictly raises the total system cost.
    assert records[1]["total_cost_meur"] > records[0]["total_cost_meur"]


def test_runner_guards():
    """Unsupported modes/backends, a Mode-A overlay, and a Mode-B case without out_path are rejected before solving."""
    case = openTEPES_Cases.Case("dir", "case")
    # Mode A (pre-build) rejects an overlay — that is Mode B's input.
    with pytest.raises(NotImplementedError):
        openTEPES_Runner.run([openTEPES_Cases.Case("dir", "case", overlay={"Demand": 1.1})], "highs")
    # Unknown mode and unknown backend are rejected.
    with pytest.raises(ValueError):
        openTEPES_Runner.run([case], "highs", mode="hot-swap")
    with pytest.raises(ValueError):
        openTEPES_Runner.run([case], "highs", backend="dask")
    # Mode B needs a distinct out_path per case so results do not collide on the shared baseline dir.
    with pytest.raises(ValueError):
        openTEPES_Runner.run([case], "highs", mode="in-memory")


# === Result sink (DuckDB output) and sweep aggregate ===
# The .oT accessor on a DataFrame/Series routes a write through the process-active ResultSink
# (openTEPES_OutputResultsSink). With no active sink it is plain to_csv; with a "both" sink it
# also stores the same in-memory frame as one table in oT_Results_<case>.duckdb. aggregate()
# then stacks the cases of a sweep into one long table per result with a leading "case" column.

def test_sink_csv_only_matches_plain_to_csv(tmp_path):
    """With no active sink, frame.oT.write writes the same bytes as frame.to_csv."""
    assert get_active_sink() is None
    df = pd.DataFrame({"a": [1, 2], "b": [3.5, 4.5]})
    df.oT.write(str(tmp_path / "oT_Result_Foo_9n.csv"), sep=",")
    df.to_csv(str(tmp_path / "plain.csv"), sep=",")
    assert (tmp_path / "oT_Result_Foo_9n.csv").read_text() == (tmp_path / "plain.csv").read_text()


def test_sink_writes_duckdb_tables(tmp_path):
    """A 'both' sink writes the CSV and a per-case DuckDB whose tables match the CSVs."""
    import duckdb
    sink = ResultSink(str(tmp_path), "9n", fmt="both")
    set_active_sink(sink)
    try:
        df = pd.DataFrame({"a": [1, 2], "b": [3.5, 4.5]})
        df.oT.write(str(tmp_path / "oT_Result_Frame_9n.csv"), index=False, sep=",")
        pd.Series([5.0, 6.0], name="v").oT.write(str(tmp_path / "oT_Result_Ser_9n.csv"), sep=",")
    finally:
        sink.close()
        clear_active_sink()
    assert get_active_sink() is None
    assert (tmp_path / "oT_Result_Frame_9n.csv").exists()         # CSV still written
    con = duckdb.connect(sink.db_path, read_only=True)
    try:
        tables = sorted(t[0] for t in con.execute("SHOW TABLES").fetchall())
        assert tables == ["Frame", "Ser"]                         # case suffix stripped
        assert con.execute("SELECT count(*) FROM Frame").fetchone()[0] == 2
        assert [c[0] for c in con.execute("DESCRIBE Frame").fetchall()] == ["a", "b"]
    finally:
        con.close()


def _write_fake_case(dir_path, case, tables):
    dir_path.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(dir_path / f"oT_Result_{name}_{case}.csv", index=False)


def test_aggregate_stacks_csv_dirs(tmp_path):
    """aggregate over two CSV case dirs stacks each table with a leading case column."""
    _write_fake_case(tmp_path / "A", "caseA", {
        "CostSummary": pd.DataFrame({"Item": ["total"], "MEUR": [100.0]}),
        "GenInvest":   pd.DataFrame({"Gen": ["g1", "g2"], "MW": [10.0, 20.0]}),
    })
    _write_fake_case(tmp_path / "B", "caseB", {
        "CostSummary": pd.DataFrame({"Item": ["total"], "MEUR": [200.0]}),
        "GenInvest":   pd.DataFrame({"Gen": ["g1", "g2"], "MW": [11.0, 22.0]}),
    })
    out = tmp_path / "merged"
    merged = aggregate([str(tmp_path / "A"), str(tmp_path / "B")], out_path=str(out),
                       to="csv", labels=["caseA", "caseB"])

    assert set(merged) == {"CostSummary", "GenInvest"}
    cs = merged["CostSummary"]
    assert list(cs.columns)[0] == "case"
    assert sorted(cs["case"].unique()) == ["caseA", "caseB"]
    assert len(merged["GenInvest"]) == 4                          # 2 cases x 2 rows
    # Files on disk match the returned tables.
    assert (out / "oT_Sweep_CostSummary.csv").exists()
    assert len(pd.read_csv(out / "oT_Sweep_GenInvest.csv")) == 4


def test_aggregate_from_duckdb_union(tmp_path):
    """aggregate reads per-case DuckDB files (preferred over CSVs) and unions them."""
    import duckdb
    for case, mw in (("caseA", 10.0), ("caseB", 20.0)):
        d = tmp_path / case
        d.mkdir()
        sink = ResultSink(str(d), case, fmt="duckdb")
        set_active_sink(sink)
        try:
            pd.DataFrame({"Gen": ["g1"], "MW": [mw]}).oT.write(str(d / f"oT_Result_GenInvest_{case}.csv"), index=False)
        finally:
            sink.close()
            clear_active_sink()
        assert not (d / f"oT_Result_GenInvest_{case}.csv").exists()   # duckdb-only: no CSV

    out = tmp_path / "merged"
    merged = aggregate([str(tmp_path / "caseA"), str(tmp_path / "caseB")], out_path=str(out),
                       to="duckdb", labels=["caseA", "caseB"])
    gi = merged["GenInvest"]
    assert sorted(gi["case"].unique()) == ["caseA", "caseB"]
    assert sorted(gi["MW"]) == [10.0, 20.0]
    con = duckdb.connect(str(out / "oT_Sweep.duckdb"), read_only=True)
    try:
        assert con.execute("SELECT count(*) FROM GenInvest").fetchone()[0] == 2
    finally:
        con.close()


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_output_format_both_csv_parity(case_7d_system, tmp_path):
    """output_format='both' writes CSVs identical to a 'csv' run, plus a matching DuckDB."""
    import duckdb
    from openTEPES._output_parity_test import snapshot, compare_snapshots
    d = case_7d_system
    a = str(tmp_path / "csv")
    b = str(tmp_path / "both")
    openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], "Yes", "No", out_path=a, output_format="csv")
    openTEPES_run(d["DirName"], d["CaseName"], d["SolverName"], "Yes", "No", out_path=b, output_format="both")

    assert compare_snapshots(snapshot(a), snapshot(b)) == []      # CSVs byte-equal within tolerance

    db = os.path.join(b, f"oT_Results_{d['CaseName']}.duckdb")
    assert os.path.exists(db)
    con = duckdb.connect(db, read_only=True)
    try:
        n_tables = len(con.execute("SHOW TABLES").fetchall())
    finally:
        con.close()
    n_csv = len([f for f in os.listdir(b) if f.startswith("oT_Result_") and f.endswith(".csv")])
    assert n_tables == n_csv and n_tables > 10                    # one DuckDB table per result CSV


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_runner_output_format_and_aggregate(case_7d_system, tmp_path):
    """The runner solves two cases to DuckDB and merges them into one oT_Sweep set."""
    import duckdb
    d = case_7d_system
    cases = [
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "c1"), label="c1"),
        openTEPES_Cases.Case(d["DirName"], d["CaseName"], out_path=str(tmp_path / "c2"), label="c2"),
    ]
    merged_dir = str(tmp_path / "sweep")
    records = openTEPES_Runner.run(cases, d["SolverName"], mode="pre-build", backend="serial",
                                   pIndOutputResults=0, pIndLogConsole=0,
                                   output_format="both", aggregate_to=merged_dir)
    assert [r["status"] for r in records] == ["optimal", "optimal"]
    assert all(r["backend"] == "both" for r in records)          # status JSON records the format
    assert os.path.exists(os.path.join(str(tmp_path / "c1"), f"oT_Results_{d['CaseName']}.duckdb"))

    con = duckdb.connect(os.path.join(merged_dir, "oT_Sweep.duckdb"), read_only=True)
    try:
        # CostSummary is always written (min output suite); both cases must appear.
        labels = sorted(r[0] for r in con.execute('SELECT DISTINCT "case" FROM "CostSummary"').fetchall())
    finally:
        con.close()
    assert labels == ["c1", "c2"]


@pytest.mark.solve
def test_ac_case_solves_and_writes_its_results(tmp_path):
    """One AC case end to end on the solver CI actually has.

    Until this, no test in this file touched the AC model, so the whole end-to-end layer -- the writers, the output
    formats, the economic summary -- had never seen an AC run. That is how a crash in the AC result writer reached a
    pull request: the AC suite builds models and solves small ones, but nothing exercised this path.

    The piecewise variant is the one HiGHS can take. IndACModelType 0 is a second-order cone and 2 is non-linear, and
    HiGHS is an LP/MIP solver: it rejects both with 'does not support expressions of degree None'. A week of RTS-GMLC
    was measured for this slot and takes 9189 s, two and a half hours, against a thirty minute per-test timeout and on a
    machine faster than a runner. The nine-bus case at 24 hours takes about a second and covers the same writers.
    """
    case_name = "9n_AC"
    case_dir  = _private_case_copy(case_name, tmp_path)

    pDur = os.path.join(case_dir, f"oT_Data_Duration_{case_name}.csv")
    dur = pd.read_csv(pDur)
    dur.loc[24:, "Duration"] = 0
    dur.to_csv(pDur, index=False)

    # the annual RES energy target does not survive truncation: it would exceed the demand of the hours that remain
    pRes = os.path.join(case_dir, f"oT_Data_RESEnergy_{case_name}.csv")
    res = pd.read_csv(pRes)
    for col in res.columns[2:]:
        res[col] = 0.0
    res.to_csv(pRes, index=False)

    pOpt = os.path.join(case_dir, f"oT_Data_Option_{case_name}.csv")
    opt = pd.read_csv(pOpt)
    opt["IndACModelType"] = 1
    opt.to_csv(pOpt, index=False)

    # the fourth argument is pIndOutputResults: the writers are what this test is for, so they have to run
    mTEPES = openTEPES_run(str(tmp_path), case_name, "highs", 1, 0)

    assert mTEPES.pIndACPowerFlow() == 1
    assert mTEPES.vTotalSCost() == pytest.approx(0.5297399465, rel=1e-6)

    # the writers are the point of this test, so check they produced the AC results rather than only the cost
    written = [f for f in os.listdir(case_dir) if f.startswith("oT_Result_")]
    for expected in ("NetworkVoltageMagnitude", "NetworkFlowReactiveFrw", "ACPowerFlowResidual"):
        assert any(expected in f for f in written), f"the AC writers did not produce {expected}"


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_apply_investment_bounds_is_reusable_after_build(case_7d_system):
    """Mutating an investment-bound Param and re-applying it must move the variable bounds.

    Before ``apply_investment_bounds`` existed these Params were read only while the model was
    being built, so excluding a candidate from a portfolio sweep meant rebuilding the whole model.
    """
    from openTEPES.openTEPES_SettingUpVariables import apply_investment_bounds

    mTEPES = openTEPES_run(**case_7d_system)

    lc = list(mTEPES.plc)
    if not lc:
        pytest.skip("case has no candidate lines")
    key = lc[0]
    _, ni, nf, cc = key

    assert mTEPES.vNetworkInvest[key].ub > 0.0, "candidate should start available"

    # exclude the candidate the way a portfolio sweep would, then re-apply the bounds
    mTEPES.pNetUpInvest[ni, nf, cc] = 0
    apply_investment_bounds(mTEPES, mTEPES)
    assert mTEPES.vNetworkInvest[key].ub == 0.0, "bound not re-applied after mutating pNetUpInvest"

    # and it can be restored
    mTEPES.pNetUpInvest[ni, nf, cc] = 1
    apply_investment_bounds(mTEPES, mTEPES)
    assert mTEPES.vNetworkInvest[key].ub == 1.0


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9n"], indirect=["case_7d_system"])
def test_investment_bound_epsilon_excludes_and_zero_is_not_the_data_convention(case_7d_system):
    """A value below pEpsilon must exclude the candidate, and 0 must mean the same on a built model.

    This locks the asymmetry documented on ``apply_investment_bounds``: reading a case turns an
    ``InvestmentUp`` of 0 into 1.0, so 0 in the CSV means unrestricted, while 0 set on a built model
    means excluded. A sweep that carried the data convention across would silently leave every
    candidate available, and nothing would fail.
    """
    from openTEPES.openTEPES_SettingUpVariables import apply_investment_bounds

    mTEPES = openTEPES_run(**case_7d_system)
    lc = list(mTEPES.plc)
    if not lc:
        pytest.skip("case has no candidate lines")
    key = lc[0]
    _, ni, nf, cc = key

    # a value below pEpsilon snaps to zero, which excludes the candidate
    mTEPES.pNetUpInvest[ni, nf, cc] = 1e-9
    apply_investment_bounds(mTEPES, mTEPES)
    assert mTEPES.vNetworkInvest[key].ub == 0.0, "an epsilon upper bound should exclude the candidate"

    # and the snapping is idempotent, so a sweep may call this as often as it likes
    apply_investment_bounds(mTEPES, mTEPES)
    assert mTEPES.vNetworkInvest[key].ub == 0.0

    mTEPES.pNetUpInvest[ni, nf, cc] = 1
    apply_investment_bounds(mTEPES, mTEPES)
    assert mTEPES.vNetworkInvest[key].ub == 1.0


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9nH2"], indirect=["case_7d_system"])
def test_9nH2_hydrogen_chain_is_complete(case_7d_system):
    """
    The electrolyser, store and hydrogen-fired generator solve together and all reach the balance.

    cases/9nH2 is the only shipped case carrying all three, and each was absent from eBalanceH2 at some point: a
    turbine burning nothing, and a store unconnected to supply and demand. Hydrogen supply without electricity has
    no shipped reproduction; it is covered by the unit tests and by the balance terms exercised here.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    assert len(mTEPES.el),  "no electrolyser in 9nH2"
    assert len(mTEPES.h2p), "no hydrogen-fired generator in 9nH2"
    assert len(mTEPES.hs),  "no hydrogen storage in 9nH2"

    balances = [c for c in mTEPES.component_objects(pyo.Constraint) if c.name.startswith("eBalanceH2")]
    assert balances, "the hydrogen balance was not enforced"
    assert sum(len(c) for c in balances), "the hydrogen balance is empty"

    inventory = [c for c in mTEPES.component_objects(pyo.Constraint) if c.name.startswith("eH2Inventory")]
    assert inventory, "the hydrogen store carries no inventory constraint"

    final = [c for c in mTEPES.component_objects(pyo.Constraint) if c.name.startswith("eH2IniFinInventory")]
    assert final, "the hydrogen store is not returned to its initial level"


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9nH2"], indirect=["case_7d_system"])
def test_9nH2_turbine_is_charged_for_its_fuel(case_7d_system):
    """
    A hydrogen-fired generator must draw its fuel from the hydrogen balance.

    The consumption term is the only place the fuel is charged. Without it the unit generated electricity burning
    nothing, and the carrier balance held at any level of production.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    fuelled = [
        h2p for h2p in mTEPES.h2p
        if mTEPES.pProductionFunctionH2ToPower[h2p] > 0.0
    ]
    assert fuelled, "no hydrogen-fired generator carries a production function"


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9nH2"], indirect=["case_7d_system"])
def test_9nH2_hydrogen_demand_is_actually_served(case_7d_system):
    """The case has to be able to make the hydrogen it asks for.

    It could not: a 200 MW electrolyser at 49.02 kWh/kgH2 makes 4.08 tH2/h against a 20 tH2/h
    demand, so the HNS penalty was the whole objective. Every other test here is structural and
    passed throughout.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    pDur = lambda p, sc, n: mTEPES.pDuration[p, sc, n]()
    pDemand = sum(pDur(p, sc, n) * mTEPES.pDemandH2[p, sc, n, nd] for p, sc, n, nd in mTEPES.psnnd)
    # the hydrogen variables are rates in tH2/h, so every one of them is turned into tonnes here
    pNotServed = sum(pDur(p, sc, n) * (mTEPES.vH2NS[p, sc, n, nd]() or 0.0) for p, sc, n, nd in mTEPES.psnnd)

    assert pDemand > 0.0, "9nH2 should carry a hydrogen demand"
    assert pNotServed == pytest.approx(0.0, abs=1e-6), (
        f"{pNotServed:.1f} of {pDemand:.1f} tH2 unserved; the electrolyser cannot meet the demand")


@pytest.mark.solve
@pytest.mark.parametrize("case_7d_system", ["9nH2x"], indirect=["case_7d_system"])
def test_9nH2x_solves_and_closes_its_hydrogen_balance(case_7d_system):
    """Nothing solved 9nH2x, so it could have been broken with no sign of it.

    The hydrogen side is idle: no demand, and a 41 % round trip never pays. That is an economic
    outcome and is not pinned. Pinned instead: the case solves and its hydrogen balance closes.
    """
    mTEPES = openTEPES_run(**case_7d_system)

    pDur = lambda p, sc, n: mTEPES.pDuration[p, sc, n]()
    pMade = sum(pDur(p, sc, n) * mTEPES.vESSTotalCharge[p, sc, n, el]() / mTEPES.pProductionFunctionH2[el]
                for p, sc, n in mTEPES.psn for el in mTEPES.el if (p, el) in mTEPES.peh)
    pBurnt = sum(pDur(p, sc, n) * mTEPES.vTotalOutput[p, sc, n, h2p]() * mTEPES.pProductionFunctionH2ToPower[h2p]
                 for p, sc, n in mTEPES.psn for h2p in mTEPES.h2p if (p, h2p) in mTEPES.pg)
    # a variable the solve never touched reports None rather than 0.0. Every hydrogen variable is a
    # rate in tH2/h, so the hours of the load level turn it into the tonnes the balance is closed on
    pVal = lambda v, p, sc, n, k: pDur(p, sc, n) * (v[p, sc, n, k]() or 0.0)
    pIn = sum(pVal(mTEPES.vH2StorCharge, p, sc, n, hs)     for p, sc, n in mTEPES.psn for hs in mTEPES.hs)
    pOut = sum(pVal(mTEPES.vH2StorDischarge, p, sc, n, hs) for p, sc, n in mTEPES.psn for hs in mTEPES.hs)
    pDemand = sum(pDur(p, sc, n) * mTEPES.pDemandH2[p, sc, n, nd] for p, sc, n, nd in mTEPES.psnnd)
    pNotServed = sum(pVal(mTEPES.vH2NS, p, sc, n, nd) for p, sc, n, nd in mTEPES.psnnd)
    pExcess = sum(pVal(mTEPES.vH2Exc, p, sc, n, nd) for p, sc, n, nd in mTEPES.psnnd)

    assert pMade - pBurnt - pIn + pOut + pNotServed - pExcess - pDemand == pytest.approx(0.0, abs=1e-6), (
        "the hydrogen balance does not close over the horizon")
    assert pIn == pytest.approx(pOut, abs=1e-6), "the store does not return to its initial level"
