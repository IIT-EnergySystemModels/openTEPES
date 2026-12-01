"""Emissions of the hydrogen sources (issue #243).

A hydrogen source (a reformer or an import terminal) emits ProductionEmissionH2 tCO2 per tonne of hydrogen. Its carbon is charged at the CO2 price of
its area and reported under Emission Cost, as for a generating unit, and ProductionCostH2 carries fuel and O&M only. Its emissions count in the emission
limit of its area, unless NoEmissionLimitH2 says they occur outside the system.
"""
import os
import shutil

import pandas as pd
import pytest

from openTEPES.openTEPES import openTEPES_run

CASES_DIR  = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "openTEPES", "cases"))
EMISSION   = 9.0                        # tCO2/tH2, a reformer without capture
COST       = 0.002                      # MEUR/tH2, fuel and O&M
CO2_PRICE  = 25.0                       # EUR/tCO2, CO2Cost of 9nH2


def _day_of_9nH2(dest_root, pLimit=None, pOutsideLimit=False, pOutput=0):
    """Case 9nH2 reduced to its first 24 load levels without its RES target, with a reformer of 0.5 tH2/h on Node_1 and, optionally, an emission
    limit on Area1 in MtCO2."""
    case_dir = os.path.join(str(dest_root), '9nH2')
    shutil.copytree(os.path.join(CASES_DIR, '9nH2'), case_dir,
                    ignore=shutil.ignore_patterns("openTEPES_*", "oT_Result_*", "oT_Plot_*", "*.html"))
    duration_csv = os.path.join(case_dir, 'oT_Data_Duration_9nH2.csv')
    df = pd.read_csv(duration_csv, index_col=[0, 1, 2])
    df.loc[df.groupby(level=[0, 1]).cumcount().to_numpy() >= 24, 'Duration'] = float('nan')
    df.to_csv(duration_csv)
    res_csv = os.path.join(case_dir, 'oT_Data_RESEnergy_9nH2.csv')
    if os.path.exists(res_csv):
        df = pd.read_csv(res_csv, encoding='utf-8-sig')
        df['RESEnergy'] = 0
        df.to_csv(res_csv, index=False)
    generation_csv = os.path.join(case_dir, 'oT_Data_Generation_9nH2.csv')
    df  = pd.read_csv(generation_csv, encoding='utf-8-sig')
    row = df[df['Generator'] == 'CCGT_4'].copy()
    row['Generator'] = 'SMR_1'
    for c in ('MaximumPower', 'MinimumPower', 'FixedInvestmentCost'):
        row[c] = 0.0
    row['MaximumProductionH2']  = 0.5
    row['ProductionCostH2']     = COST
    row['ProductionEmissionH2'] = EMISSION
    row['NoEmissionLimitH2']    = 'Yes' if pOutsideLimit else 'No'
    df = pd.concat([df, row])
    df['NoEmissionLimitH2'] = df['NoEmissionLimitH2'].fillna('No')
    df.to_csv(generation_csv, index=False)
    dict_csv = os.path.join(case_dir, 'oT_Dict_Generation_9nH2.csv')
    df = pd.read_csv(dict_csv, encoding='utf-8-sig')
    pd.concat([df, pd.DataFrame({df.columns[0]: ['SMR_1']})]).to_csv(dict_csv, index=False)
    if pLimit is not None:
        emission_csv = os.path.join(case_dir, 'oT_Data_Emission_9nH2.csv')
        df = pd.read_csv(emission_csv, encoding='utf-8-sig')
        df['CO2Emission'] = pLimit
        df.to_csv(emission_csv, index=False)
    mTEPES   = openTEPES_run(str(dest_root), '9nH2', 'highs', pOutput, 0)
    pSummary = pd.read_csv(os.path.join(case_dir, 'oT_Result_CostSummary_9nH2.csv'))
    return mTEPES, pSummary[~pSummary['Cost'].str.contains('not in total')]


def _source(mTEPES):
    """Hydrogen of SMR_1 in tonnes per load level, and the period-scenario weight of each load level."""
    pScenFactor = {(p,sc): mTEPES.pDiscountedWeight[p] * mTEPES.pScenProb[p,sc]() for p,sc in mTEPES.ps}
    pTonnes = {(p,sc,n): mTEPES.vH2Production[p,sc,n,'SMR_1']() * mTEPES.pLoadLevelDuration[p,sc,n]() for p,sc,n in mTEPES.psn}
    return pTonnes, pScenFactor


