---
openTEPES documentation master file, created by Andres Ramos
---

# Output Results

Some maps of the electricity transmission network and the energy share of different technologies are plotted.

Spain 2030 Electric System (321 generators, 15 nodes, 27 lines), one scenario with hourly resolution

```{image} ../img/oT_Plot_MapNetwork_ES2030.png
:alt: Network map of the Spain 2030 electric system
:align: center
:scale: 40%
```

Canary Islands 2030 Electric Systems (94 generators, 7 nodes, 6 lines), one scenario with hourly resolution

```{image} ../img/oT_Plot_MapNetwork_ES2030_CI.png
:alt: Network map of the Canary Islands 2030 electric systems
:align: center
:scale: 40%
```

Europe TechnoFriendly 2030 Electric System (1632 generators, 84 nodes, 497 lines), one scenario with hourly resolution

```{image} ../img/oT_Map_Network_TF2030.png
:alt: Network map of the Europe TechnoFriendly 2030 electric system
:align: center
:scale: 40%
```

Sweden 2045 Electric and Heat Systems (49 generators, 8 nodes, 6 lines), one scenario with hourly resolution

```{image} ../img/oT_Plot_MapNetwork_SE2045.png
:alt: Network map of the Sweden 2045 electric and heat systems
:align: center
:scale: 20%
```

Technology share for Europe ERAA 2030 Electric System

```{image} ../img/oT_Plot_TechnologyEnergy_ES_MAF2030.png
:alt: Technology share for the Europe ERAA 2030 electric system
:align: center
:scale: 6%
```

Technology output for Europe ERAA 2030 Electric System

```{image} ../img/oT_Plot_TechnologyOutput_2030_sc01_MAF.png
:alt: Technology output for the Europe ERAA 2030 electric system
:align: center
:scale: 55%
```

Nigeria 2030 Electric System (144 generators, 37 nodes, 163 lines), three scenarios with hourly resolution

```{image} ../img/oT_Plot_MapNetwork_NG2030.png
:alt: Network map of the Nigeria 2030 electric system
:align: center
:scale: 20%
```

Kenya 2030-2040-2050 Electric System (127 generators, 47 nodes, 74 lines), one scenario with hourly resolution

```{image} ../img/Kenia2030.png
:alt: Network map of the Kenya 2030-2040-2050 electric system
:align: center
:scale: 40%
```

Tunisia 2030 Electric System (111 generators, 47 nodes, 88 lines), one scenario with hourly resolution

```{image} ../img/Tunisia2030.png
:alt: Network map of the Tunisia 2030 electric system
:align: center
:scale: 40%
```

Uganda 2030 Electric System (118 generators, 49 nodes, 205 lines), one scenario with hourly resolution

```{image} ../img/Uganda2030.png
:alt: Network map of the Uganda 2030 electric system
:align: center
:scale: 40%
```

The model also generates some additional plots.

The processed result tables can be written as CSV files (the default), a **DuckDB** database, or both. Pass `output_format="csv"`, `"duckdb"`, or `"both"` to
`openTEPES_run` (or to `openTEPES_Runner.run`), or `--output-format csv`, `duckdb` or `both` on the command line. With DuckDB on, the case also writes one `oT_Results_<CaseName>.duckdb` holding one table per result file. A
`"csv"` run is byte-identical to earlier versions, so switching format changes only where the results are stored, not their values. One database per case keeps
a parameter sweep single-writer-safe; see {doc}`Sweeps`.

Separately, the raw parameters, variables, and constraints can be dumped to a DuckDB database for debugging, with `dump_raw=True` in `openTEPES_run` or
`--dump-raw` on the command line. This is off by default.

## Solution file

With `save_solution=True` in `openTEPES_run`, or `--save-solution` on the command line, the case also writes `oT_Solution_<CaseName>.parquet` to the output
directory, after the last solve and before any result file. It holds every variable value with its fixed indicator, every dual, and every stored stage cost,
one row per value, compressed with zstd. On RTS-GMLC_6y, it holds 9.95 million values in 22 MB, against 262 MB for the CSV results.

| Column    | Content                                                                                       |
|-----------|-----------------------------------------------------------------------------------------------|
| kind      | `var`, `dual` or `stagecost`                                                                  |
| component | variable name, constraint name (for a dual) or cost variable name (for a stage cost)          |
| p, sc, n  | period, scenario and load level, for an index that starts with them                           |
| rest      | remainder of the index, e.g., `CCGT_1`, or `('Node_1', 'Node_2', 'eac1')` for a circuit; the whole index for any other component |
| value     | variable value, dual or stored stage cost                                                     |
| fixed     | fixed indicator of the variable at the end of the run                                         |

The file metadata hold the openTEPES version and commit, the case, the solver, the termination condition of each solve, the solve time, the date and a
hash of the input data. The file can be queried in place with DuckDB, e.g., the output of every unit in 2030:

```python
import duckdb
duckdb.sql("""SELECT n, rest AS unit, value FROM 'oT_Solution_9n.parquet'
              WHERE kind = 'var' AND component = 'vTotalOutput' AND p = 2030""").df()
```

### Results from a solution file

With `from_solution="<path>"` in `openTEPES_run`, or `--from-solution <path>` on the command line, the case is read and built as usual, the stored values
replace each solve, and the result files are written without the solver. A case solved on a server can thus produce its results on a laptop from the case
directory, the same version of openTEPES and its solution file. On 9n and 9n7y, every result file of the reload is identical to that of the solve.

Before any result is written, the reload refuses a solution file

- with another layout version;
- whose input data differ from those of the case, i.e., whose hash of the inputs and option overrides differs;
- obtained with another value of `OTEPES_MAX_THETA` or `OTEPES_ZERO_ENS`, which change the model;
- that has no stored value for a variable of the model, or stores a variable the model does not have.

A different openTEPES version gives a warning only, since the variable check above finds any change in the model that matters. The settings that change
only how the solver works (`OTEPES_THREADS`, `OTEPES_CROSSOVER` and the others) are ignored. Cases solved by sector or stage decomposition, or with the AC
restoration, cannot be reloaded yet.

## Working with the DuckDB results

With `output_format="duckdb"` (or `"both"`), each case writes `oT_Results_<CaseName>.duckdb`, holding one table per result file. The table name is the result
name without the `oT_Result_` prefix and the `_<case>` suffix — so `oT_Result_TechnologyInvestment_9n.csv` becomes the table `TechnologyInvestment`. Query it
with any DuckDB client, and load any result straight into a DataFrame:

