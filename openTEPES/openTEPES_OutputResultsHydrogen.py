"""
Open Generation, Storage, and Transmission Operation and Expansion Planning Model with RES and ESS (openTEPES) - November 30, 2026

Hydrogen network operation results.

This module writes the operation of the hydrogen pipeline network: nodal balances per technology, node, and area, pipe flows, utilization, and
not-served hydrogen, plus a Plotly map of the network. The ``oT_selecting_data`` helper stays nested in the function because it builds the hydrogen node and
line frame (``ppa``). The shared flow-series and snapshot-selection helpers live in ``openTEPES_OutputResultsMapCommon``.
"""

import time
import os
import pandas            as     pd
import plotly.graph_objs as     go
from   collections       import defaultdict
from   colour            import Color

# Run as a file (e.g. VS Code "Run Python File"), this module has no package and its relative imports no parent; put the
# repository first on the path and name the package, so that the other modules are imported from it.
if not __package__:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'openTEPES'
from .openTEPES_OutputResultsCommon    import _outdir
from .openTEPES_OutputResultsMapCommon import make_flow_series, pick_snapshot


def NetworkH2OperationResults(DirName, CaseName, OptModel, mTEPES):
    # %% outputting the hydrogen pipeline network operation
    _path = _outdir(DirName, CaseName, mTEPES)
    DIR   = os.path.dirname(__file__)
    StartTime = time.time()

    # evaluate the mutable Param once; each [..]() goes through Pyomo's Param machinery and was repeated once per row of every comprehension below
    pDuration = {(p,sc,n): mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in mTEPES.psn}

    # incoming and outgoing pipelines (pin) (pout)
    pin  = defaultdict(set)
    pout = defaultdict(set)
    for ni,nf,cc in mTEPES.pa:
        pin [nf].add((ni,cc))
        pout[ni].add((nf,cc))

    # nodes to electrolyzers (l2n)
    l2n = defaultdict(set)
    # nodes to fuel heaters using H2 (b2n)
    b2n = defaultdict(set)
    for nd,g in mTEPES.n2g:
        if g in mTEPES.el:
            l2n[nd].add(g)
        if g in mTEPES.hh:
            b2n[nd].add(g)
    # nodes to hydrogen sources (r2n): reformers and import terminals
    r2n = defaultdict(set)
    for nd,sr in mTEPES.n2sr:
        r2n[nd].add(sr)
    # nodes to hydrogen-fired generators (g2n): the balance subtracts the hydrogen they burn
    g2n = defaultdict(set)
    for nd,gg in mTEPES.n2g:
        if gg in mTEPES.h2p:
            g2n[nd].add(gg)

    # nodes to hydrogen stores (s2nd), needed for the balance table to close
    s2nd = defaultdict(set)
    for nd,hs in mTEPES.n2hs:
        s2nd[nd].add(hs)

    g2t = defaultdict(set)
    # electrolyzers to technology (e2t)
    e2t = defaultdict(set)
    for gt,g in mTEPES.t2g:
        g2t[gt].add(g)
        if g in mTEPES.el:
            e2t[gt].add(g)

    # the guard only depends on the node: evaluate it once instead of seven lens per (p,sc,n,ar,nd) tuple
    pNodeActive = {nd for nd in mTEPES.nd if l2n[nd] or b2n[nd] or g2n[nd] or s2nd[nd] or r2n[nd] or pout[nd] or pin[nd]}
    sPSNARND    = [(p,sc,n,ar,nd)    for p,sc,n,ar,nd    in mTEPES.psn*mTEPES.arnd if nd in pNodeActive]
    # the guard only depends on (p,gt), so evaluate it once per pair instead of once per (p,sc,n,ar,nd,gt) tuple of the product below
    pTechActive = {(p,gt): any((p,el) in mTEPES.pes for el in e2t[gt]) or any((p,hh) in mTEPES.phh for hh in g2t[gt]) for p in mTEPES.p for gt in mTEPES.gt}
    sPSNARNDGT  = [(p,sc,n,ar,nd,gt) for p,sc,n,ar,nd,gt in sPSNARND*mTEPES.gt     if pTechActive[p,gt]]

    # node-and-technology member lists, intersected once instead of once per (p,sc,n,ar,nd,gt) tuple; only the period filter stays inside the sums below
    pNodeTechEl = {(nd,gt): [el for el in l2n[nd] if el in e2t[gt]] for nd in mTEPES.nd for gt in mTEPES.gt}
    pNodeTechHh = {(nd,gt): [hh for hh in b2n[nd] if hh in g2t[gt]] for nd in mTEPES.nd for gt in mTEPES.gt}

    OutputResults2 = pd.Series(data=[ sum(OptModel.vESSTotalCharge [p,sc,n,el      ]()*pDuration[p,sc,n]/mTEPES.pProductionFunctionH2      [el] for el in pNodeTechEl[nd,gt] if (p,el) in mTEPES.pes) for p,sc,n,ar,nd,gt in sPSNARNDGT], index=pd.Index(sPSNARNDGT)).to_frame(name='Generation'         ).reset_index().pivot_table(index=['level_0','level_1','level_2','level_3','level_4'], columns='level_5', values='Generation'         , aggfunc='sum')
    OutputResults3 = pd.Series(data=[ sum(OptModel.vTotalOutputHeat[p,sc,n,hh      ]()*pDuration[p,sc,n]*mTEPES.pProductionFunctionH2ToHeat[hh] for hh in pNodeTechHh[nd,gt] if (p,hh) in mTEPES.phh) for p,sc,n,ar,nd,gt in sPSNARNDGT], index=pd.Index(sPSNARNDGT)).to_frame(name='ConsumptionH2ToHeat').reset_index().pivot_table(index=['level_0','level_1','level_2','level_3','level_4'], columns='level_5', values='ConsumptionH2ToHeat', aggfunc='sum')
    OutputResults4 = pd.Series(data=[     OptModel.vH2NS           [p,sc,n,nd      ]()*pDuration[p,sc,n]                                                                                                                                for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenNotServed'  )
    OutputResults5 = pd.Series(data=[    -OptModel.vH2Exc          [p,sc,n,nd      ]()*pDuration[p,sc,n]                                                                                                                                for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenExcess'     )
    OutputResults6 = pd.Series(data=[-      mTEPES.pDemandH2       [p,sc,n,nd      ]  *pDuration[p,sc,n]                                                                                              for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenDemand'     )
    OutputResults7 = pd.Series(data=[-sum(OptModel.vFlowH2         [p,sc,n,nd,nf,cc]()*pDuration[p,sc,n]                                         for nf,cc in pout[nd] if (p,nd,nf,cc) in mTEPES.ppa)  for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenFlowOut'    )
    OutputResults8 = pd.Series(data=[ sum(OptModel.vFlowH2         [p,sc,n,ni,nd,cc]()*pDuration[p,sc,n]                                         for ni,cc in pin [nd] if (p,ni,nd,cc) in mTEPES.ppa)  for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenFlowIn'     )
    # the balance table is in tonnes, as the electricity one is in GWh: every rate takes pLoadLevelDuration, the stage weight times the hours of the level
    OutputResults9 = pd.Series(data=[ sum(OptModel.vH2Production   [p,sc,n,sr      ]()*pDuration[p,sc,n]        for sr in r2n[nd])                                                    for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenProducedNoElec')
    OutputResults12= pd.Series(data=[-sum(OptModel.vTotalOutput      [p,sc,n,h2p     ]()*mTEPES.pProductionFunctionH2ToPower[h2p] for h2p in g2n[nd] if (p,h2p) in mTEPES.pg)*pDuration[p,sc,n] for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='ConsumptionH2ToPower'  )
    OutputResults11= pd.Series(data=[ sum(OptModel.vH2StorDischarge[p,sc,n,hs]() - OptModel.vH2StorCharge[p,sc,n,hs]() for hs in s2nd[nd])*pDuration[p,sc,n] for p,sc,n,ar,nd    in sPSNARND  ], index=pd.Index(sPSNARND  )).to_frame(name='HydrogenStorageNet'    )
    OutputResults  = pd.concat([OutputResults2, OutputResults3, OutputResults4, OutputResults5, OutputResults6, OutputResults7, OutputResults8, OutputResults9, OutputResults11, OutputResults12], axis=1)

    # Merge duplicate columns that arise when a technology belongs to multiple generator sets
    if OutputResults.columns.duplicated().any():
        OutputResults = OutputResults.T.groupby(level=0).sum().T

    # stack and reset_index once: the three pivots consume the same stacked frame
    StackedResults = OutputResults.stack().reset_index()
    StackedResults.pivot_table(index=['level_0','level_1','level_2','level_3','level_4'], columns='level_5', values=0, aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel', 'Area', 'Node'], axis=0).oT.write(f'{_path}/oT_Result_BalanceHydrogenPerTech_{CaseName}.csv', sep=',')
    StackedResults.pivot_table(index=['level_0','level_1','level_2'          ,'level_5'], columns='level_4', values=0, aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel', 'Technology'  ], axis=0).oT.write(f'{_path}/oT_Result_BalanceHydrogenPerNode_{CaseName}.csv', sep=',')
    StackedResults.pivot_table(index=['level_0','level_1'                    ,'level_5'], columns='level_3', values=0, aggfunc='sum').rename_axis(['Period', 'Scenario'             , 'Technology'  ], axis=0).oT.write(f'{_path}/oT_Result_BalanceHydrogenPerArea_{CaseName}.csv', sep=',')

    # the emissions of the hydrogen sources are written apart, since summed with the tonnes of hydrogen of the balance they would stop it closing;
    # in MtCO2 and per source, as those of the generating units, so that they add to GenerationEmission and the area limit reads per source
    if mTEPES.sr:
        sPSNSR = [(p,sc,n,sr) for p,sc,n in mTEPES.psn for sr in mTEPES.sr]
        OutputToFile = pd.Series(data=[OptModel.vH2Production[p,sc,n,sr]()*pDuration[p,sc,n]*mTEPES.pProductionEmissionH2[sr]*1e-6 for p,sc,n,sr in sPSNSR], index=pd.Index(sPSNSR))
        OutputToFile.to_frame(name='MtCO2').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='MtCO2', aggfunc='sum').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_NetworkH2SourceEmission_{CaseName}.csv', sep=',')

    # only with pipes: psnpa is empty otherwise, with a single index level
    if mTEPES.pa:
        OutputToFile = pd.Series(data=[OptModel.vFlowH2[p,sc,n,ni,nf,cc]() for p,sc,n,ni,nf,cc in mTEPES.psnpa], index=mTEPES.psnpa)
        OutputToFile.index.names = ['Period', 'Scenario', 'LoadLevel', 'InitialNode', 'FinalNode', 'Circuit']
        OutputToFile = pd.pivot_table(OutputToFile.to_frame(name='tH2/h'), values='tH2/h', index=['Period', 'Scenario', 'LoadLevel'], columns=['InitialNode', 'FinalNode', 'Circuit'], fill_value=0.0).rename_axis([None, None, None], axis=1)
        OutputToFile.reset_index().oT.write(f'{_path}/oT_Result_NetworkFlowH2PerNode_{CaseName}.csv', index=False, sep=',')

        # tolerance to avoid division by 0
        pEpsilon = 1e-6

        pNTCFrwEps   = {(ni,nf,cc): mTEPES.pH2PipeNTCFrw[ni,nf,cc]+pEpsilon for ni,nf,cc in mTEPES.pa}
        pNTCBckEps   = {(ni,nf,cc): mTEPES.pH2PipeNTCBck[ni,nf,cc]+pEpsilon for ni,nf,cc in mTEPES.pa}
        OutputToFile = pd.Series(data=[max(OptModel.vFlowH2[p,sc,n,ni,nf,cc]()/pNTCFrwEps[ni,nf,cc],-OptModel.vFlowH2[p,sc,n,ni,nf,cc]()/pNTCBckEps[ni,nf,cc]) for p,sc,n,ni,nf,cc in mTEPES.psnpa], index=mTEPES.psnpa)
        OutputToFile.index.names = ['Period', 'Scenario', 'LoadLevel', 'InitialNode', 'FinalNode', 'Circuit']
        OutputToFile = pd.pivot_table(OutputToFile.to_frame(name='p.u.'), values='p.u.', index=['Period', 'Scenario', 'LoadLevel'], columns=['InitialNode', 'FinalNode', 'Circuit'], fill_value=0.0).rename_axis([None, None, None], axis=1)
        OutputToFile.reset_index().oT.write(f'{_path}/oT_Result_NetworkH2Utilization_{CaseName}.csv', index=False, sep=',')

    # r2n too, so a node supplied only by a reformer reports its unserved hydrogen; built once and reused by the excess table below
    sPSNND = [(p,sc,n,nd) for p,sc,n,nd in mTEPES.psnnd if nd in pNodeActive]
    OutputToFile = pd.Series(data=[OptModel.vH2NS[p,sc,n,nd]() for p,sc,n,nd in sPSNND], index=pd.Index(sPSNND))
    OutputToFile.to_frame(name='tH2/h').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='tH2/h').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_NetworkHNS_{CaseName}.csv', sep=',')

    OutputToFile = pd.Series(data=[OptModel.vH2Exc[p,sc,n,nd]() for p,sc,n,nd in sPSNND], index=pd.Index(sPSNND))
    OutputToFile.to_frame(name='tH2/h').reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values='tH2/h').rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_NetworkH2Excess_{CaseName}.csv', sep=',')

    # hydrogen storage output: scoped to gg, so the generation writer never sees it
    if mTEPES.hs:
        # the inventory is a stock in tH2; what goes in and out of the store is a rate, as charge and discharge are powers on the electricity side
        for _var, _nm, _unit in ((OptModel.vH2Inventory, 'Inventory', 'tH2'), (OptModel.vH2StorCharge, 'Charge', 'tH2/h'),
                                 (OptModel.vH2StorDischarge, 'Discharge', 'tH2/h')):
            _s = pd.Series(data=[_var[p,sc,n,hs]() for p,sc,n,hs in mTEPES.psn*mTEPES.hs],
                           index=pd.Index(list(mTEPES.psn*mTEPES.hs)))
            _s.to_frame(name=_unit).reset_index().pivot_table(index=['level_0','level_1','level_2'], columns='level_3', values=_unit).rename_axis(['Period', 'Scenario', 'LoadLevel'], axis=0).rename_axis([None], axis=1).oT.write(f'{_path}/oT_Result_HydrogenStorage{_nm}_{CaseName}.csv', sep=',')

    # the CSV part ends here; report its time and restart the clock, so the map print below measures only the map instead of repeating the whole elapsed time
    WritingResultsTime = time.time() - StartTime
    StartTime = time.time()
    print('Writing    hydrogen operation results  ... ', round(WritingResultsTime), 's')

    # nothing to draw without pipes: line_df below would have no columns to index
    if not mTEPES.pa:
        return

    # plot hydrogen network map
    # Sub functions
    def oT_selecting_data(p,sc,n):
        # Nodes data
        # build each column in one pass instead of writing three scalar .loc cells per node. Nodes that have no zone keep the defaults the columns used to be
        # initialised with, which is what the loop left them at by never visiting them
        # a comprehension, NOT dict(mTEPES.ndzn): dict() on a Pyomo scalar Set goes through the component API and yields {None: <the Set>}, never the elements
        pNode2Zone = {nd: zn for nd,zn in mTEPES.ndzn}
        loc_df = pd.Series(data=[mTEPES.pNodeLat[i] for i in mTEPES.nd], index=mTEPES.nd).to_frame(name='Lat')
        loc_df['Lon'   ] = [mTEPES.pNodeLon[nd]          if nd in pNode2Zone else 0.0 for nd in loc_df.index]
        loc_df['Zone'  ] = [pNode2Zone[nd]               if nd in pNode2Zone else ''  for nd in loc_df.index]
        loc_df['Demand'] = [mTEPES.pDemandH2[p,sc,n,nd]  if nd in pNode2Zone else 0.0 for nd in loc_df.index]
        loc_df['Size'  ] = 15.0

        loc_df = loc_df.reset_index()

        # Edges data
        OutputToFile = make_flow_series(OptModel.vFlowH2, mTEPES.psnpa, 1, mTEPES.ppa)
        OutputToFile.index.names = ['Period', 'Scenario', 'LoadLevel', 'InitialNode', 'FinalNode', 'Circuit']
        OutputToFile = OutputToFile.to_frame(name='tH2/h')

        # tolerance to avoid division by 0
        pEpsilon = 1e-6

        line_df = pd.DataFrame(data={'NTCFrw': pd.Series(data=[mTEPES.pH2PipeNTCFrw[i] + pEpsilon for i in mTEPES.pa], index=mTEPES.pa),
                                     'NTCBck': pd.Series(data=[mTEPES.pH2PipeNTCBck[i] + pEpsilon for i in mTEPES.pa], index=mTEPES.pa)}, index=mTEPES.pa)
        line_df = line_df.groupby(level=[0,1]).sum(numeric_only=False)

        ncolors = 11
        colors = list(Color('lightgreen').range_to(Color('darkred'), ncolors))
        # hex, not 'rgb'+str(x.rgb): colour's .rgb components are 0-1 while CSS rgb() expects 0-255, so the browser rounded every line to near-black
        colors = [x.hex_l for x in colors]

        # accumulate per node pair in plain dictionaries and write the columns once at the end. Reading and writing line_df.loc[(ni,nf),'col'] meant about
        # fifteen scalar lookups on a MultiIndex per pipe. The sequence of updates is unchanged: utilization and color come from the accumulated flow, so
        # only the last circuit of a pair leaves the correct value, exactly as before
        pTH2    = OutputToFile['tH2/h'].to_dict()
        pNTCFrw = line_df['NTCFrw' ].to_dict()
        pNTCBck = line_df['NTCBck' ].to_dict()
        pFlow   = defaultdict(float)
        pCirc   = defaultdict(int  )
        pUtil   = {}
        pColor  = {}
        pLon    = {}
        pLat    = {}

        for ni,nf,cc in mTEPES.pa:
            if (p,ni,nf,cc) in mTEPES.ppa:
                pFlow[ni,nf] += pTH2[p,sc,n,ni,nf,cc]
                pUtil[ni,nf]  = max(pFlow[ni,nf]/pNTCFrw[ni,nf],-pFlow[ni,nf]/pNTCBck[ni,nf])*100.0
                pLon [ni,nf]  = (mTEPES.pNodeLon[ni]+mTEPES.pNodeLon[nf]) * 0.5
                pLat [ni,nf]  = (mTEPES.pNodeLat[ni]+mTEPES.pNodeLat[nf]) * 0.5
                pCirc[ni,nf] += 1

                pColorIndex   = min(int(pUtil[ni,nf] // 10), ncolors-1)
                pColor[ni,nf] = colors[max(pColorIndex, 0)]

        # the defaults below are the ones the columns used to be initialized with, so node pairs left untouched by the loop keep exactly the same values
        line_df['vFlowH2'    ] = [pFlow .get(pa, 0.0) for pa in line_df.index]
        line_df['utilization'] = [pUtil .get(pa, 0.0) for pa in line_df.index]
        line_df['color'      ] = [pColor.get(pa, '' ) for pa in line_df.index]
        line_df['width'      ] = 3.0
        line_df['lon'        ] = [pLon  .get(pa, 0.0) for pa in line_df.index]
        line_df['lat'        ] = [pLat  .get(pa, 0.0) for pa in line_df.index]
        line_df['ni'         ] = [ni if (ni,nf) in pCirc else '' for ni,nf in line_df.index]
        line_df['nf'         ] = [nf if (ni,nf) in pCirc else '' for ni,nf in line_df.index]
        line_df['cc'         ] = [pCirc .get(pa, 0  ) for pa in line_df.index]

        # Rounding to decimals of the numerical columns
        line_df = line_df.round(decimals=2)

        return loc_df, line_df

    p, sc, n = pick_snapshot(mTEPES)

    loc_df, line_df = oT_selecting_data(p,sc,n)

    # Making the network
    # Get node position dict
    x, y = loc_df['Lon'].values, loc_df['Lat'].values
    pos_dict = {}
    for index, iata in enumerate(loc_df['index']):
        pos_dict[iata] = (x[index], y[index])

    # Setting up the figure
    with open(os.path.join(DIR, 'openTEPES.mapbox_token')) as f:
        token = f.read()

    fig = go.Figure()

    # Add nodes
    fig.add_trace(go.Scattermapbox(lat=loc_df['Lat'], lon=loc_df['Lon'], mode='markers', marker=go.scattermapbox.Marker(size=loc_df['Size']*10, sizeref=1.1, sizemode='area', color='LightSkyBlue',), hoverinfo='text', text='<br>Node: ' + loc_df['index'] + '<br>[Lon, Lat]: ' + '(' + loc_df['Lon'].astype(str) + ', ' + loc_df['Lat'].astype(str) + ')' + '<br>Zone: ' + loc_df['Zone'] + '<br>Demand: ' + loc_df['Demand'].astype(str) + ' tH2/h',))

    # Add edges
    for ni,nf,cc in mTEPES.pa:
        if (p,ni,nf,cc) in mTEPES.ppa:
            fig.add_trace(go.Scattermapbox(lon=[pos_dict[ni][0], pos_dict[nf][0]], lat=[pos_dict[ni][1], pos_dict[nf][1]], mode='lines+markers', marker=dict(size=0, showscale=True, colorbar={'title': 'Utilization [%]', 'title_side': 'top', 'thickness': 8, 'ticksuffix': '%'}, colorscale=[[0, 'lightgreen'], [1, 'darkred']], cmin=0, cmax=100,), line=dict(width=line_df.loc[(ni,nf),'width'], color=line_df.loc[(ni,nf),'color']), opacity=1, hoverinfo='text', textposition='middle center',))

    # Add legends related to the lines
    fig.add_trace(go.Scattermapbox(lat=line_df['lat'], lon=line_df['lon'], mode='markers', marker=go.scattermapbox.Marker(size=20, sizeref=1.1, sizemode='area', color='LightSkyBlue',), opacity=0, hoverinfo='text', text='<br>Line: '+line_df['ni']+' → '+line_df['nf']+'<br># circuits: '+line_df['cc'].astype(str)+'<br>NTC Forward: '+line_df['NTCFrw'].astype(str)+'<br>NTC Backward: '+line_df['NTCBck'].astype(str)+'<br>Power flow: '+line_df['vFlowH2'].astype(str)+'<br>Utilization [%]: '+line_df['utilization'].astype(str),))

    # Setting up the layout
    fig.update_layout(title={'text': f'Hydrogen Network: {CaseName}<br>Period: {p}; Scenario: {sc}; LoadLevel: '+n, 'x': 0.5, 'xanchor': 'center', 'yanchor': 'top'}, font=dict(size=14), hovermode='closest', geo=dict(projection_type='azimuthal equal area', showland=True,), mapbox=dict(style='dark', accesstoken=token, bearing=0, center=dict(lat=(loc_df['Lat'].max()+loc_df['Lat'].min())*0.5, lon=(loc_df['Lon'].max()+loc_df['Lon'].min())*0.5), pitch=0, zoom=5), showlegend=False,)

    # Saving the figure
    fig.write_html(f'{_path}/oT_Plot_MapNetworkH2_{CaseName}.html')

    PlottingNetMapsTime = time.time() - StartTime
    print('Plotting   hydrogen  network     maps  ... ', round(PlottingNetMapsTime), 's')
