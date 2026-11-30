"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - November 29, 2026

openTEPES.openTEPES_ModelFormulationInvestment — investment variables and constraints (electricity, hydro, H2, heat) plus the installed-capacity, adequacy-reserve-margin and emission / RES-energy limits.
"""
from __future__ import annotations

import time
import math
from collections import defaultdict
from pyomo.environ import Constraint, Expression

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_DataConfiguration import AreaHasEmissions


def InvestmentElecModelFormulation(OptModel, mTEPES, pIndLogConsole):
    print('Investment elec      model formulation ****')

    StartTime = time.time()

    pIndElecInvest = len(mTEPES.gc) + len(mTEPES.gd) + len(mTEPES.lc) > 0 or (mTEPES.pIndACPowerFlow() and len(mTEPES.shc) + len(mTEPES.sqc) > 0)

    def eTotalICost(OptModel):
        if not (pIndElecInvest or mTEPES.rn or mTEPES.pc or mTEPES.hc):
            return Constraint.Skip
        vICost = 0.0
        if pIndElecInvest:
            vICost += sum(mTEPES.pDiscountedWeight[p] * OptModel.vTotalFElecCost [p] for p in mTEPES.p)
        if mTEPES.rn:
            vICost += sum(mTEPES.pDiscountedWeight[p] * OptModel.vTotalFHydroCost[p] for p in mTEPES.p)
        if mTEPES.pc:
            vICost += sum(mTEPES.pDiscountedWeight[p] * OptModel.vTotalFH2Cost   [p] for p in mTEPES.p)
        if mTEPES.hc:
            vICost += sum(mTEPES.pDiscountedWeight[p] * OptModel.vTotalFHeatCost [p] for p in mTEPES.p)
        return OptModel.vTotalICost == vICost
    OptModel.eTotalICost = Constraint(rule=eTotalICost, doc='system fixed cost [MEUR]')

    # Candidate bus shunts are priced here alongside the other electricity-system investments. Without this the shunt investment variable appears only
    # in the disjunctions that switch its reactive injection on, so the device is free and the model builds every one that helps.
    pShuntInvest = mTEPES.pIndACPowerFlow() and bool(mTEPES.shc)
    pSynchInvest = mTEPES.pIndACPowerFlow() and bool(mTEPES.sqc)

    # This function is also called with the Benders master model, which declares only the generation and network investment variables. Rather than let
    # that surface as an AttributeError deep in an expression, say what is wrong. Even with the variables added the decomposition would be incomplete,
    # because eBd_Cuts carries no term for these decisions — so this is a real limitation, not a missing declaration.
    if (pShuntInvest and not hasattr(OptModel, 'vShuntInvest')) or (pSynchInvest and not hasattr(OptModel, 'vSynchInvest')):
        raise ValueError('AC shunt or synchronous condenser candidates are not supported by the Benders decomposition path: the master model carries '
                         'no variable for them and the cuts carry no term. Run with IndCompleteProblem = 1.')

    # building block of eTotalFElecCost: investment plus O&M fixed cost of the capacity of candidate eb installed up to period p. vGenerationInvest is
    # CUMULATIVE (eConsecutiveGenInvest keeps it non-decreasing across periods), so each increment vGenerationInvest[pp] - vGenerationInvest[pp-1] must
    # be priced with the investment factor pGenInvestFactor[pp,eb] of the period pp it was BUILT in, not with the factor of the period p being reported.
    # The O&M fixed cost pGenOMFixedCost [MEUR/year] is paid every year on the capacity in place, so it multiplies the cumulative variable directly and
    # the investment factor never touches it
    def xGenInvestCost(OptModel,p,eb):
        # with every factor of the unit at 1.0 (the default when Data_GenerationInvestmentFactor is not given) the increments telescope and the plain
        # cumulative formula avoids building the long per-period expression
        if all(mTEPES.pGenInvestFactor[pp,eb] == 1.0 for pp in mTEPES.p if (pp,eb) in mTEPES.peb):
            return (mTEPES.pGenInvestCost[eb] + mTEPES.pGenOMFixedCost[eb]) * OptModel.vGenerationInvest[p,eb]
        # walk the ordered periods up to and including p, pricing each increment at its build-period factor; vPrev carries the cumulative variable of
        # the previous period with data for this unit (0.0 before the first one), so the expression stays linear in vGenerationInvest
        vCost, vPrev = 0.0, 0.0
        for pp in mTEPES.p:
            if (pp,eb) in mTEPES.peb:
                vCost += mTEPES.pGenInvestFactor[pp,eb] * (OptModel.vGenerationInvest[pp,eb] - vPrev)
                vPrev  = OptModel.vGenerationInvest[pp,eb]
            if pp == p:
                break
        return mTEPES.pGenInvestCost[eb] * vCost + mTEPES.pGenOMFixedCost[eb] * OptModel.vGenerationInvest[p,eb]
    OptModel.xGenInvestCost = Expression(mTEPES.peb, rule=xGenInvestCost, doc='generation investment and O&M fixed cost of the capacity installed up to each period [MEUR]')

    def eTotalFElecCost(OptModel,p):
        if not (mTEPES.gc or mTEPES.gd or mTEPES.lc or pShuntInvest or pSynchInvest):
            return Constraint.Skip
        return (OptModel.vTotalFElecCost[p] == sum(                                 OptModel.xGenInvestCost      [p,gc] for gc       in mTEPES.gc if       (p,gc) in mTEPES.pgc) +
                                               sum((mTEPES.pGenRetireCost    [gd] -
                                                    mTEPES.pGenOMFixedCost   [gd])* OptModel.vGenerationRetire   [p,gd] for gd       in mTEPES.gd if       (p,gd) in mTEPES.pgd) +
                                               sum(mTEPES.pNetFixedCost[ni,nf,cc] * OptModel.vNetworkInvest[p,ni,nf,cc] for ni,nf,cc in mTEPES.lc if (p,ni,nf,cc) in mTEPES.plc) +
                                              (sum(mTEPES.pShuntFixedCost    [sh] * OptModel.vShuntInvest        [p,sh] for sh       in mTEPES.shc if      (p,sh) in mTEPES.pshc) if pShuntInvest else 0.0) +
                                              (sum(mTEPES.pSynchFixedCost    [sq] * OptModel.vSynchInvest        [p,sq] for sq       in mTEPES.sqc if      (p,sq) in mTEPES.psqc) if pSynchInvest else 0.0) )
    OptModel.eTotalFElecCost = Constraint(mTEPES.p, rule=eTotalFElecCost, doc='electricity system fixed cost [MEUR]')

    def eConsecutiveGenInvest(OptModel,p,gc):
        if not mTEPES.gc or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),gc) not in mTEPES.pgc:
            return Constraint.Skip
        return OptModel.vGenerationInvest    [mTEPES.p.prev(p,1),gc      ] <= OptModel.vGenerationInvest    [p,gc      ]
    OptModel.eConsecutiveGenInvest = Constraint(mTEPES.pgc, rule=eConsecutiveGenInvest, doc='generation investment in consecutive periods')

    def eConsecutiveGenRetire(OptModel,p,gd):
        if not mTEPES.gd or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),gd) not in mTEPES.pgd:
            return Constraint.Skip
        return OptModel.vGenerationRetire    [mTEPES.p.prev(p,1),gd      ] <= OptModel.vGenerationRetire    [p,gd      ]
    OptModel.eConsecutiveGenRetire = Constraint(mTEPES.pgd, rule=eConsecutiveGenRetire, doc='generation retirement in consecutive periods')

    def eConsecutiveNetInvest(OptModel,p,ni,nf,cc):
        if not mTEPES.lc or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),ni,nf,cc) not in mTEPES.plc:
            return Constraint.Skip
        return OptModel.vNetworkInvest       [mTEPES.p.prev(p,1),ni,nf,cc] <= OptModel.vNetworkInvest       [p,ni,nf,cc]
    OptModel.eConsecutiveNetInvest = Constraint(mTEPES.plc, rule=eConsecutiveNetInvest, doc='electric network investment in consecutive periods')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('G&T electr investment o.f./constraints ... ', round(GeneratingTime), 's')


# @profile
def InvestmentHydroModelFormulation(OptModel, mTEPES, pIndLogConsole):
    print('Investment hydro     model formulation ****')

    StartTime = time.time()

    def eTotalFHydroCost(OptModel,p):
        return OptModel.vTotalFHydroCost[p] == sum(mTEPES.pRsrInvestCost[rc] * OptModel.vReservoirInvest[p,rc] for rc in mTEPES.rn if (p,rc) in mTEPES.prc)
    OptModel.eTotalFHydroCost = Constraint(mTEPES.p, rule=eTotalFHydroCost, doc='system fixed hydro cost [MEUR]')

    def eConsecutiveRsrInvest(OptModel,p,rc):
        if not mTEPES.rn or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),rc) not in mTEPES.prc:
            return Constraint.Skip
        return OptModel.vReservoirInvest     [mTEPES.p.prev(p,1),rc      ] <= OptModel.vReservoirInvest     [p,rc      ]
    OptModel.eConsecutiveRsrInvest = Constraint(mTEPES.prc, rule=eConsecutiveRsrInvest, doc='reservoir investment in consecutive periods')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Hydro      investment o.f./constraints ... ', round(GeneratingTime), 's')


# @profile
def InvestmentH2ModelFormulation(OptModel, mTEPES, pIndLogConsole):
    print('Investment H2        model formulation ****')

    StartTime = time.time()

    def eTotalFH2Cost(OptModel,p):
        return OptModel.vTotalFH2Cost[p] == sum(mTEPES.pH2PipeFixedCost[ni,nf,cc] * OptModel.vH2PipeInvest[p,ni,nf,cc] for ni,nf,cc in mTEPES.pc if (p,ni,nf,cc) in mTEPES.ppc)
    OptModel.eTotalFH2Cost = Constraint(mTEPES.p, rule=eTotalFH2Cost, doc='system fixed H2 cost [MEUR]')

    def eConsecutiveNetH2Invest(OptModel,p,ni,nf,cc):
        if not mTEPES.pc or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),ni,nf,cc) not in mTEPES.ppc:
            return Constraint.Skip
        return OptModel.vH2PipeInvest        [mTEPES.p.prev(p,1),ni,nf,cc] <= OptModel.vH2PipeInvest        [p,ni,nf,cc]
    OptModel.eConsecutiveNetH2Invest = Constraint(mTEPES.ppc, rule=eConsecutiveNetH2Invest, doc='H2 pipe network investment in consecutive periods')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('H2         investment o.f./constraints ... ', round(GeneratingTime), 's')


# @profile
def InvestmentHeatModelFormulation(OptModel, mTEPES, pIndLogConsole):
    print('Investment heat      model formulation ****')

    StartTime = time.time()

    def eTotalFHeatCost(OptModel,p):
        return OptModel.vTotalFHeatCost[p] == sum(mTEPES.pHeatPipeFixedCost[ni,nf,cc] * OptModel.vHeatPipeInvest[p,ni,nf,cc] for ni,nf,cc in mTEPES.hc if (p,ni,nf,cc) in mTEPES.phc)
    OptModel.eTotalFHeatCost = Constraint(mTEPES.p, rule=eTotalFHeatCost, doc='system fixed heat cost [MEUR]')

    def eConsecutiveNetHeatInvest(OptModel,p,ni,nf,cc):
        if not mTEPES.hc or p == mTEPES.p.first() or (mTEPES.p.prev(p,1),ni,nf,cc) not in mTEPES.phc:
            return Constraint.Skip
        return OptModel.vHeatPipeInvest      [mTEPES.p.prev(p,1),ni,nf,cc] <= OptModel.vHeatPipeInvest      [p,ni,nf,cc]
    OptModel.eConsecutiveNetHeatInvest = Constraint(mTEPES.phc, rule=eConsecutiveNetHeatInvest, doc='heat pipe network investment in consecutive periods')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Heat       investment o.f./constraints ... ', round(GeneratingTime), 's')


def GenerationOperationElecModelFormulationInvestment(OptModel, mTEPES, pIndLogConsole, p, sc, st):
    print('Investment & operation var constraints ****')

    StartTime = time.time()

    g2a = defaultdict(set)
    for ar,g in mTEPES.a2g:
        g2a[ar].add(g)

    # n-invariant part of each skip condition, evaluated once per unit instead of once per (load level, unit) row
    pSkipGenCommGc = {gc: gc in mTEPES.eh or gc in mTEPES.bc or gc not in mTEPES.nr or (p,gc) not in mTEPES.pgc for gc in mTEPES.gc}
    pMustRunGc     = {gc: mTEPES.pMustRun[gc] for gc in mTEPES.gc}
    pSkipESSCommEc = {ec: (p,ec) not in mTEPES.pec or mTEPES.pIndBinStorInvest[ec] == 0 for ec in mTEPES.ec}
    pSkipGenCapGc  = {gc: gc in mTEPES.bc or (p,gc) not in mTEPES.pgc for gc in mTEPES.gc}
    pInPecEc       = {ec: (p,ec) in mTEPES.pec for ec in mTEPES.ec}
    pSkipGenCommGd = {gd: gd in mTEPES.eh or gd not in mTEPES.nr or (p,gd) not in mTEPES.pgd or mTEPES.pMustRun[gd] for gd in mTEPES.gd}
    pInPgdGd       = {gd: (p,gd) in mTEPES.pgd for gd in mTEPES.gd}

    # only thermal generators and ESS units can be committed, i.e. must run or not, depending on the installed capacity
    def eInstallGenComm(OptModel,n,gc):
        if pSkipGenCommGc[gc] or (mTEPES.pMinPowerElec[p,sc,n,gc] == 0.0 and mTEPES.pConstantVarCost[p,sc,n,gc] == 0.0):
            return Constraint.Skip
        if pMustRunGc[gc] == 0:
            return OptModel.vCommitment[p,sc,n,gc] <= OptModel.vGenerationInvest[p,gc]
        else:
            return OptModel.vCommitment[p,sc,n,gc] == OptModel.vGenerationInvest[p,gc]
    setattr(OptModel, f'eInstallGenComm_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.gc, rule=eInstallGenComm, doc='commitment if installed unit [p.u.]'))

    if pIndLogConsole:
        print('eInstallGenComm           ... ', len(getattr(OptModel, f'eInstallGenComm_{p}_{sc}_{st}')), ' rows')

    def eInstallESSComm(OptModel,n,ec):
        if pSkipESSCommEc[ec]:
            return Constraint.Skip
        return OptModel.vCommitment[p,sc,n,ec] <= OptModel.vGenerationInvest[p,ec]
    setattr(OptModel, f'eInstallESSComm_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.ec, rule=eInstallESSComm, doc='commitment if ESS unit [p.u.]'))

    if pIndLogConsole:
        print('eInstallESSComm           ... ', len(getattr(OptModel, f'eInstallESSComm_{p}_{sc}_{st}')), ' rows')

    def eInstallGenCap(OptModel,n,gc):
        if pSkipGenCapGc[gc] or (mTEPES.pMinPowerElec[p,sc,n,gc] != 0.0 or mTEPES.pConstantVarCost[p,sc,n,gc] != 0.0) or mTEPES.pMaxPowerElec[p,sc,n,gc] == 0.0:
            return Constraint.Skip
        return OptModel.vTotalOutput   [p,sc,n,gc] / mTEPES.pMaxPowerElec [p,sc,n,gc] <= OptModel.vGenerationInvest[p,gc]
    setattr(OptModel, f'eInstallGenCap_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.gc, rule=eInstallGenCap, doc='output if installed gen unit [p.u.]'))

    if pIndLogConsole:
        print('eInstallGenCap            ... ', len(getattr(OptModel, f'eInstallGenCap_{p}_{sc}_{st}')), ' rows')

    def eInstallConESS(OptModel,n,ec):
        if not pInPecEc[ec] or mTEPES.pMaxCharge[p,sc,n,ec] == 0.0:
            return Constraint.Skip
        return OptModel.vESSTotalCharge[p,sc,n,ec] / mTEPES.pMaxCharge[p,sc,n,ec] <= OptModel.vGenerationInvest[p,ec]
    setattr(OptModel, f'eInstallConESS_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.ec, rule=eInstallConESS, doc='consumption if installed ESS unit [p.u.]'))

    if pIndLogConsole:
        print('eInstallConESS            ... ', len(getattr(OptModel, f'eInstallConESS_{p}_{sc}_{st}')), ' rows')

    def eUninstallGenComm(OptModel,n,gd):
        if pSkipGenCommGd[gd] or (mTEPES.pMinPowerElec[p,sc,n,gd] == 0.0 and mTEPES.pConstantVarCost[p,sc,n,gd] == 0.0):
            return Constraint.Skip
        return OptModel.vCommitment[p,sc,n,gd]                                <= 1 - OptModel.vGenerationRetire[p,gd]
    setattr(OptModel, f'eUninstallGenComm_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.gd, rule=eUninstallGenComm, doc='commitment if uninstalled unit [p.u.]'))

    if pIndLogConsole:
        print('eUninstallGenComm         ... ', len(getattr(OptModel, f'eUninstallGenComm_{p}_{sc}_{st}')), ' rows')

    def eUninstallGenCap(OptModel,n,gd):
        if not pInPgdGd[gd] or mTEPES.pMaxPowerElec[p,sc,n,gd] == 0.0:
            return Constraint.Skip
        return OptModel.vTotalOutput[p,sc,n,gd] / mTEPES.pMaxPowerElec[p,sc,n,gd] <= 1 - OptModel.vGenerationRetire[p,gd]
    setattr(OptModel, f'eUninstallGenCap_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.gd, rule=eUninstallGenCap, doc='output if uninstalled gen unit [p.u.]'))

    if pIndLogConsole:
        print('eUninstallGenCap          ... ', len(getattr(OptModel, f'eUninstallGenCap_{p}_{sc}_{st}')), ' rows')

    pExistingFirmCapacity = {ar: sum(mTEPES.pNameplateMaxPowerElec[g] * mTEPES.pAvailability[g]() for g in g2a[ar] if (p,g) in mTEPES.pg and g not in mTEPES.gc and g not in mTEPES.gd) for ar in mTEPES.ar}

    def eAdequacyReserveMarginElec(OptModel,ar):
        if mTEPES.pReserveMargin[p,ar]() and st == mTEPES.Last_st and any(gc for gc in mTEPES.gc if (p,gc) in mTEPES.pgc and gc in g2a[ar]) and pExistingFirmCapacity[ar] <= mTEPES.pDemandElecPeak[p,ar] * mTEPES.pReserveMargin[p,ar]():
            return (pExistingFirmCapacity[ar] +
                    sum(   OptModel.vGenerationInvest[p,gc]  * mTEPES.pNameplateMaxPowerElec[gc] * mTEPES.pAvailability[gc]() for gc in mTEPES.gc if gc in g2a[ar] and (p,gc) in mTEPES.pgc) +
                    sum((1-OptModel.vGenerationRetire[p,gd]) * mTEPES.pNameplateMaxPowerElec[gd] * mTEPES.pAvailability[gd]() for gd in mTEPES.gd if gd in g2a[ar] and (p,gd) in mTEPES.pgd) >= mTEPES.pDemandElecPeak[p,ar] * mTEPES.pReserveMargin[p,ar]())
        else:
            return Constraint.Skip
    setattr(OptModel, f'eAdequacyReserveMarginElec_{p}_{sc}_{st}', Constraint(mTEPES.ar, rule=eAdequacyReserveMarginElec, doc='electricity system adequacy reserve margin [p.u.]'))

    if pIndLogConsole:
        print('eAdeqReserveMarginElec    ... ', len(getattr(OptModel, f'eAdequacyReserveMarginElec_{p}_{sc}_{st}')), ' rows')

    def eMaxSystemEmission(OptModel,ar):
        if math.isinf(mTEPES.pEmission[p,ar]) or st != mTEPES.Last_st or not AreaHasEmissions(mTEPES, p, ar):
            return Constraint.Skip
        # There is an emission limit, there are generating units or hydrogen sources with emissions counted in the Area, and it is the last stage
        return sum(OptModel.vTotalEmissionArea[p,sc,na,ar] for na in mTEPES.na) <= mTEPES.pEmission[p,ar]
    setattr(OptModel, f'eMaxSystemEmission_{p}_{sc}_{st}', Constraint(mTEPES.ar, rule=eMaxSystemEmission, doc='maximum CO2 emission [MtCO2]'))

    if pIndLogConsole:
        print('eMaxSystemEmission        ... ', len(getattr(OptModel, f'eMaxSystemEmission_{p}_{sc}_{st}')), ' rows')

    pTotalDuration = sum(mTEPES.pLoadLevelDuration[p,sc,na]() for na in mTEPES.na)

    def eMinSystemRESEnergy(OptModel,ar):
        if mTEPES.pRESEnergy[p,ar]() == 0.0 or st != mTEPES.Last_st:
            return Constraint.Skip
        return sum(OptModel.vTotalRESEnergyArea[p,sc,na,ar] for na in mTEPES.na)/pTotalDuration >= mTEPES.pRESEnergy[p,ar]/pTotalDuration
    setattr(OptModel, f'eMinSystemRESEnergy_{p}_{sc}_{st}', Constraint(mTEPES.ar, rule=eMinSystemRESEnergy, doc='minimum RES energy, expressed as average power over the stage [GW]'))

    if pIndLogConsole:
        print('eMinSystemRESEnergy       ... ', len(getattr(OptModel, f'eMinSystemRESEnergy_{p}_{sc}_{st}')), ' rows')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Generating operation & investment      ... ', round(GeneratingTime), 's')


# @profile
def GenerationOperationHeatModelFormulationInvestment(OptModel, mTEPES, pIndLogConsole, p, sc, st):
    print('Investment & operation var constraints ****')

    StartTime = time.time()

    g2a = defaultdict(set)
    for ar,g in mTEPES.a2g:
        g2a[ar].add(g)

    def eInstallFHUCap(OptModel,n,bc):
        if (p,bc) not in mTEPES.pbc or mTEPES.pMaxPowerHeat[p,sc,n,bc] == 0.0:
            return Constraint.Skip
        return OptModel.vTotalOutputHeat[p,sc,n,bc] / mTEPES.pMaxPowerHeat[p,sc,n,bc] <= OptModel.vGenerationInvest[p,bc]
    setattr(OptModel, f'eInstallFHUCap_{p}_{sc}_{st}', Constraint(mTEPES.n*mTEPES.bc, rule=eInstallFHUCap, doc='heat production if installed fuel heating unit [p.u.]'))

    if pIndLogConsole:
        print('eInstallFHUCap            ... ', len(getattr(OptModel, f'eInstallFHUCap_{p}_{sc}_{st}')), ' rows')

    pExistingFirmCapacity = {ar: sum(mTEPES.pNameplateMaxPowerHeat[g] * mTEPES.pAvailability[g]() for g in g2a[ar] if (p,g) in mTEPES.pg and g not in mTEPES.gc and g not in mTEPES.gd) for ar in mTEPES.ar}

    def eAdequacyReserveMarginHeat(OptModel,ar):
        if mTEPES.pReserveMarginHeat[p,ar] and st == mTEPES.Last_st and len([gc for gc in g2a[ar] if (p,gc) in mTEPES.pgc]) and pExistingFirmCapacity[ar] <= mTEPES.pDemandHeatPeak[p,ar] * mTEPES.pReserveMarginHeat[p,ar]:
            return (pExistingFirmCapacity[ar] +
                    sum(   OptModel.vGenerationInvest[p,gc]  * mTEPES.pNameplateMaxPowerHeat[gc] * mTEPES.pAvailability[gc]() for gc in mTEPES.gc if gc in g2a[ar] and (p,gc) in mTEPES.pgc) +
                    sum((1-OptModel.vGenerationRetire[p,gd]) * mTEPES.pNameplateMaxPowerHeat[gd] * mTEPES.pAvailability[gd]() for gd in mTEPES.gd if gd in g2a[ar] and (p,gd) in mTEPES.pgd) >= mTEPES.pDemandHeatPeak[p,ar] * mTEPES.pReserveMarginHeat[p,ar])
        else:
            return Constraint.Skip
    setattr(OptModel, f'eAdequacyReserveMarginHeat_{p}_{sc}_{st}', Constraint(mTEPES.ar, rule=eAdequacyReserveMarginHeat, doc='heat system adequacy reserve margin [p.u.]'))

    if pIndLogConsole:
        print('eAdeqReserveMarginHeat    ... ', len(getattr(OptModel, f'eAdequacyReserveMarginHeat_{p}_{sc}_{st}')), ' rows')

    GeneratingTime = time.time() - StartTime
    if pIndLogConsole:
        print('Generating operation & investment      ... ', round(GeneratingTime), 's')
