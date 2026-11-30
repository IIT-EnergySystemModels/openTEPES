"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - November 29, 2026

Energy-storage and reservoir operation results.

This module writes the hourly storage operation: energy outflows, consumption (charging), generation-to-consumption ratio, inventory and its
utilization, and spillage, per unit and per technology, with optional Altair plots. The reservoir function reports hydro reservoir volume, spillage, and marginal water value.
"""

import time
import os
import pandas            as     pd
from   collections       import defaultdict

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_OutputResultsCommon import _outdir, AreaPlots, PiePlots, LinePlots


def ESSOperationResults(DirName, CaseName, OptModel, mTEPES, pIndTechnologyOutput, pIndAreaOutput, pIndPlotOutput):
    # %% outputting the ESS operation
    _path = _outdir(DirName, CaseName, mTEPES)
    StartTime = time.time()

    # output indicators: per unit (0 or 2) and per technology (1 or 2)
    pIndUnitOutput = pIndTechnologyOutput == 0 or pIndTechnologyOutput == 2
    pIndTechOutput = pIndTechnologyOutput == 1 or pIndTechnologyOutput == 2

    # evaluate the mutable Param once; each [..]() goes through Pyomo's Param machinery and was repeated once per row of every comprehension below
    pDuration = {(p,sc,n): mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in mTEPES.psn}

    # generators to area (e2a)
    e2a = defaultdict(set)
    for ar,g in mTEPES.a2g:
        if g in mTEPES.eh:
            e2a[ar].add(g)

    # technology to generators (e2e) (o2e)
    e2e = defaultdict(set)
    o2e = defaultdict(set)
    for gt,g in mTEPES.t2g:
        if g in mTEPES.eh:
            e2e[gt].add(g)
        if g in mTEPES.es:
            o2e[gt].add(g)

    # member-to-technology maps and target indexes for the vectorised technology aggregations below; from_tuples raises on an empty set, hence the guards
    pEs2Tech       = {es: ot for ot in mTEPES.ot for es in o2e[ot]}
    pEh2TechCharge = {eh: et for et in mTEPES.et for eh in e2e[et] if mTEPES.pRatedMaxCharge[eh]}
    pIdxPSNOT      = pd.MultiIndex.from_tuples(mTEPES.psnot) if len(mTEPES.psnot) else None
    pIdxPSNET      = pd.MultiIndex.from_tuples(mTEPES.psnet) if len(mTEPES.psnet) else None

    OutputToFile = pd.Series(data=[OptModel.vEnergyOutflows[p,sc,n,es]() for p,sc,n,es in mTEPES.psnes], index=mTEPES.psnes)
    OutputToFile *= 1e3
    OutputToFile.to_frame(name='MW').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='MW', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationOutflows_{CaseName}.csv', sep=',')

    if pIndTechOutput:
        OutputToFile = OutputToFile[[(p,es) in mTEPES.pes and es in pEs2Tech for p,sc,n,es in OutputToFile.index]].rename(index=pEs2Tech, level=3).groupby(level=[0,1,2,3]).sum().reindex(pIdxPSNOT, fill_value=0.0)
        OutputToFile.to_frame(name='MW').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='MW', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyOutflows_{CaseName}.csv', sep=',')

    # Check if there are any ESS with consumption capabilities
    # If there are none, just skip outputting consumption related files
    if mTEPES.psnehc:
        OutputToFile = pd.Series(data=[OptModel.vESSTotalCharge    [p,sc,n,eh]() for p,sc,n,eh in mTEPES.psnehc], index=mTEPES.psnehc)
        OutputToFile *= -1e3
        OutputToFile.to_frame(name='MW').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='MW', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_Consumption_{CaseName}.csv', sep=',')

        # tolerance to consider that an ESS is not producing or consuming
        pEpsilon = 1e-6
        pRatioValues = []
        for p,sc,n,eh in mTEPES.psnehc:
            pTotalOutput = OptModel.vTotalOutput   [p,sc,n,eh]()
            pTotalCharge = OptModel.vESSTotalCharge[p,sc,n,eh]()
            pRatio       = 0.0
            if pTotalCharge and pTotalOutput <= pEpsilon * mTEPES.pMaxPowerElec[p,sc,n,eh]:
                pRatio = -1.0
            if pTotalOutput and pTotalCharge <= pEpsilon * mTEPES.pMaxCharge   [p,sc,n,eh]:
                pRatio =  1.0
            if pTotalOutput and pTotalCharge and (pTotalOutput > pEpsilon * mTEPES.pMaxPowerElec[p,sc,n,eh] or pTotalCharge > pEpsilon * mTEPES.pMaxCharge[p,sc,n,eh]):
                pRatio = pTotalOutput/pTotalCharge
            pRatioValues.append(pRatio)
        OutputToFile = pd.Series(data=pRatioValues, index=mTEPES.psnehc)
        OutputToFile.to_frame(name='p.u.').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='p.u.', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationConsumptionRatio_{CaseName}.csv', sep=',')

        if pIndTechOutput:
            # single pass over the sparse charging set instead of scanning every unit of every technology per load level
            pTechCharge = defaultdict(float)
            for p,sc,n,eh in mTEPES.psnehc:
                if eh in pEh2TechCharge:
                    pTechCharge[p,sc,n,pEh2TechCharge[eh]] += OptModel.vESSTotalCharge[p,sc,n,eh]()
            OutputToFile = pd.Series(data=[pTechCharge[p,sc,n,et] for p,sc,n,et in mTEPES.psnet], index=mTEPES.psnet)
            OutputToFile *= 1e3
            OutputToFile.to_frame(name='MW').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='MW', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyConsumption_{CaseName}.csv', sep=',')

        OutputToFile = - pd.Series(data=[OptModel.vESSTotalCharge[p,sc,n,eh]() * pDuration[p,sc,n] for p,sc,n,eh in mTEPES.psnehc], index=mTEPES.psnehc)
        if pIndUnitOutput:
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0', 'level_1', 'level_2'], columns='level_3', values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_ConsumptionEnergy_{CaseName}.csv', sep=',')

        if pIndTechOutput:
            OutputToFile = OutputToFile[[(p,eh) in mTEPES.peh and eh in pEh2TechCharge for p,sc,n,eh in OutputToFile.index]].rename(index=pEh2TechCharge, level=3).groupby(level=[0,1,2,3]).sum().reindex(pIdxPSNET, fill_value=0.0)
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0', 'level_1', 'level_2'], columns='level_3', values='GWh').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyConsumptionEnergy_{CaseName}.csv', sep=',')

        if pIndPlotOutput:
            TechnologyCharge = OutputToFile.loc[:, :, :, :]
            for p,sc in mTEPES.ps:
                chart = AreaPlots(p, sc, TechnologyCharge, 'Technology', 'LoadLevel', 'GWh')
                chart.save(f'{_path}/oT_Plot_TechnologyConsumption_{CaseName}_{p}_{sc}.html', embed_options={'renderer': 'svg'})

        if pIndPlotOutput:
            OutputToFile *= -1.0
            # the series is built negative where ConsumptionEnergy is computed and turned positive by the flip above, so the former `sum() < 0.0` test could never
            # pass and this chart was never produced. Ask whether there is any consumption at all, which also avoids an empty pie.
            if (OutputToFile != 0.0).any():
                for p,sc in mTEPES.ps:
                    chart = PiePlots(p, sc, OutputToFile, 'Technology', '%')
                    chart.save(f'{_path}/oT_Plot_TechnologyConsumptionEnergy_{CaseName}_{p}_{sc}.html', embed_options={'renderer': 'svg'})

        if sum(1 for ar in mTEPES.ar if e2a[ar]) > 1:
            if pIndAreaOutput:
                pEh2Tech = {eh: et for et in mTEPES.et for eh in e2e[et]}
                for ar in mTEPES.ar:
                    if len(e2a[ar]):
                        # single pass over the sparse charging set; its keys mark exactly the (p,sc,n,et) rows the old any() guard kept
                        pAreaTech = defaultdict(float)
                        for p,sc,n,eh in mTEPES.psnehc:
                            if eh in e2a[ar] and eh in pEh2Tech:
                                pAreaTech[p,sc,n,pEh2Tech[eh]] += -OptModel.vESSTotalCharge[p,sc,n,eh]() * pDuration[p,sc,n]
                        sPSNET = [(p,sc,n,et) for p,sc,n,et in mTEPES.psnet if (p,sc,n,et) in pAreaTech]
                        if sPSNET:
                            OutputToFile = pd.Series(data=[pAreaTech[p,sc,n,et] for p,sc,n,et in sPSNET], index=pd.Index(sPSNET))
                            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0', 'level_1', 'level_2'], columns='level_3', values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyConsumptionEnergy_{CaseName}_{ar}.csv', sep=',')

                            if pIndPlotOutput:
                                OutputToFile *= -1.0
                                for p,sc in mTEPES.ps:
                                    chart = PiePlots(p, sc, OutputToFile, 'Technology', '%')
                                    chart.save(f'{_path}/oT_Plot_TechnologyConsumptionEnergy_{CaseName}_{p}_{sc}_{ar}.html', embed_options={'renderer': 'svg'})

    OutputToFile = pd.Series(data=[OptModel.vEnergyOutflows    [p,sc,n,es]()*pDuration[p,sc,n] for p,sc,n,es in mTEPES.psnes], index=mTEPES.psnes)
    if pIndUnitOutput:
        OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationOutflowsEnergy_{CaseName}.csv', sep=',')

    if pIndTechOutput:
        OutputToFile = OutputToFile[[(p,es) in mTEPES.pes and es in pEs2Tech for p,sc,n,es in OutputToFile.index]].rename(index=pEs2Tech, level=3).groupby(level=[0,1,2,3]).sum().reindex(pIdxPSNOT, fill_value=0.0)
        OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyOutflowsEnergy_{CaseName}.csv', sep=',')


    # tolerance to avoid division by 0
    pEpsilon = 1e-6

    # the activity test only depends on the unit, and the investment decisions are reused by the utilization and relative-spillage tables below
    pEsActive  = {es for es in mTEPES.es if mTEPES.pTotalMaxCharge[es] or mTEPES.pTotalEnergyInflows[es]}
    pGenInvest = {(p,es): OptModel.vGenerationInvest[p,es]() for p,es in mTEPES.peb if es in mTEPES.ec}
    sPSNES = [(p,sc,n,es) for p,sc,n,es in mTEPES.ps*mTEPES.nesc if (p,es) in mTEPES.pes and es in pEsActive]
    # an empty sPSNES (every ESS without charge capacity and without inflows, or storage cycles longer than the horizon) made pd.Index([]) a flat
    # index, so reset_index() produced an 'index' column instead of level_0..3 and every pivot below crashed with KeyError: skip the inventory and
    # spillage tables altogether, as the consumption block above already does with psnehc
    if sPSNES:
        if pIndUnitOutput:
            OutputToFile = pd.Series(data=[OptModel.vESSInventory[p,sc,n,es]()                                          for p,sc,n,es in sPSNES], index=pd.Index(sPSNES))
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh',               aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationInventory_{CaseName}.csv', sep=',')

            # Inventory-utilization denominator: candidate ESS scale their max storage by the build decision.
            # Compute the scaling inline instead of mutating mTEPES.pMaxStorage, which used to leak the scaled
            # value to any later read of the parameter (the mutation persisted past this function).
            OutputToFile = pd.Series(data=[OptModel.vESSInventory[p,sc,n,es]()/(mTEPES.pMaxStorage[p,sc,n,es]()*(pGenInvest[p,es] if (p,sc,n,es) in mTEPES.psnec else 1.0)+pEpsilon) for p,sc,n,es in sPSNES], index=pd.Index(sPSNES))
            OutputToFile = OutputToFile.fillna(0.0)
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh', dropna=False, aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationInventoryUtilization_{CaseName}.csv', sep=',')

        OutputToFile = pd.Series(data=[OptModel.vESSSpillage[p,sc,n,es]()                                               for p,sc,n,es in sPSNES], index=pd.Index(sPSNES))
        if pIndUnitOutput:
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh',               aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_GenerationSpillage_{CaseName}.csv', sep=',')

        if pIndTechOutput:
            # map each unit to its technology and aggregate, instead of building the (row x technology) cross product
            OutputToFile = OutputToFile[[es in pEs2Tech for p,sc,n,es in OutputToFile.index]].rename(index=pEs2Tech, level=3).groupby(level=[0,1,2,3]).sum()
            OutputToFile.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologySpillage_{CaseName}.csv', sep=',')

    pSpillage1 = []
    pSpillage2 = []
    for p,sc,n,es in mTEPES.psnes:
        pUpperBound = OptModel.vTotalOutput[p,sc,n,es].ub * (pGenInvest[p,es] if es in mTEPES.ec else 1.0) * pDuration[p,sc,n]
        pSpillage1.append(pUpperBound - OptModel.vTotalOutput[p,sc,n,es]()*pDuration[p,sc,n])
        pSpillage2.append(pUpperBound)
    OutputToFile1 = pd.Series(data=pSpillage1, index=mTEPES.psnes)
    OutputToFile2 = pd.Series(data=pSpillage2, index=mTEPES.psnes)
    OutputToFile1 = OutputToFile1.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_3'], values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'Generator'], axis=0).rename_axis([None], axis=1)
    OutputToFile2 = OutputToFile2.to_frame(name='GWh').reset_index().pivot_table(index=['level_0','level_1','level_3'], values='GWh', aggfunc='sum').rename_axis(['Period', 'Scenario', 'Generator'], axis=0).rename_axis([None], axis=1)

    if pIndUnitOutput:
        OutputToFile  = OutputToFile1.div(OutputToFile2)*1e2
        OutputToFile  = OutputToFile.fillna(0.0)
        OutputToFile.rename(columns = {'GWh':'%'}, inplace = True)
        OutputToFile.oT.write(f'{_path}/oT_Result_GenerationSpillageRelative_{CaseName}.csv', sep=',')

    if pIndTechOutput:
        pSpill1 = OutputToFile1['GWh'].to_dict()
        pSpill2 = OutputToFile2['GWh'].to_dict()
        OutputToFile1 = pd.Series(data=[sum(pSpill1[p,sc,es] for es in o2e[ot] if (p,es) in mTEPES.pes) for p,sc,ot in mTEPES.psot], index=mTEPES.psot)
        OutputToFile2 = pd.Series(data=[sum(pSpill2[p,sc,es] for es in o2e[ot] if (p,es) in mTEPES.pes) for p,sc,ot in mTEPES.psot], index=mTEPES.psot)
        OutputToFile  = OutputToFile1.div(OutputToFile2)*1e2
        OutputToFile  = OutputToFile.fillna(0.0)
        OutputToFile.to_frame(name='%').rename_axis(['Period', 'Scenario', 'Technology'], axis=0).oT.write(f'{_path}/oT_Result_TechnologySpillageRelative_{CaseName}.csv', index=True, sep=',')

    WritingResultsTime = time.time() - StartTime
    StartTime = time.time()
    print('Writing         ESS operation results  ... ', round(WritingResultsTime), 's')


# @profile
def ReservoirOperationResults(DirName, CaseName, OptModel, mTEPES, pIndTechnologyOutput, pIndPlotOutput):
    # %% outputting the reservoir operation
    _path = _outdir(DirName, CaseName, mTEPES)
    StartTime = time.time()

    # output indicators: per unit (0 or 2) and per technology (1 or 2)
    pIndUnitOutput = pIndTechnologyOutput == 0 or pIndTechnologyOutput == 2
    pIndTechOutput = pIndTechnologyOutput == 1 or pIndTechnologyOutput == 2

    # evaluate the mutable Params once instead of once per row of the comprehensions below
    pDuration = {(p,sc,n): mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in mTEPES.psn}
    pWeight   = {(p,sc):   mTEPES.pPeriodProb[p,sc]()          for p,sc   in mTEPES.ps }

    # technology to hydro units (o2h)
    o2h = defaultdict(set)
    for ht,g in mTEPES.t2g:
        if g in mTEPES.h:
            o2h[ht].add(g)

    # technology to reservoirs (o2rs): each reservoir is associated with the technology of its downstream hydropower plant, i.e., (rs,h) in r2h
    o2rs = defaultdict(set)
    for rs,h in mTEPES.r2h:
        for ht in mTEPES.ht:
            if (ht,h) in mTEPES.t2g and rs not in o2rs[ht]:
                o2rs[ht].add(rs)

    # tolerance to avoid division by 0
    pEpsilon = 1e-6

    VolumeConstraints = [(p,sc,n,rs) for p,sc,n,rs in mTEPES.ps*mTEPES.nrsc if (p,rs) in mTEPES.prs]
    # twin of the sPSNES guard in ESSOperationResults: an empty VolumeConstraints (reservoir cycles longer than the horizon) made pd.Index([]) a flat
    # index and every pivot below crashed with KeyError on 'level_0'
    if VolumeConstraints:
        if pIndUnitOutput:
            OutputToFile = pd.Series(data=[OptModel.vReservoirVolume[p,sc,n,rs]()                                         for p,sc,n,rs in VolumeConstraints], index=pd.Index(VolumeConstraints))
            OutputToFile.to_frame(name='hm3').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='hm3',               aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_ReservoirVolume_{CaseName}.csv', sep=',')

            OutputToFile = pd.Series(data=[OptModel.vReservoirVolume[p,sc,n,rs]()/(mTEPES.pMaxVolume[p,sc,n,rs]+pEpsilon) for p,sc,n,rs in VolumeConstraints], index=pd.Index(VolumeConstraints))
            OutputToFile = OutputToFile.fillna(0.0)
            OutputToFile.to_frame(name='hm3').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='hm3', dropna=False, aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_ReservoirVolumeUtilization_{CaseName}.csv', sep=',')

        OutputToFile = pd.Series(data=[OptModel.vReservoirSpillage[p,sc,n,rs]()                                           for p,sc,n,rs in VolumeConstraints], index=pd.Index(VolumeConstraints))
        if pIndUnitOutput:
            OutputToFile.to_frame(name='hm3').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='hm3',               aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_ReservoirSpillage_{CaseName}.csv', sep=',')

        if pIndTechOutput:
            pRs2Tech  = {rs: ht for ht in mTEPES.ht for rs in o2rs[ht]}
            pIdxPSNHT = pd.MultiIndex.from_tuples(mTEPES.psnht) if len(mTEPES.psnht) else None
            OutputToFile = OutputToFile[[(n,rs) in mTEPES.nrsc and (p,rs) in mTEPES.prs and rs in pRs2Tech for p,sc,n,rs in OutputToFile.index]].rename(index=pRs2Tech, level=3).groupby(level=[0,1,2,3]).sum().reindex(pIdxPSNHT, fill_value=0.0)
            OutputToFile.to_frame(name='hm3').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='hm3',               aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyReservoirSpillage_{CaseName}.csv', sep=',')

    #%% outputting the water volume values
    sPSSTNES      = [(p,sc,st,n,rs) for p,sc,st,n,rs in mTEPES.s2n*mTEPES.rs if (p,sc,n,rs) in mTEPES.psnrs]
    OutputToFile = pd.Series(data=[abs(mTEPES.pDuals[f"eHydroInventory_{p}_{sc}_{st}('{n}', '{rs}')"])/pWeight[p,sc]/pDuration[p,sc,n]*1e3 for p,sc,st,n,rs in sPSSTNES], index=pd.Index(sPSSTNES))
    if len(OutputToFile):
        OutputToFile.to_frame(name='WaterValue').reset_index().pivot_table(index=['level_0','level_1','level_3'], columns='level_4', values='WaterValue').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_MarginalWaterValue_{CaseName}.csv', sep=',')

    if pIndPlotOutput and len(OutputToFile):
        WaterValue = OutputToFile.to_frame(name='WaterValue').reset_index().pivot_table(index=['level_0','level_1','level_3','level_4'], values='WaterValue').rename_axis(['level_0','level_1','level_2','level_3'], axis=0)
        for p,sc in mTEPES.ps:
            chart = LinePlots(p, sc, WaterValue, 'Generator', 'LoadLevel', 'EUR/dam3')
            chart.save(f'{_path}/oT_Plot_MarginalWaterValue_{CaseName}_{p}_{sc}.html', embed_options={'renderer': 'svg'})

    WritingResultsTime = time.time() - StartTime
    StartTime = time.time()
    print('Writing   reservoir operation results  ... ', round(WritingResultsTime), 's')