```python
import duckdb

con = duckdb.connect("9n/oT_Results_9n.duckdb", read_only=True)
con.execute("SHOW TABLES").df()                          # every result is one table
con.execute("DESCRIBE TechnologyInvestment").df()        # its columns
df = con.execute("SELECT * FROM TechnologyInvestment").df()   # a result as pandas
```

Across a sweep, `aggregate(..., to="duckdb")` writes one `oT_Sweep.duckdb` whose tables (`oT_Sweep_<Table>`) carry a leading `case` column, so a whole scan is
one query. `case` is a SQL keyword, so quote it:

```python
con = duckdb.connect("out/oT_Sweep.duckdb", read_only=True)
con.execute('SELECT * FROM oT_Sweep_TechnologyInvestment WHERE "case" = \'d110\'').df()
```

The DuckDB and CSV outputs hold the same numbers, so this is purely a convenience for querying and joining results with SQL instead of globbing and
concatenating CSVs.

The CSV output files are briefly described in the following sections.

The power is expressed in **MW**, energy or heat in **GWh**, marginal costs in **€/MWh**, and costs in millions of euros (**M€**). Hydrogen held in a store is
expressed in **tH2**, and every hydrogen flow in **tH2/h**, as the electricity results hold energy in GWh and power in MW. The hydrogen balance tables are the
one exception: they report tonnes over the load level, so their rows add up. Reservoir volume is expressed in hm{sup}`3`, and water flow in hm{sup}`3`/s. The
energy transported in the electricity network is expressed in **GWh-Mkm**. In each file, the identifiers are described in the first columns, followed by the
headers and the description of each variable.

## Investment/Retirement

File `oT_Result_GenerationInvestment.csv`

| Identifier | Header    | Description                                                   |
| ---------- | --------- |---------------------------------------------------------------|
| Period     | Generator | Cumulative generation investment power up to this period [MW] |

File `oT_Result_GenerationInvestmentPerUnit.csv`

| Identifier | Header    | Description                                                        |
| ---------- | --------- |--------------------------------------------------------------------|
| Period     | Generator | Cumulative generation investment decision up to this period [p.u.] |

File `oT_Result_GenerationRetirement.csv`

| Identifier | Header    | Description                                                   |
| ---------- | --------- |---------------------------------------------------------------|
| Period     | Generator | Cumulative generation retirement power up to this period [MW] |

File `oT_Result_GenerationRetirementPerUnit.csv`

| Identifier | Header    | Description                                                        |
| ---------- | --------- |--------------------------------------------------------------------|
| Period     | Generator | Cumulative generation retirement decision up to this period [p.u.] |

File `oT_Result_TechnologyInvestment.csv`

| Identifier | Header    | Description                                                   |
| ---------- | --------- |---------------------------------------------------------------|
| Period     | Generator | Cumulative technology investment power up to this period [MW] |

File `oT_Result_TechnologyInvestment_AreaName.csv`

| Identifier | Header    | Description                                                            |
| ---------- | --------- |------------------------------------------------------------------------|
| Period     | Generator | Cumulative technology investment power per area up to this period [MW] |

File `oT_Result_TechnologyInvestmentCost.csv`

| Identifier | Header    | Description                     |
| ---------- | --------- | ------------------------------- |
| Period     | Generator | Technology investment cost [M€] |

File `oT_Result_TechnologyInvestmentCostPerMW.csv`

| Identifier | Header    | Description                               |
| ---------- | --------- | ----------------------------------------- |
| Period     | Generator | Technology investment cost per MW [M€/MW] |

File `oT_Result_TechnologyRetirement.csv`

| Identifier | Header    | Description                      |
| ---------- | --------- | -------------------------------- |
| Period     | Generator | Technology retirement power [MW] |

File `oT_Result_NetworkInvestmentPerUnit.csv`

```{eval-rst}
==========  ============  ==========  ==========  ============================================================================
Identifier  Header                                Description
==========  ====================================  ============================================================================
Period      Initial node  Final node  Circuit     Cumulative electricity network investment decision up to this period [p.u.]
==========  ============  ==========  ==========  ============================================================================
```

File `oT_Result_NetworkInvestmentMWkm.csv`

```{eval-rst}
==========  ============  ==========  ==========  ===================================================================
Identifier  Header                                Description
==========  ====================================  ===================================================================
Period      Initial node  Final node  Circuit     Cumulative electricity network investment up to this period [MWkm]
==========  ============  ==========  ==========  ===================================================================
```

File `oT_Result_ReserveMargin.csv`

```{eval-rst}
============  ============  ==========  ============================
Identifier                  Header      Description
==========================  ==========  ============================
Period        Scenario      GW          Reserve margin
============  ============  ==========  ============================
```

File `oT_Result_ReserveMarginPerUnit.csv`

```{eval-rst}
============  ============  ==========  ============================
Identifier                  Header      Description
==========================  ==========  ============================
Period        Scenario      p.u.        Per unit reserve margin
============  ============  ==========  ============================
```

File `oT_Result_LargestUnitPerUnit.csv`

```{eval-rst}
============  ============  ==========  ============================
Identifier                  Header      Description
==========================  ==========  ============================
Period        Scenario      p.u.        Per unit largest unit
============  ============  ==========  ============================
```

## Electricity generation operation

File `oT_Result_GenerationCommitment.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===========================
Identifier                            Header      Description
====================================  ==========  ===========================
Period        Scenario    Load level  Generator   Commitment decision [p.u.]
============  ==========  ==========  ==========  ===========================
```

File `oT_Result_GenerationStartUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===========================
Identifier                            Header      Description
====================================  ==========  ===========================
Period        Scenario    Load level  Generator   Startup decision [p.u.]
============  ==========  ==========  ==========  ===========================
```

File `oT_Result_GenerationShutDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================
Identifier                            Header      Description
====================================  ==========  ==========================
Period        Scenario    Load level  Generator   Shutdown decision [p.u.]
============  ==========  ==========  ==========  ==========================
```

File `oT_Result_GenerationOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===============================================
Identifier                            Header      Description
====================================  ==========  ===============================================
Period        Scenario    Load level  Generator   Upward operating reserve of each generator [MW]
============  ==========  ==========  ==========  ===============================================
```

File `oT_Result_GenerationOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================================
Identifier                            Header      Description
====================================  ==========  =================================================
Period        Scenario    Load level  Generator   Downward operating reserve of each generator [MW]
============  ==========  ==========  ==========  =================================================
```

File `oT_Result_GenerationOperatingReserveUpEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  =======================================================
Identifier                            Header      Description
====================================  ==========  =======================================================
Period        Scenario    Load level  Generator   Upward operating reserve energy of each generator [MW]
============  ==========  ==========  ==========  =======================================================
```

File `oT_Result_GenerationOperatingReserveDownEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ========================================================
Identifier                            Header      Description
====================================  ==========  ========================================================
Period        Scenario    Load level  Generator   Downward operating reserve energy of each generator [MW]
============  ==========  ==========  ==========  ========================================================
```

File `oT_Result_GenerationRampReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===============================================
Identifier                            Header      Description
====================================  ==========  ===============================================
Period        Scenario    Load level  Generator   Ramp up reserve of each generator [MW]
============  ==========  ==========  ==========  ===============================================
```

File `oT_Result_GenerationRampReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================================
Identifier                            Header      Description
====================================  ==========  =================================================
Period        Scenario    Load level  Generator   Ramp down reserve of each generator [MW]
============  ==========  ==========  ==========  =================================================
```

File `oT_Result_Generation.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================
Identifier                            Header      Description
====================================  ==========  ===================================
Period        Scenario    Load level  Generator   Output (discharge in ESS) [MW]
============  ==========  ==========  ==========  ===================================
```

File `oT_Result_NetDemand.csv`

VRES are variable renewable energy sources (e.g., wind and solar), units with null linear variable cost and no storage capacity. The net demand is the demand
minus the VRES.

```{eval-rst}
============  ==========  ==========  ===================================
Identifier                            Description
====================================  ===================================
Period        Scenario    Load level  Net demand (demand - VRES) [MW]
============  ==========  ==========  ===================================
```

File `oT_Result_NetDemandNetwork.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===========================================
Identifier                            Header      Description
====================================  ==========  ===========================================
Period        Scenario    Load level  Node        Electricity net demand (demand - VRES) [MW]
============  ==========  ==========  ==========  ===========================================
```

File `oT_Result_GenerationSurplus.csv`

The surplus power is the additional generation available from a generator up to its maximum power.

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  Generator       Power surplus [MW]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationRampUpSurplus.csv`

The upward ramp surplus is the additional upward ramp capacity available from a generator until it reaches its maximum upward ramp capacity.

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  Generator       Upward ramp surplus [MW]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationRampDownSurplus.csv`

The downward ramp surplus is the additional downward ramp capacity available from a generator until it reaches its maximum downward ramp capacity.

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  Generator       Downward ramp surplus [MW]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationCurtailment.csv`

The curtailed power is the power from variable renewable energy sources (VRES) that is not used to satisfy the electricity demand.

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  VRES Generator  Curtailed power of VRES [MW]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationCurtailmentEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  VRES Generator  Curtailed energy of VRES [GWh]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationCurtailmentEnergyRelative.csv`

```{eval-rst}
============  ==========  ==========  ==============  ===========================================
Identifier                            Header          Description
====================================  ==============  ===========================================
Period        Scenario    Load level  VRES Generator  Percentage of energy curtailed of VRES [%]
============  ==========  ==========  ==============  ===========================================
```

File `oT_Result_GenerationEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Generator   Energy (discharge in ESS) [GWh]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_GenerationEmission.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Generator   CO2 emission [MtCO2]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_GenerationIncrementalEmission.csv`

```{eval-rst}
============  ==========  ========== ======  ==============  ===============================================================================================
Identifier                                   Header          Description
===========================================  ==============  ===============================================================================================
Period        Scenario    Load level Area    Generator       Emission rate of the generators with power surplus, except the ESS [tCO2/MWh]
============  ==========  ========== ======  ==============  ===============================================================================================
```

File `oT_Result_TechnologyGeneration.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology  Output (discharge in ESS) [MW]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenerationEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology  Energy (discharge in ESS) [GWh]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenerationEnergy_AreaName.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Energy (discharge in ESS) per area [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyCurtailmentEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Curtailed energy of VRES [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyCurtailmentEnergyRelative.csv`

```{eval-rst}
============  ==========  ==========  ==============  ===========================================
Identifier                            Header          Description
====================================  ==============  ===========================================
Period        Scenario    Load level  Technology      Percentage of energy curtailed of VRES [%]
============  ==========  ==========  ==============  ===========================================
```

File `oT_Result_TechnologyEmission.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology   CO2 emission [MtCO2]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyEmission_AreaName.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology   CO2 emission per area [MtCO2]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Upward operating reserve [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyGenOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Downward operating reserve [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyGenOperatingReserveUpEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Upward operating reserve energy [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyGenOperatingReserveDownEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Downward operating reserve energy [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologySpillage.csv`