@pytest.mark.solve
def test_the_carbon_of_a_source_is_charged_at_the_co2_price_under_emission_cost(tmp_path):
    mTEPES, pSummary = _day_of_9nH2(tmp_path)
    pTonnes, pScenFactor = _source(mTEPES)
    assert sum(pTonnes.values()) > 0.0
    for p,sc,n in mTEPES.psn:
        assert mTEPES.pCarbonCostH2[p,sc,n,'SMR_1'] == pytest.approx(EMISSION * CO2_PRICE * 1e-6, rel=1e-12)

    # the hydrogen row carries fuel and O&M only; the carbon is in the emission cost, which the generating units of 9nH2 do not reach
    pRow = lambda name: pSummary[pSummary['Cost'] == name]['MEUR'].sum()
    assert pRow('Operation Cost External Hydrogen') == pytest.approx(sum(pScenFactor[p,sc] * COST * t for (p,sc,n), t in pTonnes.items()), rel=1e-9)
    assert pRow('Emission Cost') == pytest.approx(sum(pScenFactor[p,sc] * EMISSION * CO2_PRICE * 1e-6 * t for (p,sc,n), t in pTonnes.items()), rel=1e-9)
    assert pSummary['MEUR'].sum() == pytest.approx(mTEPES.vTotalSCost(), rel=1e-9)


@pytest.mark.solve
def test_an_area_whose_only_emitter_is_a_source_gets_its_emission_limit(tmp_path):
    # 9nH2 has no generating unit with an emission rate: before #243 the limit of Area1 was skipped altogether
    pLimit = 1e-6                                                       # MtCO2, i.e., one tonne
    mTEPES, _ = _day_of_9nH2(tmp_path, pLimit=pLimit)
    pTonnes, _ = _source(mTEPES)
    assert any(len(getattr(mTEPES, c.name)) for c in mTEPES.component_objects() if c.name.startswith('eMaxSystemEmission_'))
    assert sum(EMISSION * t for t in pTonnes.values()) * 1e-6 <= pLimit * (1 + 1e-6)


@pytest.mark.solve
def test_a_source_outside_the_system_is_charged_but_not_limited(tmp_path):
    mTEPES, pSummary = _day_of_9nH2(tmp_path, pLimit=1e-6, pOutsideLimit=True)
    pTonnes, pScenFactor = _source(mTEPES)
    # the same production as without a limit: its emissions are not in the limit of Area1
    assert sum(EMISSION * t for t in pTonnes.values()) * 1e-6 > 1e-6
    assert pSummary[pSummary['Cost'] == 'Emission Cost']['MEUR'].sum() == pytest.approx(
        sum(pScenFactor[p,sc] * EMISSION * CO2_PRICE * 1e-6 * t for (p,sc,n), t in pTonnes.items()), rel=1e-9)


@pytest.mark.solve
def test_the_emissions_of_a_source_are_written_apart_from_the_hydrogen_balance(tmp_path):
    # summed with the tonnes of hydrogen, the tonnes of CO2 of the reformer kept the balance of Node_1 from closing
    mTEPES, _ = _day_of_9nH2(tmp_path, pOutput=1)
    pTonnes, _ = _source(mTEPES)
    case_dir = os.path.join(str(tmp_path), '9nH2')
    pBalance = pd.read_csv(os.path.join(case_dir, 'oT_Result_BalanceHydrogenPerNode_9nH2.csv'))
    assert 'HydrogenSourceEmission' not in set(pBalance['Technology'])
    assert pBalance[pBalance['Technology'] == 'HydrogenProducedNoElec']['Node_1'].sum() == pytest.approx(sum(pTonnes.values()), rel=1e-9)
    pSums = pBalance.groupby(['Period', 'Scenario', 'LoadLevel']).sum(numeric_only=True)
    assert pSums.abs().to_numpy().max() <= 1e-9 * pBalance['Node_1'].abs().max()

    pEmission = pd.read_csv(os.path.join(case_dir, 'oT_Result_NetworkH2SourceEmission_9nH2.csv'), index_col=[0, 1, 2])
    assert list(pEmission.columns) == ['SMR_1']
    for (p, sc, n), t in pTonnes.items():
        assert pEmission.loc[(p, sc, n), 'SMR_1'] == pytest.approx(EMISSION * t * 1e-6, rel=1e-9, abs=1e-15)
