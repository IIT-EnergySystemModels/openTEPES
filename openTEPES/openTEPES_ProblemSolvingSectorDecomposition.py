"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - December 1, 2026
"""

import math
import os
import time
import psutil
import pandas as pd
from   collections   import defaultdict
from   pyomo.environ import ConcreteModel, Set, RangeSet, Var, NonNegativeReals, Reals, Constraint, ConstraintList, Objective, minimize, Suffix
from   pyomo.opt     import SolverFactory
# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_ProblemSolving import ProblemSolving


def SectorDecomposition(DirName, CaseName, SolverName, OptModel, mTEPES, pIndLogConsole, p, sc, st):
    print('Sector Benders decomposition           ****')
    _path = getattr(mTEPES, 'pOutputPath', None) or os.path.join(DirName, CaseName)

    # function-entry instant, on its own name: StartTime is reset by every LP-writing and solving phase inside the loop, so the final total must not read it
    FuncStartTime = time.time()

    n2list = list(mTEPES.n2)

    # Benders tolerance
    pBdTol = 1e-4

    # export Benders iterations
    pBdConvergenceFile     = os.path.join(_path, f'openTEPES_{SolverName}_BendersConvergence_{CaseName}.csv')

    # export sector Benders cuts at the end
    pSectorProxyRows = []
    pSectorProxyFile       = os.path.join(_path, f'oT_Result_SectorProxy_{CaseName}.csv')
    pSectorProxyPeriodFile = os.path.join(_path, f'oT_Result_SectorProxyPerPeriod_{CaseName}.csv')

    # generators to technology (g2t)
    g2t = defaultdict(set)
    for gt,g in mTEPES.t2g:
        g2t[gt].add(g)

    # node of each electrolyzer (n2l): el -> nd; a plain dict because the eBalance dual keys need THE single node of the unit
    n2l = {}
    for nd,g in mTEPES.n2g:
        if g in mTEPES.el and g not in n2l:
            n2l[g] = nd

    # generators to area (a2e)
    a2e = defaultdict(set)
    e2a = defaultdict(set)
    for ar,g in mTEPES.a2g:
        if g in mTEPES.el:
            a2e[g].add(ar); e2a[ar].add(g)

    # generators of each technology present in each period (depends only on (p,gt)): computed ONCE instead of once per (p,sc,n,gt) tuple per Benders iteration
    pTechGens = {(pp,gt): [g for g in g2t[gt] if (pp,g) in mTEPES.pg] for pp in mTEPES.p for gt in mTEPES.gt}
    sPSNGT    = [(pp,scc,n,gt) for pp,scc,n,gt in mTEPES.psngt if pTechGens[pp,gt]]

    mMaster = ConcreteModel('Master problem')
    # maximum number of Benders iterations
    if len(mTEPES.psnel) == 0:
        mMaster.itBd = RangeSet(1)
    else:
        # mMaster.itBd = RangeSet(int(len(mTEPES.psnel)/20))
        mMaster.itBd = RangeSet(200)
    mMaster.itMst = Set(doc='iterations')

    mMaster.vTotalSCost     = Var(                within=Reals,            doc='total system cost [MEUR]'                 )
    mMaster.vTheta          = Var(                within=Reals,            doc='total system cost [MEUR]'                 )

    mMaster.vTotalOutput    = Var(mTEPES.psnel,   within=NonNegativeReals, doc='total output of the unit [GW]'            )
    mMaster.vESSTotalCharge = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS total charge power [GW]'              )
    mMaster.vCharge2ndBlock = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS       charge power [GW]'              )
    mMaster.vESSReserveUp   = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS upward   operating reserve [GW]'      )
    mMaster.vESSReserveDown = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS downward operating reserve [GW]'      )
    mMaster.vEnergyOutflows = Var(mTEPES.psnel,   within=NonNegativeReals, doc='scheduled outflows of all ESS units [GW]' )
    mMaster.vESSInventory   = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS inventory [GWh]'                      )
    mMaster.vIniInventory   = Var(mTEPES.psnel,   within=NonNegativeReals, doc='initial inventory for ESS candidate [GWh]')
    mMaster.vESSSpillage    = Var(mTEPES.psnel,   within=NonNegativeReals, doc='ESS spillage  [GWh]'                      )

    # one pass over psnel: the eleven bound-setting comprehensions and the three per-tuple loops below traversed the same set fourteen times
    # the loop variables are pp,scc (not p,sc) on purpose: p,sc are the function arguments and are used later to name log/lp files and the ProblemSolving call
    pAccEnergyOutflows = defaultdict(float)
    for pp,scc,n,el in mTEPES.psnel:
        pMaxPower  = mTEPES.pMaxPowerElec     [pp,scc,n,el]
        pMaxChg    = mTEPES.pMaxCharge        [pp,scc,n,el]
        pMaxChg2nd = mTEPES.pMaxCharge2ndBlock[pp,scc,n,el]
        pMinStg    = mTEPES.pMinStorage       [pp,scc,n,el]
        pMaxStg    = mTEPES.pMaxStorage       [pp,scc,n,el]()
        mMaster.vTotalOutput   [pp,scc,n,el].setub(pMaxPower                              )
        mMaster.vTotalOutput   [pp,scc,n,el].setlb(mTEPES.pMinPowerElec     [pp,scc,n,el])
        mMaster.vESSTotalCharge[pp,scc,n,el].setub(pMaxChg                                )
        mMaster.vCharge2ndBlock[pp,scc,n,el].setub(pMaxChg2nd                             )
        mMaster.vESSReserveUp  [pp,scc,n,el].setub(pMaxChg2nd                             )
        mMaster.vESSReserveDown[pp,scc,n,el].setub(pMaxChg2nd                             )
        mMaster.vEnergyOutflows[pp,scc,n,el].setub(mTEPES.pMaxCapacity      [pp,scc,n,el])
        mMaster.vESSInventory  [pp,scc,n,el].setlb(pMinStg                                )
        mMaster.vESSInventory  [pp,scc,n,el].setub(pMaxStg                                )
        mMaster.vIniInventory  [pp,scc,n,el].setlb(pMinStg                                )
        mMaster.vIniInventory  [pp,scc,n,el].setub(pMaxStg                                )
        # if no max power, no total output
        if pMaxPower  == 0.0:
            mMaster.vTotalOutput     [pp,scc,n,el].fix( 0.0)
        # ESS with no charge capacity
        if pMaxChg    == 0.0:
            mMaster.vESSTotalCharge  [pp,scc,n,el].fix( 0.0)
        # ESS with no charge capacity and no inflows can't produce
        if mTEPES.pTotalMaxCharge[el] == 0.0 and mTEPES.pTotalEnergyInflows[el] == 0.0:
            mMaster.vTotalOutput     [pp,scc,n,el].fix( 0.0)
            mMaster.vOutput2ndBlock  [pp,scc,n,el].fix( 0.0)
            mMaster.vReserveUp       [pp,scc,n,el].fix( 0.0)
            mMaster.vReserveDown     [pp,scc,n,el].fix( 0.0)
            mMaster.vESSSpillage     [pp,scc,n,el].fix( 0.0)
            mMaster.vESSInventory    [pp,scc,n,el].fix( 0.0)
        if pMaxChg2nd == 0.0:
            mMaster.vCharge2ndBlock  [pp,scc,n,el].fix( 0.0)
        if pMaxChg2nd == 0.0 or mTEPES.pIndOperReserveCon[el]:
            mMaster.vESSReserveUp    [pp,scc,n,el].fix( 0.0)
            mMaster.vESSReserveDown  [pp,scc,n,el].fix( 0.0)
        if pMaxStg    == 0.0:
            mMaster.vESSInventory    [pp,scc,n,el].fix( 0.0)
        # if no operating reserve is required, no variables are needed
        for ar in a2e[el]:
            if mTEPES.pOperReserveUp   [pp,scc,n,ar] ==  0.0:
                mMaster.vESSReserveUp  [pp,scc,n,el].fix(0.0)
            if mTEPES.pOperReserveDw   [pp,scc,n,ar] ==  0.0:
                mMaster.vESSReserveDown[pp,scc,n,el].fix(0.0)
        # accumulate per electrolyzer for the energy-outflows fixing below
        pAccEnergyOutflows[el] += mTEPES.pEnergyOutflows[pp,scc,n,el]()
    # if there are no energy outflows, no variable is needed
    for el in mTEPES.el:
        if pAccEnergyOutflows[el] == 0.0:
            for pp,scc,n in mTEPES.psn:
                if (pp,el) in mTEPES.peh:
                    mMaster.vEnergyOutflows[pp,scc,n,el].fix(0.0)

    def eTotalSCost(mMaster):
        return mMaster.vTotalSCost
    mMaster.eTotalSCost = Objective(rule=eTotalSCost, sense=minimize, doc='total system cost [MEUR]')

    def eTotalTCost(mMaster):
        return mMaster.vTotalSCost == mMaster.vTheta
    mMaster.eTotalTCost = Constraint(rule=eTotalTCost, doc='total system cost [MEUR]')

    def eBd_Cuts(mMaster, itMst):
        return mMaster.vTheta - pTotalSCost_it[itMst] >= - sum(pESSTotalChargeMarginal_it[itMst,p,sc,n,el] * (pESSTotalCharge[itMst,p,sc,n,el] - mMaster.vESSTotalCharge[p,sc,n,el]) for p,sc,n,el in mTEPES.psnel)
    mMaster.eBd_Cuts = ConstraintList(doc='Benders cuts')

    # this equation is directly taken from ModelFormulation
    def eESSInventory(mMaster,n,es):
        if (p,es) not in mTEPES.pes or (p,sc,st,n) not in mTEPES.s2n or (mTEPES.pTotalMaxCharge[es] == 0.0 and mTEPES.pTotalEnergyInflows[es] == 0.0):
            return Constraint.Skip
        # row invariants bound once: the former inline form evaluated math.sqrt(pEfficiency) twice per window element and ord()/pStorageTimeStep up to four times per row
        pOrdN    = mTEPES.n.ord(n)
        pTimeStp = mTEPES.pStorageTimeStep[es]
        if pOrdN < pTimeStp:
            return Constraint.Skip
        pSqrtEff = math.sqrt(mTEPES.pEfficiency[es])
        pWindow  = n2list[pOrdN-pTimeStp:pOrdN]
        if   pOrdN == pTimeStp:
            if es not in mTEPES.ec:
                return mTEPES.pIniInventory[p,sc,n,es]()                        + sum(mTEPES.pDuration[p,sc,n2]()*(mTEPES.pEnergyInflows[p,sc,n2,es]() - mMaster.vEnergyOutflows[p,sc,n2,es] - mMaster.vTotalOutput[p,sc,n2,es] / pSqrtEff + pSqrtEff * mMaster.vESSTotalCharge[p,sc,n2,es]) for n2 in pWindow) == mMaster.vESSInventory[p,sc,n,es] + mMaster.vESSSpillage[p,sc,n,es]
            else:
                return mMaster.vIniInventory[p,sc,n,es]                         + sum(mTEPES.pDuration[p,sc,n2]()*(mMaster.vEnergyInflows[p,sc,n2,es]  - mMaster.vEnergyOutflows[p,sc,n2,es] - mMaster.vTotalOutput[p,sc,n2,es] / pSqrtEff + pSqrtEff * mMaster.vESSTotalCharge[p,sc,n2,es]) for n2 in pWindow) == mMaster.vESSInventory[p,sc,n,es] + mMaster.vESSSpillage[p,sc,n,es]
        else:
            if es not in mTEPES.ec:
                return mMaster.vESSInventory[p,sc,mTEPES.n.prev(n,pTimeStp),es] + sum(mTEPES.pDuration[p,sc,n2]()*(mTEPES.pEnergyInflows[p,sc,n2,es]() - mMaster.vEnergyOutflows[p,sc,n2,es] - mMaster.vTotalOutput[p,sc,n2,es] / pSqrtEff + pSqrtEff * mMaster.vESSTotalCharge[p,sc,n2,es]) for n2 in pWindow) == mMaster.vESSInventory[p,sc,n,es] + mMaster.vESSSpillage[p,sc,n,es]
            else:
                return mMaster.vESSInventory[p,sc,mTEPES.n.prev(n,pTimeStp),es] + sum(mTEPES.pDuration[p,sc,n2]()*(mMaster.vEnergyInflows[p,sc,n2,es]  - mMaster.vEnergyOutflows[p,sc,n2,es] - mMaster.vTotalOutput[p,sc,n2,es] / pSqrtEff + pSqrtEff * mMaster.vESSTotalCharge[p,sc,n2,es]) for n2 in pWindow) == mMaster.vESSInventory[p,sc,n,es] + mMaster.vESSSpillage[p,sc,n,es]
    setattr(mMaster, f'eESSInventory_{p}_{sc}_{st}', Constraint(mTEPES.nesl, rule=eESSInventory, doc='ESS inventory balance [GWh]'))

    # this equation is directly taken from ModelFormulation
    def eMaxCharge(mMaster,n,eh):
        # Check if the generator is available in the period and has variable charging capacity
        if (p,eh) not in mTEPES.peh or mTEPES.pMaxCharge2ndBlock[p,sc,n,eh] == 0.0:
            return Constraint.Skip
        # Hydro units have commitment while ESS units are implicitly always committed
        if eh not in mTEPES.h:
            # ESS units only need this constraint when they can offer operating reserves and the system demands reserves
            if mTEPES.pIndOperReserveCon[eh] or sum(mTEPES.pOperReserveDw[p,sc,n,ar] for ar in a2e[eh]) == 0.0:
                return Constraint.Skip
            # ESS case equation
            return (mMaster.vCharge2ndBlock[p,sc,n,eh] + mMaster.vESSReserveDown[p,sc,n,eh]) / mTEPES.pMaxCharge2ndBlock[p,sc,n,eh] <= 1.0
        # Hydro case equation
        else:
            return (mMaster.vCharge2ndBlock[p,sc,n,eh] + mMaster.vESSReserveDown[p,sc,n,eh]) / mTEPES.pMaxCharge2ndBlock[p,sc,n,eh] <= mMaster.vCommitmentCons[p,sc,n,eh]
    setattr(mMaster, f'eMaxCharge_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.el, rule=eMaxCharge, doc='max charge of an ESS [p.u.]'))

    # this equation is directly taken from ModelFormulation
    def eESSTotalCharge(mMaster,n,eh):
        # Check if the generator is available in the period
        # Constraint only applies to generators with charging capabilities
        if (p,eh) not in mTEPES.peh or mTEPES.pMaxCharge2ndBlock[p,sc,n,eh] == 0.0:
            return Constraint.Skip
        # Hydro generators can have binary commitment, energy modeled ESS do not have commitment
        # ESS Generator
        if eh not in mTEPES.h:
            # Check the minimum charge to avoid dividing by 0. Dividing by MinCharge is more numerically stable
            if mTEPES.pMinCharge[p,sc,n,eh] == 0.0:
                return mMaster.vESSTotalCharge[p,sc,n,eh]                                ==        mMaster.vCharge2ndBlock[p,sc,n,eh] + mTEPES.pDwReserveActivation * mMaster.vESSReserveDown[p,sc,n,eh] - mTEPES.pUpReserveActivation * mMaster.vESSReserveUp[p,sc,n,eh]
            else:
                return mMaster.vESSTotalCharge[p,sc,n,eh] / mTEPES.pMinCharge[p,sc,n,eh] == 1.0 + (mMaster.vCharge2ndBlock[p,sc,n,eh] + mTEPES.pDwReserveActivation * mMaster.vESSReserveDown[p,sc,n,eh] - mTEPES.pUpReserveActivation * mMaster.vESSReserveUp[p,sc,n,eh]) / mTEPES.pMinCharge[p,sc,n,eh]
        # Hydro generator
        else:
            # Check the minimum charge to avoid dividing by 0. Dividing by MinCharge is more numerically stable
            if mTEPES.pMinCharge[p,sc,n,eh] == 0.0:
                return mMaster.vESSTotalCharge[p,sc,n,eh]                                ==                                       mMaster.vCharge2ndBlock[p,sc,n,eh] + mTEPES.pDwReserveActivation * mMaster.vESSReserveDown[p,sc,n,eh] - mTEPES.pUpReserveActivation * mMaster.vESSReserveUp[p,sc,n,eh]
            else:
                return mMaster.vESSTotalCharge[p,sc,n,eh] / mTEPES.pMinCharge[p,sc,n,eh] == mMaster.vCommitmentCons[p,sc,n,eh] + (mMaster.vCharge2ndBlock[p,sc,n,eh] + mTEPES.pDwReserveActivation * mMaster.vESSReserveDown[p,sc,n,eh] - mTEPES.pUpReserveActivation * mMaster.vESSReserveUp[p,sc,n,eh]) / mTEPES.pMinCharge[p,sc,n,eh]
    setattr(mMaster, f'eESSTotalCharge_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.el, rule=eESSTotalCharge, doc='total charge of an ESS unit [GW]'))

    # this equation is directly taken from ModelFormulation: without it the master problem may give the electrolyzers a charge that cannot meet their outflows,
    # and the subproblem is infeasible
    def eEnergyOutflows(mMaster,n,es):
        if es not in mTEPES.el or (p,sc,es) not in mTEPES.eo:
            return Constraint.Skip
        i = mTEPES.n.ord(n)
        return sum((mMaster.vEnergyOutflows[p,sc,n2,es] - mTEPES.pEnergyOutflows[p,sc,n2,es]())*mTEPES.pDuration[p,sc,n2]() for n2 in n2list[i-mTEPES.pOutflowsTimeStep[es]:i]) == 0.0
    setattr(mMaster, f'eEnergyOutflows_{p}_{sc}_{st}', Constraint(mTEPES.neso, rule=eEnergyOutflows, doc='energy outflows of an ESS unit [GW]'))

    pTotalSCost_it = {itBd: 0.0 for itBd in mMaster.itBd}
    # pMasterCost_it = pd.Series([0.0]*len(mMaster.itBd), index=mMaster.itBd)

    if mTEPES.psnel:
        # plain dicts keyed by (itBd,p,sc,n,el): every access below is scalar, and the former pandas Series over itBd*psnel materialized the 200 x |psnel| tuple product twice and paid a MultiIndex lookup per element
        pESSTotalCharge            = {}
        # pCharge2ndBlock            = pd.Series([0.0]*len(mMaster.itBd*mTEPES.psnel), index=mMaster.itBd*mTEPES.psnel)
        # pESSReserveUp              = pd.Series([0.0]*len(mMaster.itBd*mTEPES.psnel), index=mMaster.itBd*mTEPES.psnel)
        # pESSReserveDown            = pd.Series([0.0]*len(mMaster.itBd*mTEPES.psnel), index=mMaster.itBd*mTEPES.psnel)
        pESSTotalChargeMarginal_it = {}

    # initialization
    Z_Lower = -math.inf
    Z_Upper =  math.inf
    pBdConvergenceRows = []

    # Benders algorithm
    mMaster.vTheta.fix(0.0)
    itBdFinal = 0
    itBdOptml = 0
    for itBd in mMaster.itBd:
        if ((abs(1.0-Z_Lower/Z_Upper) > pBdTol or itBd == 1) and Z_Lower < Z_Upper) or itBdFinal <= 9999:

            if pIndLogConsole:
                StartTime         = time.time()
                mMaster.write(f'{_path}/openTEPES_{CaseName}_{p}_{sc}_{st}_Mst_itBd{itBd}.lp', io_options={'symbolic_solver_labels': True})
                WritingLPFileTime = time.time() - StartTime
                StartTime         = time.time()
                print('Writing Mst LP file iteration', itBd, '       ... ', round(WritingLPFileTime), 's')

            print('Problem solving master                 ####', itBd)

            FileName = f'{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}_Mst_itBd{itBd}.log'
            if os.path.exists(FileName):
                os.remove(FileName)

            # solving the master problem
            if SolverName != 'gurobi_persistent':
                SolverMst = SolverFactory(SolverName)
            if SolverName in ('appsi_cplex', 'appsi_gurobi', 'gurobi_persistent'):
                solver_attr = f'_{SolverName}_solver'
                init_attr   = f'_{SolverName}_initialized'
                if not hasattr(mMaster, solver_attr):
                    setattr(mMaster, solver_attr, SolverFactory(SolverName))
                if SolverName == 'gurobi_persistent':
                    SolverMst = getattr(mMaster, solver_attr)
                if itBd == 2 or not getattr(mMaster, init_attr, False):
                    SolverMst.set_instance(mMaster)
                    setattr(mMaster, init_attr, True)

            if SolverName in ('gurobi', 'gurobi_direct', 'appsi_gurobi'):
                SolverMst.options['OutputFlag'       ] =   0
                # SolverMst.options['LogFile'        ] = FileName
                SolverMst.options['DisplayInterval'  ] = 100
                SolverMst.options['LPWarmStart'      ] =   2
                # SolverMst.options['LazyConstraints'] =   1   # works only for MIP problems
                SolverMst.options['Method'           ] =  -1
                SolverMst.options['Threads'          ] = int((psutil.cpu_count(logical=True) + psutil.cpu_count(logical=False))/2)
            if SolverName == 'gurobi_persistent':
                SolverMst.set_gurobi_param('OutputFlag',        0)
                # SolverMst.set_gurobi_param('LogFile',  FileName)
                SolverMst.set_gurobi_param('DisplayInterval', 100)
                SolverMst.set_gurobi_param('LPWarmStart',       2)
                # SolverMst.set_gurobi_param('LazyConstraints', 1)
                SolverMst.set_gurobi_param('Method',           -1)
                SolverMst.set_gurobi_param('Threads', int((psutil.cpu_count(logical=True) + psutil.cpu_count(logical=False))/2))

            # solving the master problem
            StartTime = time.time()
            if SolverName in ('gurobi', 'gurobi_direct', 'appsi_gurobi'):
                SolverMst.solve(mMaster, tee=False, report_timing=False)
            if SolverName == 'gurobi_persistent':
                SolverMst.solve(mMaster, tee=False, report_timing=False, warmstart=True, keepfiles=False, load_solutions=True, save_results=False)
            # any other solver, e.g., HiGHS; without this the master problem was not solved and its values were never computed
            if SolverName not in ('gurobi', 'gurobi_direct', 'appsi_gurobi', 'gurobi_persistent'):
                SolverMst.solve(mMaster, tee=False, report_timing=False)
            MstSolvingTime = time.time() - StartTime
            StartTime = time.time()

            # # After each solve, mark ALL Benders cuts already in the backend as Lazy.
            # # appsi_gurobi and appsi_cplex only add new constraints to the backend during solve() (via check_for_new_or_removed_constraints=True),
            # # so the cut added in the previous iteration is now available in _pyomo_con_to_solver_con_map and can be flagged.
            # if itBd > 1 and (SolverName in ('appsi_gurobi', 'appsi_cplex')):
            #     try:
            #         # grb = SolverMst._solver_model
            #         # grb.update()
            #         # n_lazy = 0
            #         # for idx in mMaster.eBd_Cuts:
            #         #     cut_data = mMaster.eBd_Cuts[idx]
            #         #     if cut_data in SolverMst._pyomo_con_to_solver_con_map:
            #         #         grb_con      = SolverMst._pyomo_con_to_solver_con_map[cut_data]
            #         #         grb_con.Lazy = 1
            #         #         n_lazy      += 1
            #         # grb.update()
            #         Solver = SolverMst._solver_model
            #         backend_cuts = [
            #             SolverMst._pyomo_con_to_solver_con_map[mMaster.eBd_Cuts[idx]]
            #             for idx in mMaster.eBd_Cuts
            #             if mMaster.eBd_Cuts[idx] in SolverMst._pyomo_con_to_solver_con_map
            #         ]
            #         if backend_cuts:
            #             # Mark constraints as lazy in appsi_gurobi or appsi_cplex using LazyConstraint attribute
            #             if   SolverName == 'appsi_gurobi':
            #                Solver.setAttr('Lazy', backend_cuts, [1] * len(backend_cuts))
            #                Solver.update()
            #             elif SolverName == 'appsi_cplex':
            #                 Solver.set_constraint_types([SolverMst._pyomo_con_to_solver_con_map[mMaster.eBd_Cuts[idx]] for idx in mMaster.eBd_Cuts if mMaster.eBd_Cuts[idx] in SolverMst._pyomo_con_to_solver_con_map], Solver.constraint_type.user_cut)
            #
            #         # Export backend model and attributes after Lazy flags are set.
            #         Solver.write(f'{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}_Mst_itBd{itBd}.mps')
            #         Solver.write(f'{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}_Mst_itBd{itBd}.attr')
            #     except Exception as _ex:
            #         print(f'could not mark Benders cuts as Lazy with appsi_gurobi: {_ex}')

            # in normal Benders iterations
            if itBdFinal < 9999:

                # storing the master solution and fixing electrolyzer decisions for the subproblem
                # the loop variables are pp,scc (not p,sc) on purpose: p,sc are the function arguments and name the log/lp files and the ProblemSolving call
                for pp,scc,n,el in mTEPES.psnel:
                    # the first iteration takes the master solution too, which meets the outflows; a charge fixed to zero did not
                    pESSTotalCharge         [itBd,pp,scc,n,el] = mMaster.vESSTotalCharge[pp,scc,n,el]() or 0.0
                    # pESSTotalCharge           [itBd,pp,scc,n,el] = OptModel.vESSTotalCharge[pp,scc,n,el]() if itBd == 1 else mMaster.vESSTotalCharge[pp,scc,n,el]()
                    # pCharge2ndBlock         [itBd,pp,scc,n,el] = OptModel.vCharge2ndBlock[pp,scc,n,el]() if itBd == 1 else mMaster.vCharge2ndBlock[pp,scc,n,el]()
                    # pESSReserveUp           [itBd,pp,scc,n,el] = OptModel.vESSReserveUp  [pp,scc,n,el]() if itBd == 1 else mMaster.vESSReserveUp  [pp,scc,n,el]()
                    # pESSReserveDown         [itBd,pp,scc,n,el] = OptModel.vESSReserveDown[pp,scc,n,el]() if itBd == 1 else mMaster.vESSReserveDown[pp,scc,n,el]()
                    # pEnergyOutflows         [itBd,pp,scc,n,el] = OptModel.vEnergyOutflows[pp,scc,n,el]() if ItBd == 1 else mMaster.vEnergyOutflows[pp,scc,n,el]()
                    # OptModel.vESSTotalCharge[     pp,scc,n,el].fix  (pESSTotalCharge[itBd,pp,scc,n,el])
                    OptModel.vESSTotalCharge[     pp,scc,n,el].setlb(pESSTotalCharge[itBd,pp,scc,n,el])
                    OptModel.vESSTotalCharge[     pp,scc,n,el].setub(pESSTotalCharge[itBd,pp,scc,n,el])
                    # OptModel.vCharge2ndBlock[     pp,scc,n,el].fix(pCharge2ndBlock [itBd,pp,scc,n,el])
                    # OptModel.vESSReserveUp  [     pp,scc,n,el].fix(pESSReserveUp   [itBd,pp,scc,n,el])
                    # OptModel.vESSReserveDown[     pp,scc,n,el].fix(pESSReserveDown [itBd,pp,scc,n,el])
                    # OptModel.vEnergyOutflows[     pp,scc,n,el].fix(pvEnergyOutflows[itBd,pp,scc,n,el])
            else:
                # fixing electrolyzer decisions for the subproblem for the final Benders iteration
                for pp,scc,n,el in mTEPES.psnel:
                    pESSTotalCharge         [itBd,pp,scc,n,el] =     pESSTotalCharge[itBdOptml,pp,scc,n,el]
                    # OptModel.vESSTotalCharge[     pp,scc,n,el].fix  (pESSTotalCharge[itBdOptml,pp,scc,n,el])
                    OptModel.vESSTotalCharge[     pp,scc,n,el].setlb(pESSTotalCharge[itBdOptml,pp,scc,n,el])
                    OptModel.vESSTotalCharge[     pp,scc,n,el].setub(pESSTotalCharge[itBdOptml,pp,scc,n,el])
                    # OptModel.vCharge2ndBlock[     pp,scc,n,el].fix(pCharge2ndBlock [itBdOptml,pp,scc,n,el])
                    # OptModel.vESSReserveUp  [     pp,scc,n,el].fix(pESSReserveUp   [itBdOptml,pp,scc,n,el])
                    # OptModel.vESSReserveDown[     pp,scc,n,el].fix(pESSReserveDown [itBdOptml,pp,scc,n,el])
                    # OptModel.vEnergyOutflows[     pp,scc,n,el].fix(pvEnergyOutflows[itBdOptml,pp,scc,n,el])

            if pIndLogConsole:
                StartTime         = time.time()
                OptModel.write(f'{_path}/openTEPES_{CaseName}_{p}_{sc}_{st}_Sbp_itBd{itBd}.lp', io_options={'symbolic_solver_labels': True})
                WritingLPFileTime = time.time() - StartTime
                StartTime         = time.time()
                print('Writing Sbp LP file iteration', itBd, '       ... ', round(WritingLPFileTime), 's')

            # solving the subproblem
            StartTime      = time.time()
            ProblemSolving(DirName, CaseName, SolverName, mTEPES, mTEPES, pIndLogConsole, p, sc, st, itBd)
            SbpSolvingTime = time.time() - StartTime
            StartTime      = time.time()

            # rename the subproblem log to keep one file per Benders iteration.
            if SolverName in ('gurobi', 'gurobi_direct'):
                pSubproblemLogSrc = f'{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}.log'
                pSubproblemLogDst = f'{_path}/openTEPES_{SolverName}_{CaseName}_{p}_{sc}_{st}_Sbp_itBd{itBd}.log'
                if os.path.exists(pSubproblemLogSrc):
                    if os.path.exists(pSubproblemLogDst):
                        os.remove(pSubproblemLogDst)
                    os.replace(pSubproblemLogSrc, pSubproblemLogDst)

            pTotalSCost_it[itBd] = OptModel.vTotalSCost()
            print('  Total system                 cost [MEUR] ', OptModel.vTotalSCost())

            # get the duals for the Benders cuts
            # the marginal is the reduced cost of the charge: the sum of the duals of the rows where it appears, each times its coefficient.
            # A row that the case does not build (no inventory, no hydrogen network) has no dual and adds nothing
            pESSTotalChargeMarginal = {pKey: 0.0 for pKey in mTEPES.psnel}
            for pp,scc,n,el in mTEPES.psnel:
                if el in mTEPES.ec:
                    pESSTotalChargeMarginal    [pp,scc,n,el] -= mTEPES.pDuals.get(f"eInstallConESS_{pp}_{scc}_{st}('{n}', '{el}')", 0.0)     /mTEPES.pMaxCharge[pp,scc,n,el]
                pESSTotalChargeMarginal        [pp,scc,n,el] += mTEPES.pDuals.get(f"eBalanceElec_{pp}_{scc}_{st}('{n}', '{n2l[el]}')", 0.0)
                pESSTotalChargeMarginal        [pp,scc,n,el] -= mTEPES.pDuals.get(f"eESSInventory_{pp}_{scc}_{st}('{n}', '{el}')", 0.0)     *mTEPES.pDuration[pp,scc,n]()*math.sqrt(mTEPES.pEfficiency[el])
                if mTEPES.pShiftTime[el]:
                    pESSTotalChargeMarginal    [pp,scc,n,el] -= mTEPES.pDuals.get(f"eMaxShiftTime_{pp}_{scc}_{st}('{n}', '{el}')", 0.0)     *mTEPES.pDuration[pp,scc,n]()*          mTEPES.pEfficiency[el]
                pESSTotalChargeMarginal        [pp,scc,n,el] -= mTEPES.pDuals.get(f"eESSTotalCharge_{pp}_{scc}_{st}('{n}', '{el}')", 0.0)
                # the charge enters the hydrogen balance as a rate, divided by the production function, without the duration
                if mTEPES.pIndHydrogen():
                    pESSTotalChargeMarginal    [pp,scc,n,el] -= mTEPES.pDuals.get(f"eBalanceH2_{pp}_{scc}_{st}('{n}', '{n2l[el]}')", 0.0)/mTEPES.pProductionFunctionH2[el]
                pESSTotalChargeMarginal_it[itBd,pp,scc,n,el] = pESSTotalChargeMarginal[pp,scc,n,el]

            # save one row per (iteration, period, scenario, load level) and one independent column per electrolyzer
            pRowsByKey = {}
            for pp,scc,n,el in mTEPES.psnel:
                pKey = (pp, scc, n, itBd)
                if pKey not in pRowsByKey:
                    pRowsByKey[pKey] = {'Iteration': itBd, 'Period': pp, 'Scenario': scc, 'LoadLevel': n,'TotalSystemCost_[MEUR]': pTotalSCost_it[itBd]}
                pRowsByKey[pKey][f'Consumption_{el}_[MW]'  ] = - pESSTotalCharge           [itBd,pp,scc,n,el]*1e3
                pRowsByKey[pKey][f'Marginal_{el}_[EUR/MWh]'] = - pESSTotalChargeMarginal_it[itBd,pp,scc,n,el]

            if sPSNGT:
                OutputToFile = pd.Series(data=[sum(OptModel.vTotalOutput[pp,scc,n,g]() for g in pTechGens[pp,gt]) for pp,scc,n,gt in sPSNGT], index=pd.Index(sPSNGT))
                OutputToFile *= 1e3
                # add one production column per technology to the same rows
                for (pp,scc,n,gt), val in OutputToFile.items():
                    pKey = (pp, scc, n, itBd)
                    if pKey in pRowsByKey:
                        pRowsByKey[pKey][f'Production_{gt}_[MW]'] = val
            pSectorProxyRows.extend(pRowsByKey.values())

            # save the iteration if the o.f. strictly improves
            if Z_Upper >= OptModel.vTotalSCost() and itBdFinal < 9999:
                itBdOptml = itBd
                print('Iteration Optimal ', itBdOptml)

            # updating lower and upper bound
            Z_Lower          =         mMaster.vTotalSCost()
            # if itBd > 1:
            #     Z_Lower_it[itBd]     = mMaster.vTotalSCost()
                # pMasterCost_it[itBd] =  1.0 - Z_Lower/Z_Upper
            if itBdFinal < 9999:
                # if OptModel.vTotalSCost() < Z_Upper*(1-0.001):
                #     Z_Upper = OptModel.vTotalSCost()
                Z_Upper = min(Z_Upper, OptModel.vTotalSCost())
            print('Convergence error ', 1.0 - Z_Lower/Z_Upper, ' [p.u.]')
            print('Iteration         ', itBd, ' Lower bound [MEUR] ... ', Z_Lower, ' Rows', mMaster.nconstraints(), ' Columns', mMaster.nvariables(), ' Seconds', round(MstSolvingTime))
            print('Iteration         ', itBd, ' Upper bound [MEUR] ... ', Z_Upper, ' o.f. in this iteration ', OptModel.vTotalSCost(), ' Rows', OptModel.nconstraints(), ' Columns', OptModel.nvariables(), ' Seconds', round(SbpSolvingTime))

            # store structured convergence data for CSV export
            pBdConvergenceRows.append({'Iteration': itBd, 'ConvergenceError_[p.u.]': 1.0 - Z_Lower/Z_Upper, 'LowerBound_[MEUR]': Z_Lower, 'UpperBound_[MEUR]': Z_Upper, 'O.F.Iteration_[MEUR]': OptModel.vTotalSCost(), 'MstRows': mMaster.nconstraints(), 'MstCols': mMaster.nvariables(), 'MstSecs': round(MstSolvingTime), 'SbpRows': OptModel.nconstraints(), 'SbpCols': OptModel.nvariables(), 'SbpSecs': round(SbpSolvingTime)})

            # after convergence allow a final iteration with the optimal solution of the master problem
            if itBd > 1 and itBdFinal < 9999 and (abs(1 - Z_Lower/Z_Upper) < pBdTol):
                # or abs(1 - (1.0 - Z_Lower/Z_Upper) / pMasterCost_it[itBd-1]) < pBdTol
                itBdFinal  = 9999
                print('Iteration Final   ', itBdFinal)
            else:
                itBdFinal += 1

            # after the first iteration free vTheta
            if itBd == 1:
                mMaster.vTheta.free()
                mMaster.dual = Suffix(direction=Suffix.IMPORT_EXPORT)
            # no lower bound on vTheta near the upper bound: it met the convergence test by construction and stopped the loop after two or three iterations

            # add one cut
            new_cut = mMaster.eBd_Cuts.add(eBd_Cuts(mMaster, itBd))
            if   SolverName in ('appsi_gurobi', 'appsi_cplex'):
                SolverMst.update_config.check_for_new_or_removed_params      = False
                SolverMst.update_config.check_for_new_or_removed_vars        = False
                SolverMst.update_config.check_for_new_or_removed_constraints = True
                SolverMst.update_config.update_params                        = False
                SolverMst.update_config.update_vars                          = False
                SolverMst.update_config.update_constraints                   = False
                SolverMst.update_config.update_named_expressions             = False
                SolverMst.config.load_solution                               = True
                SolverMst.config.warmstart                                   = True
                SolverMst.config.stream_solver                               = True
            elif SolverName == 'gurobi_persistent':
                SolverMst.add_constraint(new_cut)
                # Benders cuts are considered as lazy
                # SolverMst.set_linear_constraint_attr(new_cut, 'Lazy', 1)

    SolvingTime = time.time() - FuncStartTime
    print('Sector Benders decomposition           ****')
    print('  Total system                 cost [MEUR] ', Z_Upper, ' Seconds', round(SolvingTime))

    pDuals = {}
    pCutDualByIter = {}
    # eBd_Cuts is a ConstraintList indexed by iteration (1,2,...)
    for itCut in range(1,itBd):
        try:
            pDuals[f'eBd_Cuts{itCut}'] = mMaster.dual[mMaster.eBd_Cuts[itCut]]
        except KeyError:
            pDuals[f'eBd_Cuts{itCut}'] = None
        pCutDualByIter[itCut] = pDuals[f'eBd_Cuts{itCut}']

    # add one dual value per iteration row in BendersConvergence
    for row in pBdConvergenceRows:
        row['BendersCutDualVariable'] = pCutDualByIter.get(row['Iteration'], None)

    # write the Benders convergence file
    if pBdConvergenceRows:
        pBdConvergenceDF = pd.DataFrame(pBdConvergenceRows).sort_values(by='Iteration', ignore_index=True)
        pBdConvergenceDF.to_csv(pBdConvergenceFile, index=False)

    # export Benders cuts (wide format: one column per electrolyzer and one per technology)
    pSectorProxyDF = pd.DataFrame(pSectorProxyRows)
    pBaseCols = ['Iteration', 'Period', 'Scenario', 'LoadLevel', 'TotalSystemCost_[MEUR]']
    pConsCols = sorted([col for col in pSectorProxyDF.columns if col.startswith('Consumption_')])
    pMargCols = sorted([col for col in pSectorProxyDF.columns if col.startswith('Marginal_'   )])
    pProdCols = sorted([col for col in pSectorProxyDF.columns if col.startswith('Production_' )])
    pSectorProxyDF = pSectorProxyDF[pBaseCols + pConsCols + pMargCols + pProdCols]
    pSectorProxyDF.to_csv(pSectorProxyFile, index=False)

    # period aggregation over all Scenario and LoadLevel values
    pSectorProxyPeriodSrc = pSectorProxyDF.copy()
    pPeriodDur = pd.Series(data=[mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in zip(pSectorProxyPeriodSrc['Period'], pSectorProxyPeriodSrc['Scenario'], pSectorProxyPeriodSrc['LoadLevel'], strict=True)], index=pSectorProxyPeriodSrc.index)
    if pConsCols:
        pSectorProxyPeriodSrc[pConsCols] = pSectorProxyPeriodSrc[pConsCols].mul(pPeriodDur, axis=0)*1e-3
    if pProdCols:
        pSectorProxyPeriodSrc[pProdCols] = pSectorProxyPeriodSrc[pProdCols].mul(pPeriodDur, axis=0)*1e-3

    pMetricCols = [col for col in pSectorProxyPeriodSrc.columns if col not in ['Iteration', 'Period', 'Scenario', 'LoadLevel']]
    pAggMap = {col: 'sum'  for col in pMetricCols}
    if 'TotalSystemCost_[MEUR]' in pAggMap:
        pAggMap['TotalSystemCost_[MEUR]'] = 'mean'
    for col in pMargCols:
        pAggMap[col] = 'mean'
    pSectorProxyPeriodDF = pSectorProxyPeriodSrc.groupby(['Iteration', 'Period'], as_index=False).agg(pAggMap)
    pPeriodCols = ['Iteration', 'Period'] + [col for col in pSectorProxyPeriodSrc.columns if col not in ['Iteration', 'Period', 'Scenario', 'LoadLevel']]
    pSectorProxyPeriodDF = pSectorProxyPeriodDF[pPeriodCols]
    pPeriodRenameMap = {col: col.replace('_[MW]', '_[GWh]') for col in pSectorProxyPeriodDF.columns if col.endswith('_[MW]')}
    if pPeriodRenameMap:
        pSectorProxyPeriodDF = pSectorProxyPeriodDF.rename(columns=pPeriodRenameMap)
    pSectorProxyPeriodDF.to_csv(pSectorProxyPeriodFile, index=False)