Energy spillage refers to the energy that cannot be stored in the ESS due to its storage capacity limitations.

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Spilled energy [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologySpillageRelative.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Technology  Spilled energy in ESS w.r.t. the energy inflows [%]
============  ==========  ==========  ==========  ================================================
```

File `oT_Result_MarketResultsDemand.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ========  ================================================================
Identifier                                                    Header    Description
============================================================  ========  ================================================================
Period        Scenario    Load level  Area        Node        Demand    Demand cleared [MW] (including demand, consumption, and losses)
...           ...         ...         ...         ...         SRMC      Locational Short-Run Marginal Cost [€/MWh]
============  ==========  ==========  ==========  ==========  ========  ================================================================
```

File `oT_Result_MarketResultsTechnologyInvestment.csv`

```{eval-rst}
============  ==========  ============  ======================================================================
Identifier                Header        Description
========================  ============  ======================================================================
Period        Technology  Power         Cumulative power investment in each technology up to this period [MW]
...           ...         Cost          Investment cost [M€]
...           ...         Energy        Energy produced [GWh]
...           ...         LCOE          Levelized Cost of Electricity [€/MWh]
============  ==========  ============  ======================================================================
```

File `oT_Result_MarketResultsGenerationInvestment.csv`

```{eval-rst}
============  ==========  ============  =====================================================================
Identifier                Header        Description
========================  ============  =====================================================================
Period        Generator   Power         Cumulative power investment in each generator up to this period [MW]
============  ==========  ============  =====================================================================
```

File `oT_Result_MarketResultsGeneration.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ==========  ============  =====================================
Identifier                                                                Header        Description
========================================================================  ============  =====================================
Period        Scenario    Load level  Area        Node        Generator   Generation    Power output of each generator [MWh]
...           ...         ...         ...         ...         ...         Curtailment   Curtailment of each generator [MWh]
...           ...         ...         ...         ...         ...         Emissions     Emissions of each generator [MtCO2]
============  ==========  ==========  ==========  ==========  ==========  ============  =====================================
```

## ESS operation

File `oT_Result_Consumption.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Consumed/charged power for each ESS [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_ConsumptionEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Consumed/charged energy for each ESS [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_ConsumptionOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================================
Identifier                            Header      Description
====================================  ==========  =================================================
Period        Scenario    Load level  Generator   Upward operating reserve of each pump/charge [MW]
============  ==========  ==========  ==========  =================================================
```

File `oT_Result_ConsumptionOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================================
Identifier                            Header      Description
====================================  ==========  ===================================================
Period        Scenario    Load level  Generator   Downward operating reserve of each pump/charge [MW]
============  ==========  ==========  ==========  ===================================================
```

File `oT_Result_ConsumptionOperatingReserveUpEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ========================================================
Identifier                            Header      Description
====================================  ==========  ========================================================
Period        Scenario    Load level  Generator   Upward operating reserve energy of each pump/charge [MW]
============  ==========  ==========  ==========  ========================================================
```

File `oT_Result_ConsumptionOperatingReserveDownEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================================
Identifier                            Header      Description
====================================  ==========  ==========================================================
Period        Scenario    Load level  Generator   Downward operating reserve energy of each pump/charge [MW]
============  ==========  ==========  ==========  ==========================================================
```

File `oT_Result_GenerationConsumptionRatio.csv`

| Identifier |          |            | Header    | Description                                                                                                                                                   |
| ---------- | -------- | ---------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Period     | Scenario | Load level | Generator | Generation to consumption ratio for each ESS [p.u.] (1 only generating, -1 only consuming, 0 no generating or consuming, ratio when generating and consuming) |

File `oT_Result_GenerationOutflows.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Outflow power for each ESS [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_GenerationOutflowsEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Outflow energy for each ESS [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyConsumption.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Consumption (charge in ESS) [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyConsumptionEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Energy (charge in ESS) [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyConsumptionEnergy_AreaName.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Energy (charge in ESS) per area [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyOutflows.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Outflow power for each ESS [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyOutflowsEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Energy (outflows in ESS) [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyConOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================================
Identifier                            Header      Description
====================================  ==========  =================================================
Period        Scenario    Load level  Technology  Upward operating reserve of each pump/charge [MW]
============  ==========  ==========  ==========  =================================================
```

File `oT_Result_TechnologyConOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================================
Identifier                            Header      Description
====================================  ==========  ===================================================
Period        Scenario    Load level  Technology  Downward operating reserve of each pump/charge [MW]
============  ==========  ==========  ==========  ===================================================
```

File `oT_Result_TechnologyConOperatingReserveUpEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ========================================================
Identifier                            Header      Description
====================================  ==========  ========================================================
Period        Scenario    Load level  Technology  Upward operating reserve energy of each pump/charge [MW]
============  ==========  ==========  ==========  ========================================================
```

File `oT_Result_TechnologyConOperatingReserveDownEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================================
Identifier                            Header      Description
====================================  ==========  ==========================================================
Period        Scenario    Load level  Technology  Downward operating reserve energy of each pump/charge [MW]
============  ==========  ==========  ==========  ==========================================================
```

File `oT_Result_GenerationInventory.csv`

```{eval-rst}
============  ==========  ==========  =========  ================================================================================================================
Identifier                            Header     Description
====================================  =========  ================================================================================================================
Period        Scenario    Load level  Generator  Stored energy (SoC, state of charge, in batteries, reservoir energy in pumped-hydro storage power plants) [GWh]
============  ==========  ==========  =========  ================================================================================================================
```

File `oT_Result_GenerationInventoryUtilization.csv`

```{eval-rst}
============  ==========  ==========  =========  =====================================================================================================================================
Identifier                            Header     Description
====================================  =========  =====================================================================================================================================
Period        Scenario    Load level  Generator  Utilization factor of the storage (SoC, state of charge, in batteries, reservoir energy in pumped-hydro storage power plants) [p.u.]
============  ==========  ==========  =========  =====================================================================================================================================
```

File `oT_Result_GenerationSpillage.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Spilled energy for each ESS [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_GenerationSpillageRelative.csv`

| Identifier |          |            | Header    | Description                                               |
| ---------- | -------- | ---------- | --------- | --------------------------------------------------------- |
| Period     | Scenario | Load level | Generator | Spilled energy for each ESS w.r.t. the energy inflows [%] |

File `oT_Result_SummaryGeneration.csv`

```{eval-rst}
============  ==========  ==========  ============  ================================================
Identifier                            Header        Description
====================================  ============  ================================================
Period        Scenario    Load level  Generator     Generation output (to be used as a pivot table)
============  ==========  ==========  ============  ================================================
```

## Reservoir operation

File `oT_Result_ReservoirVolume.csv`

```{eval-rst}
============  ==========  ==========  =========  =================================
Identifier                            Header     Description
====================================  =========  =================================
Period        Scenario    Load level  Reservoir  Reservoir volume [hm\ :sup:`3`]
============  ==========  ==========  =========  =================================
```

File `oT_Result_ReservoirVolumeUtilization.csv`

```{eval-rst}
============  ==========  ==========  =========  ============================================
Identifier                            Header     Description
====================================  =========  ============================================
Period        Scenario    Load level  Reservoir  Utilization factor of the reservoir [p.u.]
============  ==========  ==========  =========  ============================================
```

File `oT_Result_ReservoirSpillage.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Reservoir   Spilled water in reservoir [hm\ :sup:`3`]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_TechnologyReservoirSpillage.csv`

```{eval-rst}
============  ==========  ==========  ==========  =========================================================
Identifier                            Header      Description
====================================  ==========  =========================================================
Period        Scenario    Load level  Reservoir   Spilled water in reservoir by technology [hm\ :sup:`3`]
============  ==========  ==========  ==========  =========================================================
```

File `oT_Result_MarginalWaterValue.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Reservoir   Water volume value [€/dam\ :sup:`3`]
============  ==========  ==========  ==========  ================================================
```

The marginal costs (dual variables) are obtained after fixing the binary investment and operation decisions to their optimal values.

## Electricity balance

File `oT_Result_BalanceEnergy.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================================================================
Identifier                            Header      Description
====================================  ==========  ======================================================================================
Period        Scenario    Load level  Technology  Generation, consumption, flows, losses, and demand [GWh] (to be used as a pivot table)
============  ==========  ==========  ==========  ======================================================================================
```

File `oT_Result_BalanceEnergyPerArea.csv`

```{eval-rst}
============  ==========  ==========  ==========  ========================================================
Identifier                            Header      Description
====================================  ==========  ========================================================
Period        Scenario    Technology  Area        Generation, consumption, flows, losses, and demand [GWh]
============  ==========  ==========  ==========  ========================================================
```

Positive values represent generation, and negative values represent demand or consumption. The sum of the values per area (column) must be 0. EnergyFlowIn and
EnergyFlowOut are the sums of the incoming and outgoing flows of the corresponding area nodes. These values represent the import/export of energy to/from other
areas only if the network is radial (like an antenna).

File `oT_Result_BalanceEnergyPerNode.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ========================================================
Identifier                                        Header      Description
================================================  ==========  ========================================================
Period        Scenario    Load level  Technology  Node        Generation, consumption, flows, losses, and demand [GWh]
============  ==========  ==========  ==========  ==========  ========================================================
```

File `oT_Result_BalanceEnergyPerTech.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ==========  ========================================================
Identifier                                                    Header      Description
============================================================  ==========  ========================================================
Period        Scenario    Load level  Area        Node        Technology  Generation, consumption, flows, losses, and demand [GWh]
============  ==========  ==========  ==========  ==========  ==========  ========================================================
```

## Electricity network operation

File `oT_Result_NetworkCommitment.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ================================
Identifier                            Header                               Description
====================================  ===================================  ================================
Period        Scenario    Load level  Initial node  Final node  Circuit    Line commitment decision [p.u.]
============  ==========  ==========  ============  ==========  =========  ================================
```

File `oT_Result_NetworkSwitchOn.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ================================
Identifier                            Header                               Description
====================================  ===================================  ================================
Period        Scenario    Load level  Initial node  Final node  Circuit    Line switch-on decision [p.u.]
============  ==========  ==========  ============  ==========  =========  ================================
```

File `oT_Result_NetworkSwitchOff.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ================================
Identifier                            Header                               Description
====================================  ===================================  ================================
Period        Scenario    Load level  Initial node  Final node  Circuit    Line switch-off decision [p.u.]
============  ==========  ==========  ============  ==========  =========  ================================
```

File `oT_Result_NetworkFlowElecPerNode.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  =======================
Identifier                            Header                               Description
====================================  ===================================  =======================
Period        Scenario    Load level  Initial node  Final node  Circuit    Electric line flow [MW]
============  ==========  ==========  ============  ==========  =========  =======================
```

File `oT_Result_NetworkEnergyElecPerArea.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =======================
Identifier                            Header                    Description
============  ==========  ==========  ========================  =======================
Period        Scenario    Load level  Initial area  Final area  Area flow energy [GWh]
============  ==========  ==========  ============  ==========  =======================
```

File `oT_Result_NetworkEnergyElecTotalPerArea.csv`

```{eval-rst}
============  ==========  ============  ==========  =======================
Identifier                Header                    Description
============  ==========  ========================  =======================
Period        Scenario    Initial area  Final area  Area flow energy [GWh]
============  ==========  ============  ==========  =======================
```

File `oT_Result_NetworkEnergyElecTransport.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ============================
Identifier                            Header                               Description
====================================  ===================================  ============================
Period        Scenario    Load level  Initial node  Final node  Circuit    Energy transported [GWh-Mkm]
============  ==========  ==========  ============  ==========  =========  ============================
```

File `oT_Result_NetworkElecUtilization.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  ==========  ================================================================
Identifier                            Header                                Description
====================================  ====================================  ================================================================
Period        Scenario    Load level  Initial node  Final node  Circuit     Line utilization (i.e., ratio between flow and capacity) [p.u.]
============  ==========  ==========  ============  ==========  ==========  ================================================================
```

File `oT_Result_NetworkLosses.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  ==========  =======================
Identifier                            Header                                Description
====================================  ====================================  =======================
Period        Scenario    Load level  Initial node  Final node  Circuit     Line losses [MW]
============  ==========  ==========  ============  ==========  ==========  =======================
```

File `oT_Result_NetworkAngle.csv`

```{eval-rst}
============  ==========  ==========  =========  =======================
Identifier                            Header     Description
====================================  =========  =======================
Period        Scenario    Load level  Node       Voltage angle [rad]
============  ==========  ==========  =========  =======================
```

File `oT_Result_NetworkPNS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Node        Power not served by node [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_NetworkENS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Node        Energy not served by node [GWh]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_SummaryNetwork.csv`

```{eval-rst}
============  ==========  ==========  =======  ==============================================
Identifier                            Header   Description
====================================  =======  ==============================================
Period        Scenario    Load level  Node     Network output (to be used as a pivot table)
============  ==========  ==========  =======  ==============================================
```

## AC network operation (only when IndACPowerFlow is different from 0)

These files are written only for an AC run. Powers are in MW and Mvar, voltages in per unit, and angles in radians.

| File | Description |
|:-----|:------------|
| oT_Result_NetworkVoltageMagnitude   | Voltage magnitude of every node at every load level |
| oT_Result_NetworkVoltageAngle       | Voltage angle of every node at every load level |
| oT_Result_NetworkFlowReactiveFrw    | Reactive power flow of every branch, sending end |
| oT_Result_NetworkFlowReactiveBck    | Reactive power flow of every branch, receiving end |
| oT_Result_NetworkCurrent            | Current magnitude of every branch |
| oT_Result_NetworkLossesAC           | Ohmic losses of every branch, from the exact relation rather than the linear loss factor |
| oT_Result_NetworkElecUtilizationAC  | Apparent power of every branch as a percentage of its rating |
| oT_Result_NetworkQNS                | Reactive power not served, split into the part missing and the part that could not be absorbed |
| oT_Result_ShuntReactivePower        | Reactive power injected by every bus shunt device |
| oT_Result_ShuntCommitment           | In-service state of every switchable shunt, per load level |
| oT_Result_MarginalReactive          | Marginal price of reactive power at every node, the dual of the reactive balance |

### Diagnostics

Three files describe how far the reported operating point is from the exact AC equations. They measure different things.

| File | Description |
|:-----|:------------|
| oT_Result_ACRelaxationGap        | Gap of the second-order cone on every branch and load level, per unit of the squared rating |
| oT_Result_ACRelaxationGapSummary | The worst gap per branch, sorted in decreasing order |
| oT_Result_NetworkConverterLosses | Active power lost in the HVDC converter stations of each link, both terminals summed. Written only when a converter model and a loss are both on |
| oT_Result_ACPowerFlowResidual    | Worst mismatch, in MW and Mvar, between the reported branch flows and the ones the bus voltages imply |

The relaxation gap measures the second-order cone. The residual recomputes each branch flow from the bus voltages through
the series relation and compares it with the reported flow, so it measures the operating point rather than the cone. The two
are independent: a tight cone can accompany a large residual.

A relaxed solve is not expected to satisfy the series relation exactly, and the residual is reported without a threshold. On
the bundled `9n_AC` case the relaxed solution is about 68 MW off; with `IndACRestore = 1` the same case returns 0.00001 MW.

With `IndACRestore = 1`, the locational marginal prices are the duals of the AC recovery step, at the restored operating point.
With `IndACRestoreWarmStart = 1`, the recovery step starts ipopt close to the relaxed solution (`bound_push` and `bound_frac`
1e-8, `mu_init` 1e-6); an `ipopt.opt` file in the working folder overrides these settings.

## Hydrogen balance and network operation

File `oT_Result_BalanceHydrogen.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Technology  Generation, flows, and demand [tH2]
============  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHydrogenPerArea.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ======================================
Identifier                                        Header      Description
================================================  ==========  ======================================
Period        Scenario    Load level  Technology  Area        Generation, flows, and demand [tH2]
============  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHydrogenPerNode.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ======================================
Identifier                                        Header      Description
================================================  ==========  ======================================
Period        Scenario    Load level  Technology  Node        Generation, flows, and demand [tH2]
============  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHydrogenPerTech.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ==========  ======================================
Identifier                                                    Header      Description
============================================================  ==========  ======================================
Period        Scenario    Load level  Area        Node        Technology  Generation, flows, and demand [tH2]
============  ==========  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_HydrogenStorageCharge.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Unit        Hydrogen into a store [tH2/h]
============  ==========  ==========  ==========  ======================================
```

File `oT_Result_HydrogenStorageDischarge.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Unit        Hydrogen out of a store [tH2/h]
============  ==========  ==========  ==========  ======================================
```

File `oT_Result_HydrogenStorageInventory.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Unit        Hydrogen held in a store [tH2]
============  ==========  ==========  ==========  ======================================
```

File `oT_Result_NetworkFlowH2PerNode.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ==============================
Identifier                            Header                               Description
====================================  ===================================  ==============================
Period        Scenario    Load level  Initial node  Final node  Circuit    Hydrogen pipeline flow [tH2/h]
============  ==========  ==========  ============  ==========  =========  ==============================
```

File `oT_Result_NetworkH2Utilization.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  ==========  ============================================================================
Identifier                            Header                                Description
====================================  ====================================  ============================================================================
Period        Scenario    Load level  Initial node  Final node  Circuit     Hydrogen pipeline utilization (i.e., ratio between flow and capacity) [p.u.]
============  ==========  ==========  ============  ==========  ==========  ============================================================================
```

File `oT_Result_NetworkHNS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ====================================
Identifier                            Header      Description
====================================  ==========  ====================================
Period        Scenario    Load level  Node        Hydrogen not served by node [tH2/h]
============  ==========  ==========  ==========  ====================================
```

File `oT_Result_NetworkH2Excess.csv`

```{eval-rst}
============  ==========  ==========  ==========  ====================================
Identifier                            Header      Description
====================================  ==========  ====================================
Period        Scenario    Load level  Node        Hydrogen excess by node [tH2/h]
============  ==========  ==========  ==========  ====================================
```

File `oT_Result_NetworkH2SourceEmission.csv`, only for a case with a hydrogen source (a reformer or an import terminal)

```{eval-rst}
============  ==========  ==========  ==========  ================================================================
Identifier                            Header      Description
====================================  ==========  ================================================================
Period        Scenario    Load level  Source      Emissions of each hydrogen source, as GenerationEmission [MtCO2]
============  ==========  ==========  ==========  ================================================================
```

## Heat generation operation

File `oT_Result_GenerationHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================
Identifier                            Header      Description
====================================  ==========  ===================================
Period        Scenario    Load level  Generator   Output (discharge in ESS) [MW]
============  ==========  ==========  ==========  ===================================
```

File `oT_Result_GenerationSurplusHeat.csv`

```{eval-rst}
============  ==========  ==========  ==============  ===============================
Identifier                            Header          Description
====================================  ==============  ===============================
Period        Scenario    Load level  Generator       Power surplus [MW]
============  ==========  ==========  ==============  ===============================
```

File `oT_Result_GenerationEnergyHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Generator   Energy (discharge in ESS) [GWh]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenerationHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology  Output (discharge in ESS) [MW]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenerationEnergyHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================
Identifier                            Header      Description
====================================  ==========  =================================
Period        Scenario    Load level  Technology  Energy (discharge in ESS) [GWh]
============  ==========  ==========  ==========  =================================
```

File `oT_Result_TechnologyGenerationEnergyHeat_AreaName.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Technology  Energy (discharge in ESS) per area [GWh]
============  ==========  ==========  ==========  ==========================================
```

## Heat balance and network operation

File `oT_Result_BalanceHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Technology  Generation, flows, and demand [GWh]
============  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHeatPerArea.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ======================================
Identifier                                        Header      Description
================================================  ==========  ======================================
Period        Scenario    Load level  Technology  Area        Generation, flows, and demand [GWh]
============  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHeatPerNode.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ======================================
Identifier                                        Header      Description
================================================  ==========  ======================================
Period        Scenario    Load level  Technology  Node        Generation, flows, and demand [GWh]
============  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_BalanceHeatPerTech.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========  ==========  ======================================
Identifier                                                    Header      Description
============================================================  ==========  ======================================
Period        Scenario    Load level  Area        Node        Technology  Generation, flows, and demand [GWh]
============  ==========  ==========  ==========  ==========  ==========  ======================================
```

File `oT_Result_NetworkEnergyHeatPerArea.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =======================
Identifier                            Header                    Description
============  ==========  ==========  ========================  =======================
Period        Scenario    Load level  Initial area  Final area  Area flow energy [GWh]
============  ==========  ==========  ============  ==========  =======================
```

File `oT_Result_NetworkEnergyHeatTotalPerArea.csv`

```{eval-rst}
============  ==========  ============  ==========  =======================
Identifier                Header                    Description
============  ==========  ========================  =======================
Period        Scenario    Initial area  Final area  Area flow energy [GWh]
============  ==========  ============  ==========  =======================
```

File `oT_Result_NetworkEnergyHeatTransport.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  ============================
Identifier                            Header                               Description
====================================  ===================================  ============================
Period        Scenario    Load level  Initial node  Final node  Circuit    Energy transported [GWh-Mkm]
============  ==========  ==========  ============  ==========  =========  ============================
```

File `oT_Result_NetworkHeatUtilization.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  ==========  ===================================================================
Identifier                            Header                                Description
====================================  ====================================  ===================================================================
Period        Scenario    Load level  Initial node  Final node  Circuit     Pipeline utilization (i.e., ratio between flow and capacity) [p.u.]
============  ==========  ==========  ============  ==========  ==========  ===================================================================
```

File `oT_Result_NetworkHeatNS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Node        Heat not served by node [MW]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_NetworkFlowHeatPerNode.csv`

```{eval-rst}
============  ==========  ==========  ============  ==========  =========  =======================
Identifier                            Header                               Description
====================================  ===================================  =======================
Period        Scenario    Load level  Initial node  Final node  Circuit    Heat pipe flow [MW]
============  ==========  ==========  ============  ==========  =========  =======================
```

## Costs and revenues

File `oT_Result_CostSummary.csv`

```{eval-rst}
============  ============  ============  ===============================================
Identifier                  Header        Description
==========================  ============  ===============================================
Period        Cost type     MEUR          Cumulative cost considering the period weight
...           ...           MEUR/year     Yearly cost
============  ============  ============  ===============================================
```

File `oT_Result_CostSummary_AreaName.csv`

```{eval-rst}
============  ============  ==========  ============  ===============================================
Identifier                              Header        Description
======================================  ============  ===============================================
Period        Scenario      Cost type   MEUR          Cumulative cost considering the period weight
...           ...           ...         MEUR/year     Yearly cost
============  ============  ==========  ============  ===============================================
```

File `oT_Result_CostRecovery.csv`

| Identifier        | Description                        |
| ----------------- | ---------------------------------- |
| Cost/revenue type | Revenues and investment costs [M€] |

File `oT_Result_SummaryKPIs.csv`

| Identifier | Description  |
| ---------- | ------------ |
| KPI        | Several KPIs |

File `oT_Result_TechnologyLCOE.csv`

| Identifier | Description                                  |
| ---------- | -------------------------------------------- |
| Technology | Levelized Cost of Electricity (LCOE) [€/MWh] |

File `oT_Result_TechnologyLCOH.csv`

| Identifier | Description                              |
| ---------- | ---------------------------------------- |
| Technology | Levelized Cost of Heating (LCOH) [€/MWh] |

File `oT_Result_GenerationCostOandM.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   O&M cost for the generation [M€]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_GenerationCostOperation.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Operation cost for the generation [M€]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_ConsumptionCostOperation.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Pump        Operation cost for the consumption [M€]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_GenerationCostOperatingReserve.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==============================================
Identifier                            Header      Description
====================================  ==========  ==============================================
Period        Scenario    Load level  Generator   Operating reserve cost for the generation [M€]
============  ==========  ==========  ==========  ==============================================
```

File `oT_Result_ConsumptionCostOperatingReserve.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===============================================
Identifier                            Header      Description
====================================  ==========  ===============================================
Period        Scenario    Load level  Pump        Operating reserve cost for the consumption [M€]
============  ==========  ==========  ==========  ===============================================
```

File `oT_Result_GenerationCostEmission.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Emission cost for the generation [M€]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_NetworkCostENS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Node        Reliability cost (cost of the ENS and HNS) [M€]
============  ==========  ==========  ==========  ================================================
```

File `oT_Result_RevenueEnergyGeneration.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================
Identifier                            Header      Description
====================================  ==========  ==========================================
Period        Scenario    Load level  Generator   Operation revenues for the generation [M€]
============  ==========  ==========  ==========  ==========================================
```

File `oT_Result_RevenueEnergyConsumption.csv`

```{eval-rst}
============  ==========  ==========  ==============  ==================================================
Identifier                            Header          Description
====================================  ==============  ==================================================
Period        Scenario    Load level  ESS Generator   Operation revenues for the consumption/charge [M€]
============  ==========  ==========  ==============  ==================================================
```

File `oT_Result_RevenueGenOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================================
Identifier                            Header      Description
====================================  ==========  ==========================================================
Period        Scenario    Load level  Generator   Operation revenues from the upward operating reserve [M€]
============  ==========  ==========  ==========  ==========================================================
```

File `oT_Result_RevenueConOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==============  ==========================================================
Identifier                            Header          Description
====================================  ==============  ==========================================================
Period        Scenario    Load level  ESS Generator   Operation revenues from the upward operating reserve [M€]
============  ==========  ==========  ==============  ==========================================================
```

File `oT_Result_RevenueOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===========================================================
Identifier                            Header      Description
====================================  ==========  ===========================================================
Period        Scenario    Load level  Generator   Operation revenues from the downward operating reserve [M€]
============  ==========  ==========  ==========  ===========================================================
```

File `oT_Result_RevenueOperatingReserveDownESS.csv`

```{eval-rst}
============  ==========  ==========  ==============  ===========================================================
Identifier                            Header          Description
====================================  ==============  ===========================================================
Period        Scenario    Load level  ESS Generator   Operation revenues from the downward operating reserve [M€]
============  ==========  ==========  ==============  ===========================================================
```

File `oT_Result_RevenueRampReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==========================================================
Identifier                            Header      Description
====================================  ==========  ==========================================================
Period        Scenario    Load level  Generator   Operation revenues from the upward ramp reserve [M€]
============  ==========  ==========  ==========  ==========================================================
```

File `oT_Result_RevenueRampReserveDw.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===========================================================
Identifier                            Header      Description
====================================  ==========  ===========================================================
Period        Scenario    Load level  Generator   Operation revenues from the downward ramp reserve [M€]
============  ==========  ==========  ==========  ===========================================================
```

File `oT_Result_GenerationCapturedSRMC.csv`

```{eval-rst}
============  ==========  ==========  ==========  ======================================
Identifier                            Header      Description
====================================  ==========  ======================================
Period        Scenario    Load level  Generator   Captured SRMC when generating [€/MWh]
============  ==========  ==========  ==========  ======================================
```

SRMC is the short-run marginal cost. It is computed for each load level as the generator output multiplied by the SRMC, divided by the mean output of each
stage.

File `oT_Result_ConsumptionCapturedSRMC.csv`

```{eval-rst}
============  ==========  ==========  ==========  ============================================
Identifier                            Header      Description
====================================  ==========  ============================================
Period        Scenario    Load level  Generator   Captured SRMC when pumping/charging [€/MWh]
============  ==========  ==========  ==========  ============================================
```

SRMC is the short-run marginal cost. It is computed for each load level as the ESS consumption multiplied by the SRMC, divided by the mean consumption of each
stage.

## Marginal information

The marginal costs (dual variables) are obtained after fixing the binary investment and operation decisions to their optimal values.

File `oT_Result_MarginalReserveMargin.csv`

| Identifier |          | Header | Description                                                               |
| ---------- | -------- | ------ | ------------------------------------------------------------------------- |
| Period     | Scenario | Area   | Marginal of the minimum adequacy electricity system reserve margin [€/MW] |

File `oT_Result_MarginalReserveMarginHeat.csv`

| Identifier |          | Header | Description                                                        |
| ---------- | -------- | ------ | ------------------------------------------------------------------ |
| Period     | Scenario | Area   | Marginal of the minimum adequacy heat system reserve margin [€/MW] |

File `oT_Result_MarginalEmission.csv`

```{eval-rst}
============  ==========  ==========  =================================================
Identifier                Header      Description
========================  ==========  =================================================
Period        Scenario    Area        Marginal of the maximum CO2 emission [€/tCO2]
============  ==========  ==========  =================================================
```

File `oT_Result_MarginalRESEnergy.csv`

```{eval-rst}
============  ==========  ==========  =================================================
Identifier                Header      Description
========================  ==========  =================================================
Period        Scenario    Area        Marginal of the minimum RES energy [€/MWh]
============  ==========  ==========  =================================================
```

File `oT_Result_AverageVariableCost_AreaName.csv`

```{eval-rst}
============  ==========  ==========  ===========================================================================================================
Identifier                            Description
=================================================================================================================================================
Period        Scenario    Load level  Variable cost (operating reserve+O&M+emission+reliability) of the generators divided by the demand [€/MWh]
============  ==========  ==========  ===========================================================================================================
```

File `oT_Result_MarginalIncrementalVariableCost.csv`

```{eval-rst}
============  ==========  ==========  ======  ==============  ===============================================================================================
Identifier                                    Header          Description
============================================  ==============  ===============================================================================================
Period        Scenario    Load level  Area    Generator       Variable cost (fuel+O&M+emission) of the generators with power surplus, except the ESS [€/MWh]
============  ==========  ==========  ======  ==============  ===============================================================================================
```

File `oT_Result_MarginalIncrementalGenerator.csv`

```{eval-rst}
============  ==========  ========== ======  ===================================================================================================
Identifier                                   Description
===========================================  ===================================================================================================
Period        Scenario    Load level Area    Generator with power surplus, except the ESS, and with the lowest variable cost (fuel+O&M+emission)
============  ==========  ========== ======  ===================================================================================================
```

File `oT_Result_NetworkSRMC.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================================================================================
Identifier                            Header      Description
====================================  ==========  ===================================================================================================
Period        Scenario    Load level  Node        Locational Short-Run Marginal Cost of electricity [€/MWh], a.k.a. Locational Marginal Price (LMP)
============  ==========  ==========  ==========  ===================================================================================================
```

These short-run marginal costs (SRMC) are obtained after fixing the binary and continuous investment decisions and the binary operation decisions to their
optimal values. Remember that binary decisions are not affected by marginal changes.

File `oT_Result_NetworkSRMCH2.csv`

```{eval-rst}
============  ==========  ==========  ==========  ==================================================
Identifier                            Header      Description
====================================  ==========  ==================================================
Period        Scenario    Load level  Node        Locational Short-Run Marginal Cost of H2 [€/kgH2]
============  ==========  ==========  ==========  ==================================================
```

These short-run marginal costs (SRMC) are obtained after fixing the binary and continuous investment decisions and the binary operation decisions to their
optimal values. Remember that binary decisions are not affected by marginal changes.

File `oT_Result_NetworkSRMCHeat.csv`

```{eval-rst}
============  ==========  ==========  ==========  ====================================================
Identifier                            Header      Description
====================================  ==========  ====================================================
Period        Scenario    Load level  Node        Locational Short-Run Marginal Cost of heat [€/MWh]
============  ==========  ==========  ==========  ====================================================
```

These short-run marginal costs (SRMC) are obtained after fixing the binary and continuous investment decisions and the binary operation decisions to their
optimal values. Remember that binary decisions are not affected by marginal changes.

File `oT_Result_MarginalEnergyValue.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Generator   Energy inflow value [€/MWh]
============  ==========  ==========  ==========  ================================================
```

File `oT_Result_MarginalOperatingReserveUp.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Area        Marginal of the upward operating reserve [€/MW]
============  ==========  ==========  ==========  ================================================
```

File `oT_Result_MarginalOperatingReserveDown.csv`

```{eval-rst}
============  ==========  ==========  ==========  =================================================
Identifier                            Header      Description
====================================  ==========  =================================================
Period        Scenario    Load level  Area        Marginal of the downward operating reserve [€/MW]
============  ==========  ==========  ==========  =================================================
```

File `oT_Result_MarginalBalancingEnergyUp.csv`

```{eval-rst}
============  ==========  ==========  ================================================
Identifier                            Description
====================================  ================================================
Period        Scenario    Load level  Marginal of the upward balancing energy [€/MWh]
============  ==========  ==========  ================================================
```

File `oT_Result_MarginalBalancingEnergyDown.csv`

```{eval-rst}
============  ==========  ==========  =================================================
Identifier                            Description
====================================  =================================================
Period        Scenario    Load level  Marginal of the downward balancing energy [€/MWh]
============  ==========  ==========  =================================================
```

File `oT_Result_MarginalSystemInertia.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Area        Marginal of the system inertia [€/s]
============  ==========  ==========  ==========  ================================================
```

## Operational flexibility

File `oT_Result_FlexibilityDemand.csv`

| Identifier |          |            | Header | Description                                          |
| ---------- | -------- | ---------- | ------ | ---------------------------------------------------- |
| Period     | Scenario | Load level | Area   | Demand per area variation w.r.t. its mean value [MW] |

File `oT_Result_FlexibilityPNS.csv`

| Identifier |          |            | Header | Description                                                    |
| ---------- | -------- | ---------- | ------ | -------------------------------------------------------------- |
| Period     | Scenario | Load level | Area   | Power not served per area variation w.r.t. its mean value [MW] |

File `oT_Result_FlexibilityNetwork.csv`

| Identifier |          |            | Header | Description                                                                       |
| ---------- | -------- | ---------- | ------ | --------------------------------------------------------------------------------- |
| Period     | Scenario | Load level | Area   | Exporting flow from each area to other areas variation w.r.t. its mean value [MW] |

File `oT_Result_FlexibilityTechnology.csv`

```{eval-rst}
============  ==========  ==========  ==========  ================================================
Identifier                            Header      Description
====================================  ==========  ================================================
Period        Scenario    Load level  Technology  Technology variation w.r.t. its mean value [MW]
============  ==========  ==========  ==========  ================================================
```

File `oT_Result_FlexibilityTechnologyESS.csv`

```{eval-rst}
============  ==========  ==========  ==========  ===================================================
Identifier                            Header      Description
====================================  ==========  ===================================================
Period        Scenario    Load level  Technology  ESS technology variation w.r.t. its mean value [MW]
============  ==========  ==========  ==========  ===================================================
```
