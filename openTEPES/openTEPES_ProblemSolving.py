"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - December 8, 2026
openTEPES.openTEPES_ProblemSolving — per-stage solve orchestrator.

Composes the three Layer 5.a primitives:

  * ``Persistent.setup_solver``       set up (or reuse) the solver instance; handles ``appsi_gurobi`` ``gurobi_persistent`` ``ncall`` lifecycle.
  * ``Tuning.apply_solver_options``   set per-solver option presets (Gurobi / CPLEX / HiGHS / GAMS).
  * ``DualExtraction.fix_for_duals``  fix integers + investments after the initial solve so the LP re-solve recovers shadow prices.
  * ``DualExtraction.collect_duals``  copy active-constraint duals into ``mTEPES.pDuals`` after the resolve.

The cost-reporting block at the end (printing investment / operation / reliability components per period and scenario) stays inline here for now;
it will move to Layer 6 ``results/`` in a follow-on PR. Behaviour is byte-identical to the pre-split ``openTEPES_ProblemSolving.py``
(verified by the full ``tests/test_run.py`` matrix).
"""
from __future__ import annotations

import logging
import os
import re
import time

import pyomo.environ as pyo
from pyomo.contrib.solver.common.util import NoFeasibleSolutionError
from pyomo.environ import Suffix
from pyomo.opt import TerminationCondition
from pyomo.util.infeasible import log_infeasible_constraints

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_ProblemSolvingDualExtraction import collect_duals, fix_for_duals
from .openTEPES_ProblemSolvingPersistent import prepare_for_resolve, setup_solver
from .openTEPES_ProblemSolvingTuning import apply_resolve_options, apply_solver_options
from .openTEPES_ProblemSolvingWarmSweep import fallback_if_stalled  # opt-in (default OFF)
from .openTEPES_ModelFormulationElectricity import ACConeWarmStart
from .openTEPES_OutputResultsSolution import load_solution


_DUALS_UNAVAILABLE = re.compile(r"Unable to retrieve attribute '(Pi|QCPi)'")


def _highs_status(Solver):
    """Name of the model status of the last HiGHS solve, for example 'kTimeLimit', or None for any other solver."""
    try:
        pStatus = Solver._solver_model.getModelStatus()
    except AttributeError:
        return None
    return getattr(pStatus, 'name', str(pStatus))


def _stopped_at_a_limit(Solver):
    """True if the last HiGHS solve stopped at its time, iteration or solution limit."""
    return _highs_status(Solver) in ('kTimeLimit', 'kIterationLimit', 'kSolutionLimit')


_HIGHS_TERMINATION = {'kInfeasible':            TerminationCondition.infeasible,
                      'kUnboundedOrInfeasible': TerminationCondition.infeasibleOrUnbounded,
                      'kTimeLimit':             TerminationCondition.maxTimeLimit,
                      'kIterationLimit':        TerminationCondition.maxIterations,
                      'kSolutionLimit':         TerminationCondition.maxIterations}


def _termination_without_solution(Solver, pError):
    """Termination condition of a solve that ended without a solution to load, or None if it cannot be told.

    Pyomo raises before ProblemSolving can read the termination condition when there is no solution to load: HiGHS
    raises NoFeasibleSolutionError, and the Gurobi shell interface raises "Cannot load a SolverResults object with bad
    status: aborted". For HiGHS the model status says why. The Gurobi shell interface keeps no results, so 'aborted'
    is returned: the solver stopped early, at a limit or on an interrupt, before it found a feasible solution.
    """
    if isinstance(pError, NoFeasibleSolutionError):
        return _HIGHS_TERMINATION.get(_highs_status(Solver))
    if isinstance(pError, ValueError) and 'bad status: aborted' in str(pError):
        return 'aborted'
    return None


def _solve_with_hipo_fallback(Solver, OptModel, **kwargs):
    """Solve, and if HiGHS's HiPO method returns no solution or one of unknown status, solve again and let HiGHS choose the method.

    HiPO, the interior point method of HiGHS 1.16, sometimes stops with "Internal error: NaN detected" on small LPs.
    HiGHS then reports a solve error and Pyomo raises NoFeasibleSolutionError. This happened now and then on the
    PTDF test in CI. The model itself is fine, so the stage is solved again with the "choose" method. A truly
    infeasible model fails the second solve as well, and that error is raised.

    HiPO can also stagnate and return a solution that HiGHS, after postsolve, marks as model status Unknown. On 9n7y
    this took 20 min on some Linux CI runners and gave a cost 6e-3 MEUR too low (issue #268). Pyomo raises nothing
    and loads that solution, so the status is checked here and the stage is solved again in the same way.
    """
    def _is_hipo():
        # Pyomo's HiGHS options object does not return set values through .get(), so test membership and index it
        pOptions = getattr(Solver, 'options', None)
        return pOptions is not None and 'solver' in pOptions and pOptions['solver'] == 'hipo'

    def _solve_with_choose():
        Solver.options['solver'] = 'choose'
        try:
            return Solver.solve(OptModel, **kwargs)
        finally:
            Solver.options['solver'] = 'hipo'

    try:
        pResults = Solver.solve(OptModel, **kwargs)
    except NoFeasibleSolutionError:
        if not _is_hipo():
            raise
        # A solve stopped by a limit is not a HiPO failure. Solving again would hit the same limit and double the time.
        if _stopped_at_a_limit(Solver):
            raise
        print('### WARNING: HiGHS (HiPO) returned no solution. Solving again and letting HiGHS choose the method.')
        return _solve_with_choose()
    if _is_hipo() and _highs_status(Solver) == 'kUnknown':
        print('### WARNING: HiGHS (HiPO) returned a solution of unknown status. Solving again and letting HiGHS choose the method.')
        return _solve_with_choose()
    return pResults


def _solve_without_duals_if_unavailable(Solver, OptModel, **kwargs):
    """Solve, and if the solver finds an optimum but cannot return its duals, solve again without asking for them.

    Gurobi solves a quadratically constrained model with the barrier method and then computes the duals from the KKT
    system (QCPDual). When the barrier solution is not accurate enough for that it says so -- "failed to compute QCP
    dual solution due to inaccurate barrier solution" -- and still reports the optimum. Pyomo then asks for the duals
    because the model carries a dual Suffix, gurobipy raises "Unable to retrieve attribute 'Pi'", and the run ended
    there with an optimal solution in hand. Only that error is caught, and only when a dual Suffix was attached: the
    Suffix is removed, the model is solved again, and the stage continues with no marginal prices, which every results
    writer already handles because the AC restoration pass and an unresolved MIP end the same way.
    """
    try:
        return _solve_with_hipo_fallback(Solver, OptModel, **kwargs)
    except Exception as e:
        if not (_DUALS_UNAVAILABLE.search(str(e)) and hasattr(OptModel, 'dual')):
            raise
        OptModel.del_component(OptModel.dual)
        print(f'### WARNING: the solver found an optimum but could not return its duals ({e}). Solving again without '
              f'them; the marginal prices of this stage are not reported.')
        return Solver.solve(OptModel, **kwargs)


def _record_termination(mTEPES, pTermination):
    """Keep the termination condition of every solve on the model, so the run status file can report what the solver said."""
    if not hasattr(mTEPES, 'pTerminationConditions'):
        mTEPES.pTerminationConditions = []
    mTEPES.pTerminationConditions.append(str(pTermination))


def restore_stage_costs(OptModel, mTEPES):
    """Restore the stored operation cost values to the variables, and update the total system cost accordingly.

    When each period and scenario is solved separately, its constraints are deactivated after its solve; however, its cost variables remain in the
    total system cost, and each subsequent solve sets them to zero. Restoring the stored values once all solves are complete provides every result
    writer with the cost of every period. After a joint solve, the stored values equal the variables and nothing changes.
    """
    pChanged = False
    for (pName,p,sc,n), pValue in getattr(mTEPES, 'pStageCostValues', {}).items():
        pVarData = getattr(OptModel, pName)[p,sc,n]
        if pVarData.value != pValue:
            pVarData.set_value(pValue, skip_validation=True)
            pChanged = True
    if pChanged:
        OptModel.vTotalSCost.set_value(pyo.value(OptModel.eTotalTCost.expr.args[1]), skip_validation=True)


def ProblemSolving(DirName, CaseName, SolverName, OptModel, mTEPES, pIndLogConsole, p, sc, st, ncall):
    # ---- Reload (--from-solution): the stored values stand in for the solve ----
    pSolution = getattr(mTEPES, 'pSolution', None)
    if pSolution is not None:
        if not pSolution.get('loaded'):
            load_solution(OptModel, mTEPES, pSolution)
            pSolution['loaded'] = True
        print(f"Solution loaded from file              ####  period {p}, scenario {sc}, stage {st}")
        return

    print("Problem solving                        ####", ncall)
    _path = getattr(mTEPES, 'pOutputPath', None) or os.path.join(DirName, CaseName)
    StartTime = time.time()

    FileName = f"{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}.log"

    # ---- The rectangular model started from the W-space cone of the same stage (IndACConeStart) ----
    if mTEPES.pIndACPowerFlow() == 3 and getattr(mTEPES, 'pIndACConeStart', None) is not None and mTEPES.pIndACConeStart():
        ACConeWarmStart(OptModel, mTEPES, DirName, CaseName, SolverName, pIndLogConsole, p, sc, st)

    # ---- Set up solver (persistent or one-shot) ----
    Solver = setup_solver(OptModel, SolverName, FileName, ncall, mTEPES)
    solver_options = apply_solver_options(Solver, SolverName, FileName, ncall, mTEPES)

    # ---- Decide whether to attach the dual Suffix before the initial solve ----
    # Only a pure-LP model can return duals from its first solve, so the Suffix is attached up front only when there is no unfixed integer/binary variable.
    # A MIP gets its duals later, from the fix-and-resolve LP pass below. The variable's value is deliberately NOT checked here: before the first solve every
    # value is None, so an investment MIP (whose binary variables have no starting value) would otherwise look like an LP, get the Suffix, and crash when HiGHS
    # is asked for duals it does not have for a MIP. Unit-commitment MIPs hid this because their binary variables are given starting values.
    # Only existence matters, so any() stops at the first unfixed integer/binary variable instead of counting them across the whole model.
    pHasUnfixedIntegerVars = any(not var.is_continuous() and not var.is_fixed() for var in OptModel.component_data_objects(pyo.Var, active=True, descend_into=True))
    if not pHasUnfixedIntegerVars:
        OptModel.dual = Suffix(direction=Suffix.IMPORT_EXPORT)

    # ---- Initial solve ----
    if SolverName == "gams":
        SolverResults = Solver.solve(OptModel, tee=True, report_timing=True, symbolic_solver_labels=False,
                                     add_options=solver_options, logfile=FileName)
    elif SolverName == "gurobi_persistent":
        _solve_kwargs = dict(tee=True, report_timing=True, warmstart=True,
                             keepfiles=False, load_solutions=True, save_results=False)
        SolverResults = Solver.solve(OptModel, **_solve_kwargs)
        # opt-in (default OFF): if a capped warm-simplex stage-loop re-solve stalled, redo with barrier.
        SolverResults = fallback_if_stalled(Solver, OptModel, SolverName, ncall, SolverResults, _solve_kwargs)
    else:
        _solve_kwargs = dict(tee=True, report_timing=True)
        try:
            SolverResults = _solve_without_duals_if_unavailable(Solver, OptModel, **_solve_kwargs)
            SolverResults = fallback_if_stalled(Solver, OptModel, SolverName, ncall, SolverResults, _solve_kwargs)
        except (NoFeasibleSolutionError, ValueError) as pError:
            pTermination = _termination_without_solution(Solver, pError)
            if pTermination is None:
                raise
            SolverResults = None

    if SolverResults is not None:
        pTermination = SolverResults.solver.termination_condition
    print("Termination condition: ", pTermination)
    _record_termination(mTEPES, pTermination)
    if pTermination in (TerminationCondition.infeasible, TerminationCondition.infeasibleOrUnbounded):
        logging.basicConfig(filename=f"{_path}/openTEPES_infeasibilities_{CaseName}_{p}_{sc}_{st}.log", level=logging.INFO)
        log_infeasible_constraints(OptModel, log_expression=True, log_variables=True)
        pWhat = 'infeasible' if pTermination == TerminationCondition.infeasible else 'infeasible or unbounded'
        raise ValueError(f"### Problem {pWhat} for period {p}, scenario {sc}, stage {st}")
    if pTermination == 'aborted':
        raise ValueError(f"### Solver stopped before it found a feasible solution for period {p}, scenario {sc}, stage {st}, "
                         f"at a limit or on an interrupt (status 'aborted'). The problem was not found infeasible; see the solver log.")
    # A limit says nothing about feasibility: the solver ran out of time or iterations before it finished. The run still
    # stops, as it did before, but the message names the limit and no infeasibility log is written.
    if pTermination in (TerminationCondition.maxTimeLimit, TerminationCondition.maxIterations):
        pLimit = 'time' if pTermination == TerminationCondition.maxTimeLimit else 'iteration'
        raise ValueError(f"### Solver stopped at its {pLimit} limit before solving the problem for period {p}, scenario {sc}, stage {st}. "
                         f"The problem was not found infeasible; raise the limit or relax the solver tolerances.")

    # ---- Fix integers + investments; re-solve as LP to recover duals ----
    nUnfixedVars = fix_for_duals(OptModel, mTEPES, p, sc)

    if nUnfixedVars > 0:
        print("Problem solving with fixed investments ####", ncall)
        ncall += 1
        prepare_for_resolve(OptModel, Solver, SolverName)
        apply_resolve_options(Solver, SolverName)

        OptModel.dual = Suffix(direction=Suffix.IMPORT_EXPORT)
        if SolverName == "gurobi_persistent":
            SolverResults = Solver.solve(OptModel, tee=True, report_timing=True, warmstart=True,
                                         keepfiles=False, load_solutions=True, save_results=False)
        else:
            SolverResults = _solve_without_duals_if_unavailable(Solver, OptModel, tee=True, report_timing=True)
        _record_termination(mTEPES, SolverResults.solver.termination_condition)

    # ---- Collect duals into mTEPES.pDuals (used by MarginalResults / EconomicResults) ----
    collect_duals(OptModel, mTEPES)

    # save values of each stage WITHOUT fixing the variables: they stay free for later solves, and the stage-solve values are kept on
    # mTEPES.pStageCostValues keyed by (cost variable name, p, sc, n), accumulated across stages like mTEPES.pDuals. Every cost variable in the
    # total system cost is kept, including the hydrogen source cost and the AC penalties, since restore_stage_costs writes them all back
    pStageCostVars = [OptModel.vTotalGCost, OptModel.vTotalCCost, OptModel.vTotalECost, OptModel.vTotalNCost, OptModel.vTotalRElecCost]
    if mTEPES.pIndHydrogen():
        pStageCostVars.append(OptModel.vTotalRH2Cost)
        pStageCostVars.append(OptModel.vTotalH2SrcCost)
    if mTEPES.pIndHeat():
        pStageCostVars.append(OptModel.vTotalRHeatCost)
    for pName in ('vTotalNPenalty', 'vTotalVPenalty'):
        if hasattr(OptModel, pName):
            pStageCostVars.append(getattr(OptModel, pName))
    if not hasattr(mTEPES, 'pStageCostValues'):
        mTEPES.pStageCostValues = {}
    for n in mTEPES.n:
        for Var in pStageCostVars:
            mTEPES.pStageCostValues[Var.name,p,sc,n] = Var[p,sc,n]()

    SolvingTime = time.time() - StartTime
    mTEPES.pSolveSeconds = getattr(mTEPES, 'pSolveSeconds', 0.0) + SolvingTime

    # ---- Cost-summary report (stays inline; moves to Layer 6 results/ in a follow-on PR) ----
    print            ('  Total system                 cost [MEUR] ', OptModel.vTotalSCost(), ' Constraints', OptModel.model().nconstraints(), ' Variables', OptModel.model().nvariables()-mTEPES.nFixedVariables+1, ' Seconds', round(SolvingTime))
    pBound = getattr(mTEPES, 'pACConeBound', {}).get((p, sc, st))
    if pBound is not None and OptModel.vTotalSCost():
        pCost = OptModel.vTotalSCost()
        print(f'  AC cone lower bound          cost [MEUR]  {pBound:.6f}  gap {100.0 * (pCost - pBound) / abs(pCost):.3f} % of the exact cost')
    if mTEPES.NoRepetition == 1:
        pScenFactor = {(pp,scc): mTEPES.pDiscountedWeight[pp] * mTEPES.pScenProb[pp,scc]() for pp,scc in mTEPES.ps}
        for pp,scc in mTEPES.ps:
            print    (f'***** Period: {pp}, Scenario: {scc}, Stage: {st} ******')
            # the second addend over mTEPES.bc was dropped: OptModel.vGenerationInvestHeat does not exist, and it would double count in any
            # case, because mTEPES.eb = mTEPES.gc | mTEPES.bc (openTEPES_DataConfiguration.py) and vGenerationInvest is indexed over peb,
            # so the sum below already covers the candidate boilers
            print    ('  Total generation  investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum(                                        OptModel.xGenInvestCost   [pp,eb      ]() for eb       in mTEPES.eb if (pp,eb)       in mTEPES.peb))
            print    ('  Total generation  retirement cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum((mTEPES.pGenRetireCost   [gd      ]   -
                                                                                                         mTEPES.pGenOMFixedCost  [gd      ])  * OptModel.vGenerationRetire[pp,gd      ]() for gd       in mTEPES.gd if (pp,gd)       in mTEPES.pgd))
            if mTEPES.pIndHydroTopology() and mTEPES.rn:
                print('  Total reservoir   investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum(mTEPES.pRsrInvestCost    [rc      ]   * OptModel.vReservoirInvest [pp,rc      ]() for rc       in mTEPES.rn if (pp,rc)       in mTEPES.prc))
            else:
                print('  Total reservoir   investment cost [MEUR] ', 0.0)
            print    ('  Total network     investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum(mTEPES.pNetFixedCost     [ni,nf,cc]   * OptModel.vNetworkInvest   [pp,ni,nf,cc]() for ni,nf,cc in mTEPES.lc if (pp,ni,nf,cc) in mTEPES.plc))
            if mTEPES.pIndHydrogen()      and mTEPES.pc:
                print('  Total H2   pipe   investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum(mTEPES.pH2PipeFixedCost  [ni,nf,cc]   * OptModel.vH2PipeInvest    [pp,ni,nf,cc]() for ni,nf,cc in mTEPES.pc if (pp,ni,nf,cc) in mTEPES.ppc))
            else:
                print('  Total H2   pipe   investment cost [MEUR] ', 0.0)
            if mTEPES.pIndHeat()          and mTEPES.hc:
                print('  Total heat pipe   investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * sum(mTEPES.pHeatPipeFixedCost[ni,nf,cc]   * OptModel.vHeatPipeInvest  [pp,ni,nf,cc]() for ni,nf,cc in mTEPES.hc if (pp,ni,nf,cc) in mTEPES.phc))
            else:
                print('  Total heat pipe   investment cost [MEUR] ', 0.0)
            if mTEPES.pIndACPowerFlow() and (mTEPES.shc or mTEPES.sqc):
                print('  Total reactive    investment cost [MEUR] ', mTEPES.pDiscountedWeight[pp] * (sum(mTEPES.pShuntFixedCost[sh] * OptModel.vShuntInvest[pp,sh]() for sh in mTEPES.shc if (pp,sh) in mTEPES.pshc) +
                                                                                                    sum(mTEPES.pSynchFixedCost[sq] * OptModel.vSynchInvest[pp,sq]() for sq in mTEPES.sqc if (pp,sq) in mTEPES.psqc)))
            print    ('  Total generation  operation  cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalGCost      [pp,scc,n    ]() for n        in mTEPES.n ))
            print    ('  Total consumption operation  cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalCCost      [pp,scc,n    ]() for n        in mTEPES.n ))
            print    ('  Total emission               cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalECost      [pp,scc,n    ]() for n        in mTEPES.n ))
            print    ('  Total network losses penalty cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalNCost      [pp,scc,n    ]() for n        in mTEPES.n ))
            print    ('  Total reliability electr     cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalRElecCost  [pp,scc,n    ]() for n        in mTEPES.n ))
            if mTEPES.pIndHydrogen():
                print('  Total reliability hydrogen   cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalRH2Cost    [pp,scc,n    ]() for n        in mTEPES.n ))
            if mTEPES.pIndHeat():
                print('  Total reliability heat       cost [MEUR] ',                                       sum(pScenFactor         [pp,scc  ] * OptModel.vTotalRHeatCost  [pp,scc,n    ]() for n        in mTEPES.n ))
    else:
        pScenFactor = {(p,sc): mTEPES.pDiscountedWeight[p] * mTEPES.pScenProb[p,sc]() for p,sc in mTEPES.ps}
        print        (f'***** Period: {p}, Scenario: {sc}, Stage: {st} ******')
        # same as above: the mTEPES.bc addend used a variable that does not exist and would have double counted the candidate boilers,
        # which mTEPES.eb already contains
        print        ('  Total generation  investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum(                                        OptModel.xGenInvestCost   [p,eb        ]() for eb       in mTEPES.eb if (p,eb)       in mTEPES.peb))
        print        ('  Total generation  retirement cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum((mTEPES.pGenRetireCost   [gd      ]   -
                                                                                                         mTEPES.pGenOMFixedCost  [gd      ])  * OptModel.vGenerationRetire[p,gd        ]() for gd       in mTEPES.gd if (p,gd)       in mTEPES.pgd))
        if mTEPES.pIndHydroTopology() and mTEPES.rn:
            print    ('  Total reservoir   investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum(mTEPES.pRsrInvestCost    [rc      ]   * OptModel.vReservoirInvest [p,rc        ]() for rc       in mTEPES.rn if (p,rc)       in mTEPES.prc))
        else:
            print    ('  Total reservoir   investment cost [MEUR] ', 0.0)
        print        ('  Total network     investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum(mTEPES.pNetFixedCost     [ni,nf,cc]   * OptModel.vNetworkInvest   [p,ni,nf,cc  ]() for ni,nf,cc in mTEPES.lc if (p,ni,nf,cc) in mTEPES.plc))
        if mTEPES.pIndHydrogen()      and mTEPES.pc:
            print    ('  Total H2   pipe   investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum(mTEPES.pH2PipeFixedCost  [ni,nf,cc]   * OptModel.vH2PipeInvest    [p,ni,nf,cc  ]() for ni,nf,cc in mTEPES.pc if (p,ni,nf,cc) in mTEPES.ppc))
        else:
            print    ('  Total H2   pipe   investment cost [MEUR] ', 0.0)
        if mTEPES.pIndHeat()          and mTEPES.hc:
            print    ('  Total heat pipe   investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * sum(mTEPES.pHeatPipeFixedCost[ni,nf,cc]   * OptModel.vHeatPipeInvest  [p,ni,nf,cc  ]() for ni,nf,cc in mTEPES.hc if (p,ni,nf,cc) in mTEPES.phc))
        else:
            print    ('  Total heat pipe   investment cost [MEUR] ', 0.0)
        if mTEPES.pIndACPowerFlow() and (mTEPES.shc or mTEPES.sqc):
            print    ('  Total reactive    investment cost [MEUR] ', mTEPES.pDiscountedWeight[p]  * (sum(mTEPES.pShuntFixedCost[sh] * OptModel.vShuntInvest[p,sh]() for sh in mTEPES.shc if (p,sh) in mTEPES.pshc) +
                                                                                                    sum(mTEPES.pSynchFixedCost[sq] * OptModel.vSynchInvest[p,sq]() for sq in mTEPES.sqc if (p,sq) in mTEPES.psqc)))
        print        ('  Total generation  operation  cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalGCost      [p,sc,n      ]() for n        in mTEPES.n ))
        print        ('  Total consumption operation  cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalCCost      [p,sc,n      ]() for n        in mTEPES.n ))
        print        ('  Total emission               cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalECost      [p,sc,n      ]() for n        in mTEPES.n ))
        print        ('  Total network losses penalty cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalNCost      [p,sc,n      ]() for n        in mTEPES.n ))
        print        ('  Total reliability electr     cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalRElecCost  [p,sc,n      ]() for n        in mTEPES.n ))
        if mTEPES.pIndHydrogen()      and mTEPES.pc:
            print    ('  Total reliability H2         cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalRH2Cost    [p,sc,n      ]() for n        in mTEPES.n ))
        if mTEPES.pIndHeat()          and mTEPES.hc:
            print    ('  Total reliability heat       cost [MEUR] ',                                       sum(pScenFactor         [p,sc    ] * OptModel.vTotalRHeatCost  [p,sc,n      ]() for n        in mTEPES.n ))

    # Adding SolverResults to mTEPES
    mTEPES.SolverResults = SolverResults
