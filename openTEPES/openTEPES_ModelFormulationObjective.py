"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - November 29, 2026

openTEPES.openTEPES_ModelFormulationObjective — total-cost objective and the per-stage operation-cost accumulation constraints.
"""
from __future__ import annotations

import time
import math
from collections import defaultdict
from pyomo.environ import Constraint, Objective, minimize

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_SettingUpVariables import VoltagePenaltyOn
from .openTEPES_DataConfiguration  import AreaHasEmissions


# Module level so that CostSummaryResults reports exactly the penalty the objective charged. Two hard-coded copies would drift, and the cost
# summary would stop adding up to the reported total — which is the failure the AC Current Penalty row exists to prevent.
AC_CURRENT_PENALTY = 1e-3


def TotalObjectiveFunction(OptModel, mTEPES, pIndLogConsole):
    print('Total cost o.f.      model formulation ****')

    StartTime = time.time()

    pScenFactor = {(p,sc): mTEPES.pDiscountedWeight[p] * mTEPES.pScenProb[p,sc]() for p,sc in mTEPES.ps}

    # The objective is the system cost PLUS the AC current penalty; vTotalSCost is the system cost alone. The penalty has to be priced to do its job,
    # which is to stop the relaxation buying voltage with current that is not there, but it is a numerical device and not money: on a 168 hour
    # RTS-GMLC window it came to 14.43 MEUR of a 60.00 MEUR reported total, a quarter of the figure, and it reached the reported prices through the
    # eBalanceElec duals. Keeping it out of vTotalSCost keeps it out of every writer and every cost summary without changing what the solver does.
    # The voltage setpoint penalty is carried the same way as the current penalty: in the objective, out of vTotalSCost. Unlike it, it exists under
    # every AC formulation, since every one of them has vW.
    pVoltagePenalty = sum(pScenFactor[p,sc] * OptModel.vTotalVPenalty[p,sc,n] for p,sc,n in mTEPES.psn) if VoltagePenaltyOn(mTEPES) else 0.0

    def eTotalSCost(OptModel):
        if mTEPES.pIndACPowerFlow() != 1:                      # no vCurr to price, and no vTotalNPenalty declared
            return OptModel.vTotalSCost + pVoltagePenalty
        return OptModel.vTotalSCost + sum(pScenFactor[p,sc] * OptModel.vTotalNPenalty[p,sc,n] for p,sc,n in mTEPES.psn) + pVoltagePenalty
    OptModel.eTotalSCost = Objective(rule=eTotalSCost, sense=minimize, doc='total system cost plus the AC current and voltage setpoint penalties [MEUR]')

    def eTotalTCost(OptModel):
        vTotalTCost = OptModel.vTotalICost + sum(pScenFactor[p,sc] * (OptModel.vTotalGCost    [p,sc,n] +
                                                                      OptModel.vTotalCCost    [p,sc,n] +
                                                                      OptModel.vTotalECost    [p,sc,n] +
                                                                      OptModel.vTotalNCost    [p,sc,n] +
                                                                      OptModel.vTotalRElecCost[p,sc,n]) for p,sc,n in mTEPES.psn)
        if mTEPES.pIndHydrogen():
            vTotalTCost += sum(pScenFactor[p,sc] * OptModel.vTotalRH2Cost  [p,sc,n] for p,sc,n in mTEPES.psn)
            vTotalTCost += sum(pScenFactor[p,sc] * OptModel.vTotalH2SrcCost[p,sc,n] for p,sc,n in mTEPES.psn)
        if mTEPES.pIndHeat():
            vTotalTCost += sum(pScenFactor[p,sc] * OptModel.vTotalRHeatCost[p,sc,n] for p,sc,n in mTEPES.psn)
        return OptModel.vTotalSCost == vTotalTCost
    OptModel.eTotalTCost = Constraint(rule=eTotalTCost, doc='total system cost [MEUR]')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Total fixed and variable costs         ... ', round(GeneratingTime), 's')


def GenerationOperationModelFormulationObjFunct(OptModel, mTEPES, pIndLogConsole, p, sc, st):
    print('Generation oper o.f. model formulation ****')

    StartTime = time.time()

    # the small tolerance pEpsilonCharge=1e-5 is added to avoid pumping/charging with curtailment/spillage
    pEpsilonCharge = 1e-5
    # the small tolerance pEpsilonLosses=1e-5 prices the ohmic losses so that the solver does not leave them slack
    pEpsilonLosses = 1e-5
    # Prices the AC branch current. NOT a pure tie-breaker: vCurr enters as an inequality and a larger current raises the downstream voltage
    # through the drop equation, so where the extra loss is free the relaxation buys voltage with current that is not there. At 1e-5 on 9n_AC a
    # branch sat at its thermal bound carrying a fifth of that current. At 1e-3 it is about 2.4% of total system cost and enters the eBalanceElec
    # duals reported as locational prices, so it is broken out as its own row in the cost summary. See doc/design/AC_OPF_Prototype_Results.md 11.
    # AC_CURRENT_PENALTY is only the default now; a case sets EpsilonCurrent in oT_Data_Parameter to override it.
    pEpsilonCurrent = mTEPES.pEpsilonCurrent() if hasattr(mTEPES, 'pEpsilonCurrent') else AC_CURRENT_PENALTY

    g2a = defaultdict(set)
    for ar,g in mTEPES.a2g:
        g2a[ar].add(g)

    nr2a = {ar: [nr for nr in mTEPES.nr if nr in g2a[ar] and (p,nr) in mTEPES.pnr] for ar in mTEPES.ar}
    bo2a = {ar: [bo for bo in mTEPES.bo if bo in g2a[ar] and (p,bo) in mTEPES.pbo] for ar in mTEPES.ar}

    # generators available in the period, filtered once here; the emission-cost guards below re-tested '(p,g) in mTEPES.pg' once per load level and generator
    pGensP        = [g for g in mTEPES.g if (p,g) in mTEPES.pg]
    g2aP          = {ar: [g for g in g2a[ar] if (p,g) in mTEPES.pg] for ar in mTEPES.ar}
    # existence of an emission cost per load level and per (load level, area), evaluated once before registering the rules; any() keeps the short-circuit
    # hydrogen sources of each area: their carbon is charged at the CO2 price, and counted in the area emission limit unless NoEmissionLimitH2
    pH2Src    = bool(mTEPES.pIndHydrogen() and len(mTEPES.sr))
    sr2a      = {ar: [sr for a,sr in mTEPES.a2sr if a == ar] for ar in mTEPES.ar} if pH2Src else {ar: [] for ar in mTEPES.ar}
    sr2aLimit = {ar: [sr for sr in sr2a[ar] if mTEPES.pProductionEmissionH2[sr] and not mTEPES.pNoEmissionLimitH2[sr]] for ar in mTEPES.ar}
    pHasEmiCostN  = {n:      any(mTEPES.pEmissionVarCost[p,sc,n,g] for g in pGensP  ) or any(mTEPES.pCarbonCostH2[p,sc,n,sr] for ar in mTEPES.ar for sr in sr2a[ar]) for n in mTEPES.n}
    pHasEmiCostNA = {(n,ar): any(mTEPES.pEmissionVarCost[p,sc,n,g] for g in g2aP[ar]) or any(mTEPES.pCarbonCostH2[p,sc,n,sr] for sr in sr2a[ar]) for n in mTEPES.n for ar in mTEPES.ar}

    # period-invariant prefilters and per-load-level durations/weights, evaluated once instead of once per load level inside every rule below
    pnrP    = [nr for nr in mTEPES.nr if (p,nr) in mTEPES.pnr]
    pnrResP = [nr for nr in pnrP      if mTEPES.pIndOperReserveGen[nr] == 0]
    pehResP = [eh for eh in mTEPES.eh if (p,eh) in mTEPES.peh and mTEPES.pIndOperReserveCon[eh] == 0]
    pehChrP = [eh for eh in mTEPES.eh if (p,eh) in mTEPES.peh and eh not in mTEPES.el]
    pboP    = [bo for bo in mTEPES.bo if (p,bo) in mTEPES.pbo]
    preP    = [re for re in mTEPES.re if (p,re) in mTEPES.pre]
    gEmiA   = {ar: [g  for g  in g2a[ar]   if (p,g) in mTEPES.pg and g not in mTEPES.bo] for ar in mTEPES.ar}
    re2aP   = {ar: [re for re in mTEPES.re if re in g2a[ar] and (p,re) in mTEPES.pre]    for ar in mTEPES.ar}
    llP     = [(ni,nf,cc) for ni,nf,cc in mTEPES.ll  if (p,ni,nf,cc) in mTEPES.pll]
    laaP    = [(ni,nf,cc) for ni,nf,cc in mTEPES.laa if (p,ni,nf,cc) in mTEPES.pla]
    pDurN   = {n: mTEPES.pLoadLevelDuration[p,sc,n]() for n in mTEPES.n}
    pWgtN   = {n: mTEPES.pLoadLevelWeight  [p,sc,n]() for n in mTEPES.n}
    pIndAC  = mTEPES.pIndACPowerFlow()
    pIndLastSt   = st == mTEPES.Last_st
    pRESEnergyAr = {ar: mTEPES.pRESEnergy[p,ar]() for ar in mTEPES.ar}

    def eTotalGCost(OptModel,n):
        return OptModel.vTotalGCost[p,sc,n] == (pDurN[n] * sum(mTEPES.pLinearVarCost  [p,sc,n,nr] * OptModel.vTotalOutput    [p,sc,n,nr]                                              +
                                                               mTEPES.pConstantVarCost[p,sc,n,nr] * OptModel.vCommitment     [p,sc,n,nr] for nr in pnrP   ) +
                                                pWgtN[n] * sum(mTEPES.pStartUpCost    [       nr] * OptModel.vStartUp        [p,sc,n,nr]                                              +
                                                               mTEPES.pShutDownCost   [       nr] * OptModel.vShutDown       [p,sc,n,nr] for nr in pnrP   ) +
                                                pWgtN[n] * sum(mTEPES.pOperReserveCost[       nr] * OptModel.vReserveUp      [p,sc,n,nr]                                              +
                                                               mTEPES.pOperReserveCost[       nr] * OptModel.vReserveDown    [p,sc,n,nr] for nr in pnrResP) +
                                                pWgtN[n] * sum(mTEPES.pOperReserveCost[       eh] * OptModel.vESSReserveUp   [p,sc,n,eh]                                              +
                                                               mTEPES.pOperReserveCost[       eh] * OptModel.vESSReserveDown [p,sc,n,eh] for eh in pehResP) +
                                                pDurN[n] * sum(mTEPES.pLinearVarCost  [p,sc,n,bo] * OptModel.vTotalOutputHeat[p,sc,n,bo] for bo in pboP   ) +
                                                pDurN[n] * sum(mTEPES.pLinearOMCost   [       re] * OptModel.vTotalOutput    [p,sc,n,re] for re in preP   ) )
    setattr(OptModel, f'eTotalGCost_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalGCost, doc='system variable generation operation cost [MEUR]'))

    def eTotalCCost(OptModel,n):
        return OptModel.vTotalCCost    [p,sc,n] == pDurN[n] * sum((mTEPES.pLinearVarCost[p,sc,n,eh]+pEpsilonCharge) * OptModel.vESSTotalCharge[p,sc,n,eh] for eh in pehChrP)
    setattr(OptModel, f'eTotalCCost_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalCCost, doc='system variable consumption operation cost [MEUR]'))

    def eTotalECost(OptModel,n):
        if not pHasEmiCostN[n]:
            return Constraint.Skip
        return OptModel.vTotalECost[p,sc,n] == sum(OptModel.vTotalECostArea[p,sc,n,ar] for ar in mTEPES.ar)
    setattr(OptModel, f'eTotalECost_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalECost, doc='system emission cost [MEUR]'))

    pIndEmissionArea = {ar: mTEPES.pEmission[p,ar] != math.inf and AreaHasEmissions(mTEPES, p, ar) for ar in mTEPES.ar}

    def eTotalEmissionArea(OptModel,n,ar):
        if not pIndEmissionArea[ar]:
            return Constraint.Skip
        return OptModel.vTotalEmissionArea[p,sc,n,ar] == (pDurN[n] * 1e-3 * (sum(mTEPES.pEmissionRate[g ] * OptModel.vTotalOutput    [p,sc,n,g ] for g  in gEmiA[ar])    # 1e-3 to convert from tCO2/MWh to MtCO2/GWh
                                                                          +  sum(mTEPES.pEmissionRate[bo] * OptModel.vTotalOutputHeat[p,sc,n,bo] for bo in bo2a [ar]))   # 1e-3 to convert from tCO2/MWh to MtCO2/GWh
                                                                          +  pDurN[n] * 1e-6 * sum(mTEPES.pProductionEmissionH2[sr] * OptModel.vH2Production[p,sc,n,sr] for sr in sr2aLimit[ar]))  # tCO2 to MtCO2
    setattr(OptModel, f'eTotalEmissionArea_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.ar, rule=eTotalEmissionArea, doc='area total emission [MtCO2 eq]'))

    def eTotalECostArea(OptModel,n,ar):
        if not pHasEmiCostNA[n,ar]:
            return Constraint.Skip
        # the '(p,nr) in pnr' / '(p,bo) in pbo' re-tests are dropped: nr2a and bo2a are built above with exactly those filters
        return OptModel.vTotalECostArea[p,sc,n,ar] == (pDurN[n] * (sum(mTEPES.pEmissionVarCost[p,sc,n,nr] * OptModel.vTotalOutput    [p,sc,n,nr] for nr in nr2a[ar])
                                                                +  sum(mTEPES.pEmissionVarCost[p,sc,n,bo] * OptModel.vTotalOutputHeat[p,sc,n,bo] for bo in bo2a[ar]))
                                                                +  pDurN[n] * sum(mTEPES.pCarbonCostH2[p,sc,n,sr] * OptModel.vH2Production[p,sc,n,sr] for sr in sr2a[ar]))
    setattr(OptModel, f'eTotalECostArea_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.ar, rule=eTotalECostArea, doc='area emission cost [MEUR]'))

    def eTotalRESEnergyArea(OptModel,n,ar):
        if pRESEnergyAr[ar] == 0.0 or not pIndLastSt:
            return Constraint.Skip
        return OptModel.vTotalRESEnergyArea[p,sc,n,ar] == pDurN[n] * sum(OptModel.vTotalOutput[p,sc,n,re] for re in re2aP[ar])
    setattr(OptModel, f'eTotalRESEnergyArea_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.ar, rule=eTotalRESEnergyArea, doc='area RES energy [GWh]'))

    pSkipNCost = len(mTEPES.ll) == 0 and not pIndAC

    def eTotalNCost(OptModel,n):
        if pSkipNCost:
            return Constraint.Skip
        pLossCost = pEpsilonLosses * pDurN[n] * sum(OptModel.vLineLosses[p,sc,n,ni,nf,cc] for ni,nf,cc in llP)
        return OptModel.vTotalNCost[p,sc,n] == pLossCost
    setattr(OptModel, f'eTotalNCost_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalNCost, doc='system variable network operation cost [MEUR]'))

    # The AC branch current enters the model as an INEQUALITY — a cone under IndACModelType 0, a piecewise staircase under 1 — so nothing forces vCurr
    # down to the boundary where it equals (P^2+Q^2)/vW. Pricing it does. See the pEpsilonCurrent block at the top of this function for what that buys
    # and what it costs. It sits in its own variable rather than inside vTotalNCost so that it reaches the objective without reaching the reported
    # cost. Note the units: pEpsilonLosses multiplies a loss in GW, this multiplies a dimensionless per-unit current, so the two are not comparable and
    # this one's size relative to the loss it stands in for depends on pSBase.
    def eTotalNPenalty(OptModel,n):
        if pIndAC != 1:                                        # vCurr exists only under branch flow, and so does vTotalNPenalty
            return Constraint.Skip
        return OptModel.vTotalNPenalty[p,sc,n] == pEpsilonCurrent * pDurN[n] * sum(OptModel.vCurr[p,sc,n,ni,nf,cc] for ni,nf,cc in laaP)
    setattr(OptModel, f'eTotalNPenalty_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalNPenalty, doc='AC current penalty, objective only [MEUR]'))

    # A penalty on the deviation of a bus voltage from its setpoint. The band in oT_Data_BusVoltage says where a voltage may be; nothing in the objective said
    # where inside the band it should be, so with the injections fixed the solve returned any point of the band, and the current price above pushed
    # every voltage to its top. The distance is measured on vW, the squared voltage the model carries, and divided by 2 VSet, so that near the
    # setpoint it reads as |V - VSet| in p.u. Both parts are linear, so the relaxation stays a cone program.
    if VoltagePenaltyOn(mTEPES):
        def eVoltageDeviation(OptModel, n, nd):
            return (OptModel.vW[p,sc,n,nd] - mTEPES.pVSetBus[nd] ** 2
                    == OptModel.vVoltageDevUp[p,sc,n,nd] - OptModel.vVoltageDevDw[p,sc,n,nd])
        setattr(OptModel, f'eVoltageDeviation_{p}_{sc}_{st}', Constraint(mTEPES.n, mTEPES.ndv, rule=eVoltageDeviation, doc='squared voltage against its setpoint [p.u.]'))

        pVDevCost = mTEPES.pVoltageDeviationCost()

        def eTotalVPenalty(OptModel, n):
            return OptModel.vTotalVPenalty[p,sc,n] == pVDevCost * pDurN[n] * sum(
                (OptModel.vVoltageDevUp[p,sc,n,nd] + OptModel.vVoltageDevDw[p,sc,n,nd]) / (2.0 * mTEPES.pVSetBus[nd]) for nd in mTEPES.ndv)
        setattr(OptModel, f'eTotalVPenalty_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalVPenalty, doc='voltage setpoint penalty, objective only [MEUR]'))

    def eTotalRElecCost(OptModel,n):
        pCost = pDurN[n] * mTEPES.pENSCost * sum(OptModel.vENS[p,sc,n,nd] for nd in mTEPES.nd)
        if pIndAC:
            # Reactive power not served is priced at the same rate as active. The number is a penalty, not a valuation: its job is to make the slack a
            # last resort and to leave a visible trace in the results when the reactive side cannot be met, rather than an infeasible model.
            pCost += pDurN[n] * mTEPES.pENSCost * sum(OptModel.vQNSPos[p,sc,n,nd] + OptModel.vQNSNeg[p,sc,n,nd] for nd in mTEPES.nd)
        return OptModel.vTotalRElecCost[p,sc,n] == pCost
    setattr(OptModel, f'eTotalRElecCost_{p}_{sc}_{st}', Constraint(mTEPES.n, rule=eTotalRElecCost, doc='elec system reliability cost [MEUR]'))

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Operation cost        o.f.             ... ', round(GeneratingTime), 's')
