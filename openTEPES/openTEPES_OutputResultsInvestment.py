"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - November 29, 2026

Investment and retirement results.

This module writes the expansion-planning decisions: generation and storage build-out, generation retirements, and transmission line investment.
It reports them per unit, per technology, and per area, with investment cost, LCOE, and cost-per-MW tables, plus optional Altair plots.
"""

import time
import os
import pandas            as     pd
import altair            as     alt
from   collections       import defaultdict

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_OutputResultsCommon import _outdir


# @profile
def InvestmentResults(DirName, CaseName, OptModel, mTEPES, pIndTechnologyOutput, pIndAreaOutput, pIndPlotOutput):
    #%% outputting the investment decisions
    _path = _outdir(DirName, CaseName, mTEPES)
    StartTime = time.time()

    # output indicators: per unit (0 or 2) and per technology (1 or 2)
    pIndUnitOutput = pIndTechnologyOutput == 0 or pIndTechnologyOutput == 2
    pIndTechOutput = pIndTechnologyOutput == 1 or pIndTechnologyOutput == 2

    # generators to technology (g2t)
    g2t = defaultdict(set)
    for gt,g in mTEPES.t2g:
        g2t[gt].add(g)

    pGen2Tech = {g: gt for gt in mTEPES.gt for g in g2t[gt]}

    if mTEPES.eb:

        # generators to area (g2a)
        g2a = defaultdict(set)
        for ar,g in  mTEPES.a2g:
            if g in mTEPES.eb:
                g2a[ar].add(g)

        # tolerance to avoid division by 0
        pEpsilon = 1e-6

        # Saving generation investments
        OutputToFile = pd.Series(data=[OptModel.vGenerationInvest[p,eb]()                                                               for p,eb in mTEPES.peb], index=mTEPES.peb)
        OutputToFile = OutputToFile.fillna(0).to_frame(name='InvestmentDecision').reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Generator'})
        if pIndUnitOutput:
            OutputToFile.pivot_table(index=['Period'], columns=['Generator'], values='InvestmentDecision').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_GenerationInvestmentPerUnit_{CaseName}.csv', index=True, sep=',')
        OutputToFile = OutputToFile.set_index(['Period', 'Generator'])

        OutputToFile = pd.Series(data=[OptModel.vGenerationInvest[p,eb]()*max(mTEPES.pRatedMaxPowerElec[eb],mTEPES.pRatedMaxCharge[eb]) for p,eb in mTEPES.peb], index=mTEPES.peb)
        OutputToFile *= 1e3
        OutputToFile = OutputToFile.fillna(0).to_frame(name='MW').reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Generator'})
        if pIndUnitOutput:
            OutputToFile.pivot_table(index=['Period'], columns=['Generator'], values='MW').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_GenerationInvestment_{CaseName}.csv', index=True, sep=',')
            OutputToFile.pivot_table(index=['Period', 'Generator'], values='MW').rename_axis(['Period', 'Generator'], axis=0).rename(columns={'MW': 'Power [MW]'}, inplace=False).oT.write(f'{_path}/oT_Result_MarketResultsGenerationInvestment_{CaseName}.csv', index=True, sep=',')
        OutputToFile = OutputToFile.set_index(['Period', 'Generator'])

        if sum(1 for ar in mTEPES.ar if len(g2a[ar])) > 1:
            if pIndPlotOutput:
                sPAREB           = [(p,ar,eb) for p,ar,eb in mTEPES.par*mTEPES.eb if (p,eb) in mTEPES.peb and eb in g2a[ar]]
                GenInvestToArea  = pd.Series(data=[OutputToFile['MW'][p,eb] for p,ar,eb in sPAREB], index=pd.Index(sPAREB)).to_frame(name='MW')
                GenInvestToArea.index.names = ['Period', 'Area', 'Generator']
                chart = alt.Chart(GenInvestToArea.reset_index()).mark_bar().encode(x='Generator:O', y='sum(MW):Q', color='Area:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_GenerationInvestmentPerArea_{CaseName}.html', embed_options={'renderer':'svg'})
            if pIndPlotOutput or pIndAreaOutput:
                pTechHasCand = {(p,gt) for p in mTEPES.p for gt in mTEPES.gt if any((p,eb) in mTEPES.peb for eb in g2t[gt])}
                sPARGT       = [(p,ar,gt) for p,ar in mTEPES.par for gt in mTEPES.gt if (p,gt) in pTechHasCand]
                if len(sPARGT):
                    pInvestMW        = OutputToFile['MW'].to_dict()
                    TechInvestToArea = pd.Series(data=[sum(pInvestMW[p,eb] for eb in g2t[gt] & g2a[ar] if (p,eb) in mTEPES.peb) for p,ar,gt in sPARGT], index=pd.MultiIndex.from_tuples(sPARGT)).to_frame(name='MW')
                    TechInvestToArea.index.names = ['Period', 'Area', 'Technology']
                    if pIndPlotOutput:
                        chart = alt.Chart(TechInvestToArea.reset_index()).mark_bar().encode(x='Technology:O', y='sum(MW):Q', color='Area:N', column='Period:N').properties(width=600, height=400)
                        chart.save(f'{_path}/oT_Plot_TechnologyInvestmentPerArea_{CaseName}.html', embed_options={'renderer':'svg'})
                    if pIndAreaOutput:
                        for ar in mTEPES.ar:
                            if g2a[ar]:
                                TechInvestArea = TechInvestToArea.xs(ar, level='Area').copy()
                                TechInvestArea['MW'] = TechInvestArea['MW'].round(2)
                                TechInvestArea.reset_index().pivot_table(index=['Period'], columns=['Technology'], values='MW', aggfunc='sum', fill_value=0).rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_TechnologyInvestment_{CaseName}_{ar}.csv', index=True, sep=',')

        if pIndTechOutput:
            # Ordering data to plot the investment decision
            OutputResults1 = pd.Series(data=[pGen2Tech[eb] for p,eb in mTEPES.peb], index=mTEPES.peb)
            OutputResults1 = OutputResults1.to_frame(name='Technology')
            OutputResults2 = OutputToFile
            OutputResults  = pd.concat([OutputResults1, OutputResults2], axis=1)
            OutputResults.index.names = ['Period', 'Generator']
            OutputResults  = OutputResults.reset_index().groupby(['Period', 'Technology']).sum(numeric_only=True)
            OutputResults['MW'] = round(OutputResults['MW'], 2)
            OutputResults.reset_index().pivot_table(index=['Period'], columns=['Technology'], values='MW').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_TechnologyInvestment_{CaseName}.csv', index=True, sep=',')

            MarketResultsInv = OutputResults.copy()

            if pIndPlotOutput:
                chart = alt.Chart(OutputResults.reset_index()).mark_bar().encode(x='Technology:O', y='sum(MW):Q', color='Technology:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_TechnologyInvestment_{CaseName}.html', embed_options={'renderer':'svg'})

            # Saving and plotting generation investment cost
            OutputResults0 = OutputResults
            # evaluate each discounted investment cost once; it is reused below by GenTechInvestCost
            pGenInvCost    = {(p,eb): mTEPES.pDiscountedWeight[p] * OptModel.xGenInvestCost[p,eb]() for p,eb in mTEPES.peb}
            OutputToFile   = pd.Series(data=[pGenInvCost[p,eb] for p,eb in mTEPES.peb], index=mTEPES.peb)
            OutputToFile   = OutputToFile.fillna(0).to_frame(name='MEUR').reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Generator'}).set_index(['Period', 'Generator'])

            OutputResults1 = pd.Series(data=[pGen2Tech[eb] for p,eb in mTEPES.peb], index=mTEPES.peb)
            OutputResults1 = OutputResults1.to_frame(name='Technology')
            OutputResults2 = OutputToFile
            OutputResults  = pd.concat([OutputResults1, OutputResults2], axis=1)
            OutputResults.index.names = ['Period', 'Generator']
            OutputResults  = OutputResults.reset_index().groupby(['Period', 'Technology']).sum(numeric_only=True)
            OutputResults['MEUR'] = round(OutputResults['MEUR'], 2)

            OutputResults.reset_index().pivot_table(index=['Period'], columns=['Technology'], values='MEUR').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_TechnologyInvestmentCost_{CaseName}.csv', index=True, sep=',')

            MarketResultsInv  = pd.concat([MarketResultsInv, OutputResults], axis=1)

            GenTechInvestCost = pd.Series(data=[sum(pGenInvCost[p,eb]                                             for      eb in                    mTEPES.eb if eb in g2t[gt] and (p,     eb) in mTEPES.peb  ) for p,gt in mTEPES.p*mTEPES.gt], index=mTEPES.p*mTEPES.gt)
            GenTechInvestCost *= 1e3
            # evaluate the discounted weight times duration once per load level instead of once per (load level, unit)
            pWeightDur        = {(p,sc,n): mTEPES.pDiscountedWeight[p] * mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in mTEPES.psn}
            pTechInjection    = defaultdict(float)
            for p,sc,n,eb in mTEPES.psneb:
                pTechInjection[p,pGen2Tech[eb]] += pWeightDur[p,sc,n] * OptModel.vTotalOutput[p,sc,n,eb]()
            GenTechInjection  = pd.Series(data=[pTechInjection[p,gt] for p,gt in mTEPES.p*mTEPES.gt], index=mTEPES.p*mTEPES.gt)
            GenTechInjection.name = 'Generation'
            MarketResultsInv  = pd.concat([MarketResultsInv, GenTechInjection], axis=1)
            LCOE = GenTechInvestCost.div(GenTechInjection + pEpsilon)
            LCOE.name = 'LCOE'
            MarketResultsInv = pd.concat([MarketResultsInv, LCOE], axis=1)
            MarketResultsInv.stack().reset_index().pivot_table(index=['level_0','level_1'], columns='level_2', values=0, aggfunc='sum').rename_axis(['Period', 'Technology'], axis=0).rename(columns={'MW': 'Power [MW]', 'MEUR': 'Cost [MEUR]', 'Generation': 'Discounted generation [GWh]', 'LCOE': 'LCOE [EUR/MWh]'}, inplace=False).oT.write(f'{_path}/oT_Result_MarketResultsTechnologyInvestment_{CaseName}.csv', sep=',')

            if pIndPlotOutput:
                chart = alt.Chart(OutputResults.reset_index()).mark_bar().encode(x='Technology:O', y='sum(MEUR):Q', color='Technology:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_TechnologyInvestmentCost_{CaseName}.html', embed_options={'renderer':'svg'})

            sPGT = [(p,gt) for p,gt in mTEPES.p*mTEPES.gt if any((p,eb) in mTEPES.peb for eb in g2t[gt])]
            OutputResults = pd.Series(data=[OutputResults['MEUR'][p,gt]/(OutputResults0['MW'][p,gt]+pEpsilon) for p,gt in sPGT], index=pd.Index(sPGT)).to_frame(name='MEUR/MW')
            OutputResults.reset_index().pivot_table(index=['level_0'], columns='level_1', values='MEUR/MW').rename_axis(['Period'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_TechnologyInvestmentCostPerMW_{CaseName}.csv', index=True, sep=',')

            if pIndPlotOutput:
                chart = alt.Chart(OutputResults.reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Technology'})).mark_bar().encode(x='Technology:O', y='sum(MEUR/MW):Q', color='Technology:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_TechnologyInvestmentCostPerMW_{CaseName}.html', embed_options={'renderer':'svg'})

    if mTEPES.gd:

        # generators to area (g2a)
        g2a = defaultdict(set)
        for ar,g in mTEPES.a2g:
            if g in mTEPES.gd:
                g2a[ar].add(g)

        # Saving generation retirement
        OutputToFile = pd.Series(data=[OptModel.vGenerationRetire[p,gd]()                                                               for p,gd in mTEPES.pgd], index=mTEPES.pgd)
        OutputToFile = OutputToFile.fillna(0).to_frame(name='RetirementDecision').reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Generator'})
        if pIndUnitOutput:
            OutputToFile.pivot_table(index=['Period'], columns=['Generator'], values='RetirementDecision').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_GenerationRetirementPerUnit_{CaseName}.csv', index=True, sep=',')
        OutputToFile = pd.Series(data=[OptModel.vGenerationRetire[p,gd]()*max(mTEPES.pRatedMaxPowerElec[gd],mTEPES.pRatedMaxCharge[gd]) for p,gd in mTEPES.pgd], index=mTEPES.pgd)
        OutputToFile *= 1e3
        OutputToFile = OutputToFile.fillna(0).to_frame(name='MW'                ).reset_index().rename(columns={'level_0': 'Period', 'level_1': 'Generator'})
        if pIndUnitOutput:
            OutputToFile.pivot_table(index=['Period'], columns=['Generator'], values='MW').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_GenerationRetirement_{CaseName}.csv', index=True, sep=',')
        OutputToFile = OutputToFile.set_index(['Period', 'Generator'])

        if sum(1 for ar in mTEPES.ar if len(g2a[ar])) > 1:
            if pIndPlotOutput:
                sPARGD           = [(p,ar,gd) for p,ar,gd in mTEPES.par*mTEPES.gd if (p,gd) in mTEPES.pgd and gd in g2a[ar]]
                GenRetireToArea  = pd.Series(data=[OutputToFile['MW'][p,gd] for p,ar,gd in sPARGD], index=pd.Index(sPARGD)).to_frame(name='MW')
                GenRetireToArea.index.names = ['Period', 'Area', 'Generator']
                chart = alt.Chart(GenRetireToArea.reset_index()).mark_bar().encode(x='Generator:O', y='sum(MW):Q', color='Area:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_GenerationRetirementPerArea_{CaseName}.html', embed_options={'renderer':'svg'})
                pRetireMW        = OutputToFile['MW'].to_dict()
                TechRetireToArea = pd.Series(data=[sum(pRetireMW[p,gd] for gd in mTEPES.gd if (p,gd) in mTEPES.pgd and gd in g2t[gt] and gd in g2a[ar]) for p,ar,gt in mTEPES.par*mTEPES.gt], index=mTEPES.par*mTEPES.gt).to_frame(name='MW')
                TechRetireToArea.index.names = ['Period', 'Area', 'Technology'    ]
                chart = alt.Chart(TechRetireToArea.reset_index()).mark_bar().encode(x='Technology:O', y='sum(MW):Q', color='Area:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_TechnologyRetirementPerArea_{CaseName}.html', embed_options={'renderer':'svg'})

        if pIndTechOutput:
            # Ordering data to plot the retirement decision
            OutputResults1 = pd.Series(data=[pGen2Tech[gd] for p,gd in mTEPES.pgd], index=mTEPES.pgd)
            OutputResults1 = OutputResults1.to_frame(name='Technology')
            OutputResults2 = OutputToFile
            OutputResults  = pd.concat([OutputResults1, OutputResults2], axis=1)
            OutputResults.index.names = ['Period', 'Generator']
            OutputResults  = OutputResults.reset_index().groupby(['Period', 'Technology']).sum(numeric_only=True)
            OutputResults['MW'] = round(OutputResults['MW'], 2)
            OutputResults.reset_index().pivot_table(index=['Period'], columns=['Technology'], values='MW').rename_axis(['Period'], axis=0).oT.write(f'{_path}/oT_Result_TechnologyRetirement_{CaseName}.csv', index=True, sep=',')

            if pIndPlotOutput:
                chart = alt.Chart(OutputResults.reset_index()).mark_bar().encode(x='Technology:O', y='sum(MW):Q', color='Technology:N', column='Period:N').properties(width=600, height=400)
                chart.save(f'{_path}/oT_Plot_TechnologyRetirement_{CaseName}.html', embed_options={'renderer':'svg'})

    if mTEPES.lc:

        # Saving investment decisions
        OutputToFile = pd.Series(data=[OptModel.vNetworkInvest[p,ni,nf,cc]() for p,ni,nf,cc in mTEPES.plc], index=mTEPES.plc)
        OutputToFile = OutputToFile.fillna(0).to_frame(name='Investment Decision').rename_axis(['Period', 'InitialNode', 'FinalNode', 'Circuit'], axis=0)
        OutputToFile.reset_index().pivot_table(index=['Period'], columns=['InitialNode','FinalNode','Circuit'], values='Investment Decision').rename_axis([None, None, None], axis=1).rename_axis(['Period'], axis=0).reset_index().oT.write(f'{_path}/oT_Result_NetworkInvestmentPerUnit_{CaseName}.csv', index=False, sep=',')
        # OutputToFile = OutputToFile.set_index(['Period', 'InitialNode', 'FinalNode', 'Circuit'])

        # Ordering data to plot the investment decision; the line-type frame is reused by the MWkm table below
        LineTypeFrame  = pd.Series(data=[lt for p,ni,nf,cc,lt in mTEPES.plc*mTEPES.lt if (ni,nf,cc,lt) in mTEPES.pLineType], index=mTEPES.plc).to_frame(name='LineType')
        OutputResults1 = LineTypeFrame
        OutputResults2 = OutputToFile.reset_index().set_index(['Period', 'InitialNode', 'FinalNode', 'Circuit'])
        OutputResults  = pd.concat([OutputResults1, OutputResults2], axis=1)
        OutputResults.index.names = ['Period', 'InitialNode', 'FinalNode', 'Circuit']
        OutputResults  = OutputResults.reset_index().groupby(['LineType', 'Period']).sum(numeric_only=True)
        OutputResults['Investment Decision'] = round(OutputResults['Investment Decision'], 2)

        if pIndPlotOutput:
            chart = alt.Chart(OutputResults.reset_index()).mark_bar().encode(x='LineType:O', y='sum(Investment Decision):Q', color='LineType:N', column='Period:N').properties(width=600, height=400)
            chart.save(f'{_path}/oT_Plot_NetworkInvestment_{CaseName}.html', embed_options={'renderer':'svg'})

        OutputToFile = pd.Series(data=[OptModel.vNetworkInvest[p,ni,nf,cc]()*mTEPES.pLineNTCFrw[ni,nf,cc]*mTEPES.pLineLength[ni,nf,cc]() for p,ni,nf,cc in mTEPES.plc], index=mTEPES.plc)
        OutputToFile *= 1e3
        OutputToFile = OutputToFile.fillna(0).to_frame(name='MWkm').reset_index().rename(columns={'level_0': 'Period', 'level_1': 'InitialNode', 'level_2': 'FinalNode', 'level_3': 'Circuit'})
        OutputToFile.pivot_table(index=['Period'], columns=['InitialNode','FinalNode','Circuit'], values='MWkm').rename_axis([None,None,None], axis=1).rename_axis(['Period'], axis=0).reset_index().oT.write(f'{_path}/oT_Result_NetworkInvestmentMWkm_{CaseName}.csv', index=False, sep=',')

        # Ordering data to plot the investment decision per kilometer
        OutputResults1 = LineTypeFrame
        OutputResults2 = OutputToFile.set_index(['Period', 'InitialNode', 'FinalNode', 'Circuit'])
        OutputResults  = pd.concat([OutputResults1, OutputResults2], axis=1)
        OutputResults.index.names = ['Period', 'InitialNode', 'FinalNode', 'Circuit']
        OutputResults  = OutputResults.reset_index().groupby(['LineType', 'Period']).sum(numeric_only=True)
        OutputResults['MWkm'] = round(OutputResults['MWkm'], 2)

        if pIndPlotOutput:
            chart = alt.Chart(OutputResults.reset_index()).mark_bar().encode(x='LineType:O', y='sum(MWkm):Q', color='LineType:N', column='Period:N')
            chart.save(f'{_path}/oT_Plot_NetworkInvestmentMWkm_{CaseName}.html', embed_options={'renderer':'svg'})

    WritingResultsTime = time.time() - StartTime
    StartTime          = time.time()
    print('Writing            investment results  ... ', round(WritingResultsTime), 's')
