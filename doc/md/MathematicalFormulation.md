---
openTEPES documentation master file, created by Andres Ramos
---

# Mathematical Formulation

Here we present the mathematical formulation of the optimization problem solved by the **openTEPES** model. See also some TEP-related publications:

- F. Labora, A. Ramos “Tight and Compact Formulations for Nuclear Power Plant Flexible Operation” TechRxiv. February 2026.
  [10.36227/techrxiv.177004916.61674766/v1](https://doi.org/10.36227/techrxiv.177004916.61674766/v1)
- E.F. Álvarez, J.C. López, L. Olmos, A. Ramos "An Optimal Expansion Planning of Power Systems Considering Cycle-Based AC Optimal Power Flow" Sustainable
  Energy, Grids and Networks, May 2024. [10.1016/j.segan.2024.101413](https://doi.org/10.1016/j.segan.2024.101413)
- E.F. Álvarez, L. Olmos, A. Ramos, K. Antoniadou-Plytaria, D. Steen, and L.A. Tuan “Values and Impacts of Incorporating Local Flexibility Services in
  Transmission Expansion Planning” Electric Power Systems Research 212, July 2022. [10.1016/j.epsr.2022.108480](https://doi.org/10.1016/j.epsr.2022.108480)
- A. Ramos, E. Quispe, S. Lumbreras "[OpenTEPES: Open-source Transmission and Generation Expansion
  Planning](https://www.sciencedirect.com/science/article/pii/S235271102200053X/pdfft?md5=ece8d3328c853a4795eda29acd2ad140&pid=1-s2.0-S235271102200053X-main.pdf)"
  *SoftwareX* 18: June 2022. [10.1016/j.softx.2022.101070](https://doi.org/10.1016/j.softx.2022.101070)
- S. Lumbreras, H. Abdi, A. Ramos, and M. Moradi "Introduction: The Key Role of the Transmission Network" in the book S. Lumbreras, H. Abdi, A. Ramos (eds.)
  "Transmission Expansion Planning: The Network Challenges of the Energy Transition" Springer, 2020. ISBN 9783030494278
  [10.1007/978-3-030-49428-5_1](https://link.springer.com/chapter/10.1007/978-3-030-49428-5_1)
- S. Lumbreras, F. Banez-Chicharro, A. Ramos "Optimal Transmission Expansion Planning in Real-Sized Power Systems with High Renewable Penetration" Electric
  Power Systems Research 49, 76-88, Aug 2017 [10.1016/j.epsr.2017.04.020](https://doi.org/10.1016/j.epsr.2017.04.020)
- S. Lumbreras, A. Ramos "The new challenges to transmission expansion planning. Survey of recent practice and literature review" Electric Power Systems
  Research 134: 19-29, May 2016 [10.1016/j.epsr.2015.10.013](https://doi.org/10.1016/j.epsr.2015.10.013)
- Q. Ploussard, L. Olmos and A. Ramos "A search space reduction method for transmission expansion planning using an iterative refinement of the DC Load Flow
  model" IEEE Transactions on Power Systems 35 (1): 152-162, Jan 2020. [10.1109/TPWRS.2019.2930719](https://doi.org/10.1109/TPWRS.2019.2930719)
- Q. Ploussard, L. Olmos and A. Ramos "An efficient network reduction method for transmission expansion planning using a multicut problem and Kron reduction"
  IEEE Transactions on Power Systems 33 (6): 6120-6130, Nov 2018. [10.1109/TPWRS.2018.2842301](https://doi.org/10.1109/TPWRS.2018.2842301)
- Q. Ploussard, L. Olmos and A. Ramos "An operational state aggregation technique for transmission expansion planning based on line benefits" IEEE Transactions
  on Power Systems 32 (4): 2744-2755, Oct 2017. [10.1109/TPWRS.2016.2614368](https://doi.org/10.1109/TPWRS.2016.2614368)

## Indices

```{eval-rst}
=======================  ===============================================================================================
:math:`p`                Period (e.g., year)
:math:`\omega`           Scenario
:math:`n`                Load level (e.g., hour)
:math:`g`                Generator (thermal or hydro unit or energy storage system)
:math:`t`                Thermal unit
:math:`e`                Energy Storage System (ESS)
:math:`h`                Hydropower or pumped-storage hydro plant (associated with a reservoir modeled in water units)
:math:`e',e''`           Reservoir (natural water inflows in m\ :sup:`3`/s and volume in hm\ :sup:`3`)
:math:`rs`               Reservoir, alias of :math:`e'` used in the hydropower operating reserve constraints
:math:`h \in up(e')`     Hydro or pumped-storage hydropower plant :math:`h` upstream of reservoir :math:`e'`
:math:`h \in dw(e')`     Hydro or pumped-storage hydropower plant :math:`h` downstream of reservoir :math:`e'`
:math:`rs \in up(h)`     Reservoir :math:`rs` upstream of hydro or pumped-storage hydropower plant :math:`h`
:math:`rs \in dw(h)`     Reservoir :math:`rs` downstream of hydro or pumped-storage hydropower plant :math:`h`
:math:`e'' \in up(e')`   Reservoir :math:`e''` upstream of reservoir :math:`e'`
:math:`i, j`             Node
:math:`s`                Bus shunt device (reactor or capacitor bank). Each device is connected to a node :math:`s \in i`
:math:`z`                Zone. Each node belongs to a zone :math:`i \in z`
:math:`a`                Area. Each zone belongs to an area :math:`z \in a`
:math:`r`                Region. Each area belongs to a region :math:`a \in r`
:math:`c`                Circuit
:math:`ijc`              Line (initial node, final node, circuit)
:math:`T`                Spanning forest of the AC lines always in service (cycle formulation)
:math:`r(i)`             Root node of the tree of node :math:`i` (cycle formulation)
:math:`P_i`              Lines of the tree path from :math:`r(i)` to node :math:`i`, each with sign :math:`\pm 1` (cycle formulation)
:math:`EG, CG`           Set of existing and candidate generators
:math:`EB, CB`           Set of existing and candidate fuel heaters
:math:`EE, CE`           Set of existing and candidate ESS
:math:`ER, CR`           Set of existing and candidate reservoirs
:math:`EL, CL`           Set of existing and non-switchable, and candidate and switchable electric transmission lines
:math:`EH, CH`           Set of existing and candidate hydrogen pipelines
:math:`EP, CP`           Set of existing and candidate heat pipes
=======================  ===============================================================================================
```

## Parameters

They are written in **uppercase** letters.

```{eval-rst}
==================  ===========================================================  =======
**General**
----------------------------------------------------------------------------------------
:math:`T`           Base period (year)                                           year
:math:`\delta`      Annual discount rate                                         p.u.
:math:`WG^p`        Period (year) weight                                         p.u.
:math:`DF^p`        Discount factor for each period (year)                       p.u.
==================  ===========================================================  =======
```

```{eval-rst}
========================  ===================================================================  =======
**Electricity demand**
------------------------------------------------------------------------------------------------------
:math:`D^p_{\omega ni}`   Electricity demand in each node                                       GW
:math:`PD_{pa}`           Peak demand in each area                                              GW
:math:`DUR^p_{\omega n}`  Time step. Duration of each load level (e.g., 0.25 h, 1h, 2 h, 3 h)   h
:math:`CENS`              Cost of energy not served. Value of Lost Load (VoLL)                  €/MWh
========================  ===================================================================  =======
```

For the sake of clarity, all formulas are defined assuming a 1-hour time step. However, internally, the code is generalized to handle different time steps.

```{eval-rst}
========================  ==================================================================  =======
**Hydrogen demand**
-----------------------------------------------------------------------------------------------------
:math:`DH^p_{\omega ni}`  Hydrogen demand in each node                                        tH2/h
:math:`CHNS`              Cost of hydrogen not served. The cost of H2 surplus is `0.5 CHNS`   €/tH2
========================  ==================================================================  =======
```

```{eval-rst}
=========================  ====================================================  =======
**Heat demand**
----------------------------------------------------------------------------------------
:math:`DHt^p_{\omega ni}`  Heat demand in each node                              GW
:math:`PDHt_{pa}`          Peak heat demand in each area                         GW
:math:`CHtNS`              Cost of heat not served                               €/MWh
=========================  ====================================================  =======
```

```{eval-rst}
===========================  ====================================================  =======
**Scenarios**
------------------------------------------------------------------------------------------
:math:`P^p_{\omega}`         Probability of each scenario in each period           p.u.
===========================  ====================================================  =======
```

```{eval-rst}
==========================================  ==================================================================  ====
**Operating reserves**
--------------------------------------------------------------------------------------------------------------------
:math:`URA, DRA`                            Upward and downward reserve activation coefficients                 p.u.
:math:`\underline{DtUR}, \overline{DtUR}`   Minimum and maximum ratios downward to upward operating reserves    p.u.
:math:`UR^p_{\omega na}, DR^p_{\omega na}`  Upward and downward operating reserves for each area                GW
==========================================  ==================================================================  ====
```

```{eval-rst}
============================================  ==================================================================  ====
**Ramp reserves**
----------------------------------------------------------------------------------------------------------------------
:math:`URR^p_{\omega na}, DRR^p_{\omega na}`  Upward and downward ramp reserves for each area                     GW/h
============================================  ==================================================================  ====
```

```{eval-rst}
==================================  ============================================================================  ====
**Adequacy electricity system reserve margin**
----------------------------------------------------------------------------------------------------------------------
:math:`RME_{pa}`                    Minimum adequacy electricity system reserve margin for each period and area   p.u.
==================================  ============================================================================  ====
```

```{eval-rst}
==================================  ============================================================================  ====
**Adequacy heat system reserve margin**
----------------------------------------------------------------------------------------------------------------------
:math:`RMH_{pa}`                    Minimum adequacy heat system reserve margin for each period and area          p.u.
==================================  ============================================================================  ====
```

```{eval-rst}
==================================  ================================================================  =====
**Maximum CO2 emission**
-----------------------------------------------------------------------------------------------------------
:math:`EL_{pa}`                     Maximum CO2 emission for each period and area                     MtCO2
==================================  ================================================================  =====
```

```{eval-rst}
==================================  ================================================================  =====
**Minimum RES energy**
-----------------------------------------------------------------------------------------------------------
:math:`RL_{pa}`                     Minimum RES energy for each period and area                       GWh
==================================  ================================================================  =====
```

```{eval-rst}
==============================  ========================================================  ====
**System inertia**
----------------------------------------------------------------------------------------------
:math:`SI^p_{\omega na}`        System inertia for each area                              s
==============================  ========================================================  ====
```

```{eval-rst}
=================================================================  ========================================================================================================================  ================
**Generation system**
-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`CFG_g`                                                      Annualized fixed cost of a candidate generator to be installed (includes capital and fixed O&M costs)                     M€/yr
:math:`CFR_g`                                                      Annualized fixed cost of a candidate generator to be retired (includes retirement minus fixed O&M costs)                  M€/yr
:math:`A_g`                                                        Availability of each generator for adequacy reserve margin                                                                p.u.
:math:`\underline{GP}_g, \overline{GP}_g`                          Rated minimum load and maximum output of a generator                                                                      GW
:math:`\underline{GP}^p_{\omega ng}, \overline{GP}^p_{\omega ng}`  Minimum load and maximum output of a generator                                                                            GW
:math:`\underline{GC}^p_{\omega ne}, \overline{GC}^p_{\omega ne}`  Minimum and maximum consumption of an ESS                                                                                 GW
:math:`\underline{GH}_g, \overline{GH}_g`                          Rated minimum and maximum heat of a CHP or a fuel heater                                                                  GW
:math:`CF^p_{\omega ng}, CV^p_{\omega ng}`                         Fixed (no load) and variable cost of a generator. Variable cost includes fuel and O&M                                     €/h, €/MWh
:math:`CR_g`                                                       Operating reserve cost of a generator                                                                                     €/MW
:math:`CE^p_{\omega ng}`                                           Emission cost of a generator                                                                                              €/MWh
:math:`ER_g`                                                       Emission rate of a generator                                                                                              tCO2/MWh
:math:`CV_e`                                                       Variable cost of an ESS or pumped-storage hydropower plant when charging                                                  €/MWh
:math:`RU_g, RD_g`                                                 Ramp up/down of a non-renewable unit or maximum discharge/charge rate for ESS discharge/charge                            MW/h
:math:`TU_t, TD_t`                                                 Minimum uptime and downtime of a thermal unit                                                                             h
:math:`TS_t`                                                       Minimum stable time of a thermal unit                                                                                     h
:math:`ST_e`                                                       Maximum shift time of an ESS unit (in particular, for demand-side management or data center flexibility)                  h
:math:`CSU_g, CSD_g`                                               Startup and shutdown cost of a committed unit                                                                             M€
:math:`\tau_e`                                                     Storage cycle of the ESS (e.g., 1, 24, 168, 672 h —for daily, weekly, monthly, yearly—)                                   h
:math:`\rho_e`                                                     Outflow cycle of the ESS (e.g., 1, 24, 168, 672, 8736 h —for hourly, daily, weekly, monthly, yearly—)                     h
:math:`\sigma_g`                                                   Energy cycle of the unit (e.g., 24, 168, 672, 8736 h —for daily, weekly, monthly, yearly—)                                h
:math:`GI_g`                                                       Generator inertia                                                                                                         s
:math:`EF_e`                                                       Round-trip efficiency of the pump/turbine cycle of a pumped-storage hydro plant or charge/discharge of a battery          p.u.
:math:`PF_h`                                                       Production function from water inflows to electricity                                                                     kWh/m\ :sup:`3`
:math:`PF'_e`                                                      Production function from electricity to hydrogen of an electrolyzer                                                       kWh/kgH2
:math:`PF''_e`                                                     Production function from electricity to heat of a heat pump or an electrical heater                                       kWh/kWh
:math:`PF'''_e`                                                    Production function from H2 to heat of a boiler using H2                                                                  kgH2/kWh
:math:`PH''_g`                                                     Power-to-heat ratio for a CHP :math:`\frac{\overline{GP}_g - \underline{GP}_g}{\overline{GH}_g - \underline{GH}_g}`       kWh/kWh
:math:`\underline{I}^p_{\omega ne}, \overline{I}^p_{\omega ne}`    Minimum and maximum storage of an ESS (e.g., hydropower plant, closed-/open-loop pumped-storage hydro)                    GWh
:math:`I^p_{\omega e}`                                             Initial storage of an ESS (e.g., hydropower plant, closed-/open-loop pumped-storage hydro)                                GWh
:math:`\underline{E}^p_{\omega ne}, \overline{E}^p_{\omega ne}`    Minimum and maximum power produced by a unit in a defined interval                                                        GW
:math:`EI^p_{\omega ne}`                                           Energy inflows of an ESS (e.g., hydropower plant)                                                                         GW
:math:`EO^p_{\omega ne}`                                           Energy outflows of an ESS (e.g., hydrogen, electric vehicle, hydropower plant, demand response)                           GW
=================================================================  ========================================================================================================================  ================
```

```{eval-rst}
=====================================================================  =======================================================================================================  ================
**Hydropower system**
------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`CFE_{e'}`                                                       Annualized fixed cost of a candidate reservoir                                                           M€/yr
:math:`\underline{I'}^p_{\omega ne'}, \overline{I'}^p_{\omega ne'}`    Minimum and maximum volume of a reservoir                                                                hm\ :sup:`3`
:math:`HI^p_{\omega ne'}`                                              Natural water inflows of a reservoir                                                                     m\ :sup:`3`/s
:math:`HO^p_{\omega ne'}`                                              Hydro outflows of a reservoir (e.g., irrigation)                                                         m\ :sup:`3`/s
=====================================================================  =======================================================================================================  ================
```

```{eval-rst}
=========================================  =========================================================================================================================================  =====
**Electricity transmission system**
-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`CFT_{ijc}`                          Annualized fixed cost of a candidate electricity transmission line                                                                         M€/yr
:math:`\overline{F}^p_{\omega nijc}`       Net transfer capacity (total transfer capacity multiplied by the security coefficient) of a transmission line                              GW
:math:`\overline{F}'_{ijc}`                Maximum power flow used in the Kirchhoff's 2nd law constraint (e.g., disjunctive constraint for the candidate AC lines)                    GW
:math:`L_{ijc}`                            Loss factor of an electric transmission line                                                                                               p.u.
:math:`X_{ijc}`                            Reactance of an electric transmission line                                                                                                 p.u.
:math:`SON_{ijc}, SOF_{ijc}`               Minimum switch-on and switch-off state of a line                                                                                           h
:math:`S_B`                                Base power                                                                                                                                 GW
:math:`\overline{\theta}'_{ijc}`            Maximum angle across the cycle of a line outside the spanning forest (disjunctive constraint of the cycle formulation)                     rad
=========================================  =========================================================================================================================================  =====
```

The net transfer capacity of an electric transmission line can be different in each direction. However, here it is presented as equal for simplicity.

```{eval-rst}
=========================================  =================================================================================================================  =====
**Hydrogen transmission system**
-------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`CFH_{ijc}`                          Annualized fixed cost of a candidate hydrogen transmission pipeline                                                M€/yr
:math:`\overline{FH}_{ijc}`                Net transfer capacity (total transfer capacity multiplied by the security coefficient) of a pipeline               tH2/h
=========================================  =================================================================================================================  =====
```

The net transfer capacity of a hydrogen transmission pipeline can be different in each direction. However, here it is presented as equal for simplicity.

```{eval-rst}
=========================================  =================================================================================================================  ======
**Heat transmission system**
--------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`CFP_{ijc}`                          Annualized fixed cost of a candidate heat pipe                                                                     M€/yr
:math:`\overline{FP}_{ijc}`                Net transfer capacity (total transfer capacity multiplied by the security coefficient) of a heat pipe              GW
=========================================  =================================================================================================================  ======
```

The net transfer capacity of a heat pipe can be different in each direction. However, here it is presented as equal for simplicity.

```{eval-rst}
=========================================================  ===============================================================================  ====
**AC optimal power flow**
------------------------------------------------------------------------------------------------------------------------------------------------
:math:`R_{ijc}`                                            Resistance of an electric transmission line                                      p.u.
:math:`Z^2_{ijc}`                                          Squared magnitude of the series impedance, :math:`R^2_{ijc}+X^2_{ijc}`           p.u.
:math:`G_{ijc}, B_{ijc}`                                   Series conductance and susceptance, :math:`G+\jmath B = 1/(R+\jmath X)`          p.u.
:math:`BC_{ijc}`                                           Total charging susceptance of the pi model, half at each end                     p.u.
:math:`T_{ijc}`                                            Tap factor. The series impedance sees :math:`T_{ijc}` times the sending voltage  p.u.
:math:`\overline{S}_{ijc}`                                 Apparent power rating of an AC line                                              GVA 
:math:`\underline{V}_i, \overline{V}_i`                    Voltage magnitude limits of a node, after bound tightening                       p.u.
:math:`V^{nom}`                                            Nominal voltage magnitude                                                        p.u.
:math:`\underline{\theta}_{ijc}, \overline{\theta}_{ijc}`  Angle difference limits of a line, after bound tightening                        rad 
:math:`GS_s, BS_s`                                         Conductance and susceptance of a shunt device, per unit on :math:`S_B`           p.u.
:math:`PF^{cap}, PF^{ind}`                                 Capacitive and inductive power factor limits of a generator                      p.u.
:math:`QD^p_{\omega ni}`                                   Reactive power demand of a node                                                  Gvar
:math:`PTDF_{ijc,k}`                                       Power transfer distribution factor of a line for an injection at node :math:`k`  p.u.
:math:`qc^p_{\omega nijc}`                                 Reactive power at an HVDC converter terminal                                     Gvar
:math:`f^{+p}_{\omega nijc}, f^{-p}_{\omega nijc}`         Positive and negative parts of a DC link flow                                    GW  
=========================================================  ===============================================================================  ====
```

Used only when `IndACPowerFlow` is different from 0. The reactance {math}`X_{ijc}` and the base power {math}`S_B` are
the ones already defined for the electricity transmission system.

## Variables

They are written in **lowercase** letters.

```{eval-rst}
==========================  ==================  ===
**Electricity demand**
---------------------------------------------------
:math:`ens^p_{\omega ni}`   Energy not served   GW
==========================  ==================  ===
```

```{eval-rst}
==========================  ===================  ===
**Hydrogen demand**
----------------------------------------------------
:math:`hns^p_{\omega ni}`   Hydrogen not served  tH2/h
:math:`hex^p_{\omega ni}`   Hydrogen surplus     tH2/h
==========================  ===================  ===
```

```{eval-rst}
==========================  ===================  ===
**Heat demand**
----------------------------------------------------
:math:`htns^p_{\omega ni}`  Heat not served      GW
==========================  ===================  ===
```

```{eval-rst}
===============================================================  ==================================================================================================  ======
**Generation system**
---------------------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`icg^p_g`                                                  Candidate generator or ESS installed or not                                                         {0,1}
:math:`rcg^p_g`                                                  Candidate generator or ESS retired or not                                                           {0,1}
:math:`gp^p_{\omega ng}, gc^p_{\omega ng}`                       Generator output (discharge if an ESS) and consumption (charge if an ESS)                           GW
:math:`go^p_{\omega ne}`                                         Generator outflows of an ESS                                                                        GW
:math:`p^p_{\omega ng}`                                          Generator output of the second block (i.e., above the minimum load)                                 GW
:math:`c^p_{\omega ne}`                                          Generator charge                                                                                    GW
:math:`gh^p_{\omega ng}`                                         Heat output of a fuel heater                                                                        GW
:math:`ur^p_{\omega ng}, dr^p_{\omega ng}`                       Upward and downward operating reserves of a non-renewable generating unit.
                                                                 A unit can provide upward and downward reserves simultaneously                                      GW
:math:`ur'^p_{\omega ne}, dr'^p_{\omega ne}`                     Upward and downward operating reserves of an ESS as a consumption unit.
                                                                 A consumption unit can provide upward and downward reserves simultaneously                          GW
:math:`ura^p_{\omega ng}, dra^p_{\omega ng}`                     Upward and downward operating reserve activation of a non-renewable generating unit.
                                                                 A unit can provide upward and downward reserves simultaneously                                      GW
:math:`ura'^p_{\omega ne}, dra'^p_{\omega ne}`                   Upward and downward operating reserve activation of an ESS as a consumption unit.
                                                                 A consumption unit can provide upward and downward reserves simultaneously                          GW
:math:`urr^p_{\omega ng}, drr^p_{\omega ng}`                     Upward and downward ramp reserves of a non-renewable generating unit.
                                                                 A unit can provide upward and downward ramp reserves simultaneously                                 GW/h
:math:`ei^p_{\omega ne}`                                         Variable energy inflows of a candidate ESS (e.g., hydropower plant)                                 GW
:math:`i^p_{\omega ne}`                                          ESS stored energy (inventory, reservoir energy, state of charge)                                    GWh
:math:`s^p_{\omega ne}`                                          ESS spilled energy                                                                                  GWh
:math:`uc^p_{\omega ng}, su^p_{\omega ng}, sd^p_{\omega ng}`     Commitment, startup, and shutdown of a generation unit per load level                               {0,1}
:math:`rss^p_{\omega nt}, rsu^p_{\omega nt}, rsd^p_{\omega nt}`  Stable, ramp up, and ramp down states of a generation unit with minimum stable time per load level  {0,1}
:math:`uc'^p_{\omega g}, uc'^p_{\omega ng}`                      Maximum commitment of a generation unit for all the load levels or for each load level.
                                                                 If any generator in an exclusion group is an installation/retirement candidate, exclusivity is
                                                                 assumed per period :math:`uc'^p_{\omega g}`. When all mutually exclusive generators exist,
                                                                 it is assumed that the exclusivity is per load level :math:`uc'^p_{\omega ng}`.                     {0,1}
===============================================================  ==================================================================================================  ======
```

```{eval-rst}
======================================  ==========================================================================  ==============
**Hydropower system**
----------------------------------------------------------------------------------------------------------------------------------
:math:`icr^p_{e'}`                      Candidate reservoir installed or not                                        {0,1}
:math:`hi^p_{\omega ne'}`               Variable water inflows of a candidate reservoir (e.g., hydropower plant)    m\ :sup:`3`/s
:math:`ho^p_{\omega ne'}`               Hydro outflows of a reservoir                                               m\ :sup:`3`/s
:math:`i'^p_{\omega ne'}`               Reservoir volume                                                            hm\ :sup:`3`
:math:`s'^p_{\omega ne'}`               Reservoir spilled water                                                     hm\ :sup:`3`
:math:`ucc^p_{\omega ng}`               Consumption commitment of a reversible hydro unit per load level            {0,1}
:math:`ucc'^p_{\omega ng}`              Maximum consumption commitment of a reversible hydro unit per load level    {0,1}
======================================  ==========================================================================  ==============
```

```{eval-rst}
========================================================================  ===========================================================================  =====
**Electricity transmission system**
------------------------------------------------------------------------------------------------------------------------------------------------------------
:math:`ict^p_{ijc}`                                                       Candidate transmission installed or not                                      {0,1}
:math:`swt^p_{\omega nijc}, son^p_{\omega nijc}, sof^p_{\omega nijc}`     Switching state, switch-on, and switch-off of an electric transmission line  {0,1}
:math:`f^p_{\omega nijc}`                                                 Power flow through an electric transmission line                             GW
:math:`l^p_{\omega nijc}`                                                 Half ohmic losses of an electric transmission line                           GW
:math:`\theta^p_{\omega ni}`                                              Voltage angle of a node                                                      rad
========================================================================  ===========================================================================  =====
```

```{eval-rst}
========================================================================  ==============================================================  =====
**Hydrogen transmission system**
-----------------------------------------------------------------------------------------------------------------------------------------------
:math:`ich^p_{ijc}`                                                       Candidate hydrogen pipeline installed or not                    {0,1}
:math:`fh^p_{\omega nijc}`                                                Hydrogen flow through a hydrogen pipeline                       tH2/h
========================================================================  ==============================================================  =====
```

```{eval-rst}
========================================================================  ==============================================================  ======
**Heat transmission system**
------------------------------------------------------------------------------------------------------------------------------------------------
:math:`icp^p_{ijc}`                                                       Candidate heat pipe installed or not                            {0,1}
:math:`fp^p_{\omega nijc}`                                                Heat flow through a heat pipe                                   GW
========================================================================  ==============================================================  ======
```

```{eval-rst}
==================================================  ========================================================  =====
**AC optimal power flow**
-------------------------------------------------------------------------------------------------------------------
:math:`w^p_{\omega ni}`                             Squared voltage magnitude of a node, :math:`|V_i|^2`      p.u. 
:math:`vr^p_{\omega ni}, vm^p_{\omega ni}`          Real and imaginary parts of the voltage of a node         p.u. 
:math:`cu^p_{\omega nijc}`                          Squared current magnitude of a line, :math:`|I_{ij}|^2`   p.u. 
:math:`q^p_{\omega nijc}, q'^p_{\omega nijc}`       Reactive power flow of a line, sending and receiving end  Gvar 
:math:`f'^p_{\omega nijc}`                          Active power flow of a line, receiving end                GW   
:math:`wr^p_{\omega nijc}, wm^p_{\omega nijc}`      Real and imaginary parts of :math:`W_{ij}=V_i V_j^*`      p.u. 
:math:`qg^p_{\omega ng}`                            Reactive power output of a generator                      Gvar 
:math:`qs^p_{\omega ns}`                            Reactive power injected by a shunt device                 Gvar 
:math:`us^p_{\omega ns}`                            In-service state of a switchable shunt device             {0,1}
:math:`ics_s`                                       Candidate shunt device installed or not                   {0,1}
:math:`qns^{+p}_{\omega ni}, qns^{-p}_{\omega ni}`  Reactive power not served and not absorbed                Gvar 
:math:`np^p_{\omega ni}`                            Net position of a node, used by the flow-based method     GW   
==================================================  ========================================================  =====
```

Used only when `IndACPowerFlow` is different from 0. The voltage angle {math}`\theta^p_{\omega ni}`, the active power
flow {math}`f^p_{\omega nijc}`, and the half ohmic losses {math}`l^p_{\omega nijc}` are the ones already defined for
the electricity transmission system.

## Equations

In this section, we replicate the mathematical formulation written in the code, which is specifically oriented toward numerical stability and efficiency, to
make it easier to understand. The names in parentheses correspond to the names of the constraints in the code.

**Objective function**: minimization of total (investment and operation) cost for the multi-period scope of the model

Electricity, heat, and hydrogen generation, (energy and reservoir) storage, and (electricity, hydrogen, and heat) network investment cost plus retirement cost
[M€]

System fixed costs by sector (investment and fixed operation costs): «`eTotalFElecCost`» (electricity), «`eTotalFHydroCost`» (hydro), «`eTotalFH2Cost`»
(hydrogen), «`eTotalFHeatCost`» (heat); aggregated as «`eTotalICost`»

```{math}
eTotalICost = \sum_{p} DF^p [\sum_{g} CFG_g icg^p_g + \sum_{g} CFR_g rcg^p_g + \sum_{e'} CFE_{e'} icr^p_{e'} + \sum_{ijc} CFT_{ijc} ict^p_{ijc} + \sum_{ijc} CFH_{ijc} ich^p_{ijc} + \sum_{ijc} CFP_{ijc} icp^p_{ijc}] +
```

Electricity, heat, and hydrogen expected generation operation cost [M€] «`eTotalGCost`»

```{math}
\sum_{p \omega ng} {DF^p [P^p_{\omega} DUR^p_{\omega n} (CV^p_{\omega ng} gp^p_{\omega ng} + CF^p_{\omega ng} uc^p_{\omega ng}) + CSU_g su^p_{\omega ng} + CSD_g sd^p_{\omega ng} + CR_g ur^p_{\omega ng} + CR_g dr^p_{\omega ng}]} +
```

Expected consumption operation cost [M€] «`eTotalCCost`»

```{math}
\sum_{p \omega ne}{DF^p P^p_{\omega} DUR^p_{\omega n} CV_e gc^p_{\omega ne}} +
```

Expected generation emission cost [M€] «`eTotalECost`» «`eTotalECostArea`»

```{math}
\sum_{p \omega ng} {DF^p P^p_{\omega} DUR^p_{\omega n} CE^p_{\omega ng} gp^p_{\omega ng}} +
```

Expected network operation cost [M€]. This cost penalizes with an {math}`\epsilon` the superfluous network losses caused by spillage/curtailment «`eTotalNCost`»

```{math}
\sum_{p \omega nijc}{DF^p P^p_{\omega} DUR^p_{\omega n} \epsilon l^p_{\omega nijc}} +
```

Electricity, hydrogen, and heat expected reliability cost [M€] «`eTotalRElecCost`, `eTotalRH2Cost`, `eTotalRHeatCost`»

The penalty for hydrogen surplus is `0.5 CHNS`, a common assumption reflecting that the cost of hydrogen surplus is much lower than the cost of hydrogen not
served, and this is applied internally by the model.

```{math}
\sum_{p \omega ni}{DF^p P^p_{\omega} DUR^p_{\omega n} CENS \; ens^p_{\omega ni}} + \sum_{p \omega ni}{DF^p P^p_{\omega} CHNS (hns^p_{\omega ni}+0.5 hex^p_{\omega ni})} + \sum_{p \omega ni}{DF^p P^p_{\omega} DUR^p_{\omega n} CHtNS \; htns^p_{\omega ni}}
```

All the periodic (annual) costs of a period {math}`p` are updated considering that the period (e.g., 2030) is replicated for a number of years defined by its
weight {math}`WG^p` (e.g., 5 times) and discounted to the base year {math}`T` (e.g., 2020) with this discount factor
{math}`DF^p = \frac{(1+\delta)^{WG^p}-1}{\delta(1+\delta)^{WG^p-1+p-T}}`.

**Constraints**

**Generation and network investment and retirement**

Investment and retirement decisions in consecutive years «`eConsecutiveGenInvest`» «`eConsecutiveGenRetire`» «`eConsecutiveRsrInvest`» «`eConsecutiveNetInvest`»
«`eConsecutiveNetH2Invest`» «`eConsecutiveNetHeatInvest`»

```{math}
icg^{p-1}_g \leq icg^p_g \quad \forall pg, g \in CG
```

```{math}
rcg^{p-1}_g \leq rcg^p_g \quad \forall pg, g \in CG
```

```{math}
icr^{p-1}_{e'} \leq icr^p_{e'} \quad \forall pe', e' \in CR
```

```{math}
ict^{p-1}_{ijc} \leq ict^p_{ijc} \quad \forall pijc, ijc \in CL
```

```{math}
ich^{p-1}_{ijc} \leq ich^p_{ijc} \quad \forall pijc, ijc \in CH
```

```{math}
icp^{p-1}_{ijc} \leq icp^p_{ijc} \quad \forall pijc, ijc \in CP
```

**Generation operation**

Commitment decision bounded by the investment decision for candidate committed units (all except the VRES units) [p.u.] «`eInstallGenComm`»

```{math}
uc^p_{\omega ng} \leq icg^p_g \quad \forall p \omega ng, g \in CG
```

Commitment decision bounded by the investment or retirement decision for candidate ESS [p.u.] «`eInstallESSComm`» «`eUninstallGenComm`»

```{math}
uc^p_{\omega ne} \leq icg^p_e \quad \forall p \omega ne, e \in CE
```

```{math}
uc^p_{\omega ne} \leq 1-rcg^p_e \quad \forall p \omega ne, e \in CE
```

Output and consumption bounded by investment or retirement decision for candidate ESS [p.u.] «`eInstallGenCap`» «`eUninstallGenCap`» «`eInstallConESS`»

```{math}
\frac{gp^p_{\omega ng}}{\overline{GP}^p_{\omega ng}} \leq icg^p_g \quad \forall p \omega ng, g \in CG
```

```{math}
\frac{gp^p_{\omega ng}}{\overline{GP}^p_{\omega ng}} \leq 1 - rcg^p_g \quad \forall p \omega ng, g \in CG
```

```{math}
\frac{gc^p_{\omega ne}}{\overline{GP}^p_{\omega ne}} \leq icg^p_e \quad \forall p \omega ne, e \in CE
```

Heat production with fuel heater bounded by investment decision for candidate fuel heater [p.u.] «`eInstallFHUCap`»

```{math}
\frac{gh^p_{\omega ng}}{\overline{GH}^p_{\omega ng}} \leq icg^p_g \quad \forall p \omega ng, g \in CB
```

Adequacy electricity system reserve margin [p.u.] «`eAdequacyReserveMarginElec`»

```{math}
\sum_{g \in a, EG} \overline{GP}_g A_g + \sum_{g \in a, CG} icg^p_g \overline{GP}_g A_g \geq PD_{pa} RME_{pa} \quad \forall pa
```

Adequacy heat system reserve margin [p.u.] «`eAdequacyReserveMarginHeat`»

```{math}
\sum_{g \in a, EB} \overline{GH}_g A_g + \sum_{g \in a, CB} icg^p_g \overline{GH}_g A_g \geq PDHt_{pa} RMH_{pa} \quad \forall pa
```

Maximum CO2 emission per period, scenario, and area [MtCO2] «`eMaxSystemEmission`»

```{math}
\sum_{ng, g \in a} {DUR^p_{\omega n} ER_g gp^p_{\omega ng}} \leq EL_{pa} \quad \forall p \omega a
```

Minimum RES energy per period, scenario, and area [GW] «`eMinSystemRESEnergy`» «`eTotalRESEnergyArea`»

```{math}
\frac{\sum_{ng} {DUR^p_{\omega n} gp^p_{\omega ng}}}{\sum_{n} {DUR^p_{\omega n}}} \geq \frac{RL_{pa}}{\sum_{n} {DUR^p_{\omega n}}}  \quad \forall p \omega a
```

Balance of electricity generation and demand at each node with ohmic losses [GW] «`eBalanceElec`»

```{math}
\sum_{g \in i} gp^p_{\omega ng} - \sum_{e \in i} gc^p_{\omega ne} + ens^p_{\omega ni} = D^p_{\omega ni} + \sum_{jc} l^p_{\omega nijc} + \sum_{jc} l^p_{\omega njic} + \sum_{jc} f^p_{\omega nijc} - \sum_{jc} f^p_{\omega njic} \quad \forall p \omega ni
```

The sum of the inertia of the committed units must satisfy the system inertia requirement for each area [s] «`eSystemInertia`»

```{math}
\sum_{g \in a} GI_g uc^p_{\omega ng} \geq SI^p_{\omega na} \quad \forall p \omega na
```

Upward and downward operating reserves provided for each area by non-renewable generators (including ESS when generating) and ESS when charging [GW]
«`eOperReserveUp`» «`eOperReserveDw`»

```{math}
\sum_{g \in a} ur^p_{\omega ng} + \sum_{e \in a} ur'^p_{\omega ne} = UR^p_{\omega na} \quad \forall p \omega na
```

```{math}
\sum_{g \in a} dr^p_{\omega ng} + \sum_{e \in a} dr'^p_{\omega ne} = DR^p_{\omega na} \quad \forall p \omega na
```

Upward and downward operating reserve activation provided for all the areas by non-renewable generators (including ESS when generating) and ESS when charging
[GW] «`eOperReserveUpEnergy`» «`eOperReserveDwEnergy`»

```{math}
\sum_g ura^p_{\omega ng} + \sum_e ura'^p_{\omega ne} = \sum_a URA^p_{\omega na} \quad \forall p \omega n
```

```{math}
\sum_g dra^p_{\omega ng} + \sum_e dra'^p_{\omega ne} = \sum_a DRA^p_{\omega na} \quad \forall p \omega n
```

Upward and downward operating reserve activation lower than the upward and downward operating reserves provided for each non-renewable generator (including ESS
when generating) and ESS when charging [GW] «`eReserveUpEnergy`» «`eReserveDwEnergy`» «`eESSReserveUpEnergy`» «`eESSReserveDwEnergy`»

```{math}
ura^p_{\omega ng} \leq ur^p_{\omega ng} \quad \forall p \omega ng
```

```{math}
ura'^p_{\omega ne} \leq ur'^p_{\omega ne} \quad \forall p \omega ne
```

```{math}
dra^p_{\omega ng} \leq dr^p_{\omega ng} \quad \forall p \omega ng
```

```{math}
dra'^p_{\omega ne} \leq dr'^p_{\omega ne} \quad \forall p \omega ne
```

Upward and downward ramp reserves provided for the system by non-renewable generators (including ESS when generating) [GW/h] «`eSystemRampUp`» «`eSystemRampDw`»

```{math}
\frac{\sum_g urr^p_{\omega ng}}{DUR^p_{\omega n}} \geq \sum_a URR^p_{\omega na} \quad \forall p \omega n
```

```{math}
\frac{\sum_g drr^p_{\omega ng}}{DUR^p_{\omega n}} \geq \sum_a DRR^p_{\omega na} \quad \forall p \omega n
```

It is assumed that the ramp reserves provided by the generators can be shared among areas of the system.

Ratio between downward and upward operating reserves for each area provided by non-renewable generators (including ESS when generating) and ESS when charging
[GW] «`eReserveMinRatioDwUp`» «`eReserveMaxRatioDwUp`» «`eRsrvMinRatioDwUpESS`» «`eRsrvMaxRatioDwUpESS`». The corresponding constraints are not formulated if
{math}`\underline{DtUR}=0` and {math}`\overline{DtUR}=1`.

```{math}
\underline{DtUR} \: ur^p_{\omega ng}  \leq dr^p_{\omega ng}  \leq \overline{DtUR} \: ur^p_{\omega ng}  \quad \forall p \omega ng
```

```{math}
\underline{DtUR} \: ur'^p_{\omega ne} \leq dr'^p_{\omega ne} \leq \overline{DtUR} \: ur'^p_{\omega ne} \quad \forall p \omega ne
```

VRES units (i.e., those with linear variable cost equal to 0 and no storage capacity) do not contribute to the operating reserves.

Operating reserves from ESS can only be provided if enough energy is available for production [GWh] «`eReserveUpIfEnergy`»

```{math}
\frac{(p^p_{\omega ne} + ur^p_{\omega ne} + \underline{GP}^p_{\omega ne})DUR^p_{\omega n}}{\sqrt{EF_e}} \leq i^p_{\omega ne} - \underline{I}^p_{\omega ne} \quad \forall p \omega ne
```

or if there is enough storage capacity left for charging [GWh] «`eESSReserveDwIfEnergy`»

```{math}
(c^p_{\omega ne} + dr'^p_{\omega ne} + \underline{GC}^p_{\omega ne}) DUR^p_{\omega n} \sqrt{EF_e} \leq \overline{I}^p_{\omega ne} - i^p_{\omega ne} \quad \forall p \omega ne
```

Maximum and minimum relative inventory of ESS candidates (only for load levels that are multiples of 1, 24, 168, 672 h depending on the ESS storage type,
represented as {math}`n|\tau_e`) constrained by the ESS commitment decision times the maximum capacity [p.u.] «`eMaxInventory2Comm`» «`eMinInventory2Comm`»

```{math}
\frac{i^p_{\omega ne}}{\overline{I}^p_{\omega ne}}  \leq uc^p_{\omega ne} \quad \forall p \omega ne, n|\tau_e, e \in CE
```

```{math}
\frac{i^p_{\omega ne}}{\underline{I}^p_{\omega ne}} \geq uc^p_{\omega ne} \quad \forall p \omega ne, n|\tau_e, e \in CE
```

Energy inflows of ESS candidates (only for load levels that are multiples of 1, 24, 168, 672 h, depending on the ESS storage type, represented as
{math}`n|\tau_e`) constrained by the ESS commitment decision times the energy inflows data [p.u.] «`eInflows2Comm`»

```{math}
\frac{ei^p_{\omega ne}}{EI^p_{\omega ne}} \leq uc^p_{\omega ne} \quad \forall p \omega ne, n|\tau_e, e \in CE
```

ESS energy inventory (only for load levels that are multiples of 1, 24, 168 h depending on the ESS storage type, represented as {math}`n|\tau_e`) [GWh]
«`eESSInventory`»

```{math}
i^p_{\omega,n-\tau_e,e} + \sum_{n' = n-\tau_e}^n DUR^p_{\omega n'} (EI^p_{\omega n'e} - go^p_{\omega n'e} - \frac{1}{\sqrt{EF_e}} gp^p_{\omega n'e} + \sqrt{EF_e} gc^p_{\omega n'e}) = i^p_{\omega ne} + s^p_{\omega ne} \quad \forall p \omega ne, n|\tau_e, e \in EE
```

```{math}
i^p_{\omega,n-\tau_e,e} + \sum_{n' = n-\tau_e}^n DUR^p_{\omega n'} (ei^p_{\omega n'e} - go^p_{\omega n'e} - \frac{1}{\sqrt{EF_e}} gp^p_{\omega n'e} + \sqrt{EF_e} gc^p_{\omega n'e}) = i^p_{\omega ne} + s^p_{\omega ne} \quad \forall p \omega ne, n|\tau_e, e \in CE
```

The initial inventory of the ESS candidates divided by their initial storage {math}`I^p_{\omega e}` is equal to the final inventory divided by their initial
storage [p.u.] «`eIniFinInventory`».

```{math}
\frac{i^p_{\omega,0,e}}{I^p_{\omega e}} = \frac{i^p_{\omega,N,e}}{I^p_{\omega e}} \quad \forall p \omega e, e \in CE
```

The initial inventory of the ESS candidates divided by their initial storage {math}`I^p_{\omega e}` is bounded by the commitment decision [p.u.]
«`eIniInventory`».

```{math}
\frac{i^p_{\omega,0,e}}{I^p_{\omega e}} \leq uc^p_{\omega ne} \quad \forall p \omega ne, e \in CE
```

Maximum shift time of stored energy [GWh]. It is intended to be applied to demand-side management or data center flexibility «`eMaxShiftTime`»

```{math}
DUR^p_{\omega n} EF_e gc^p_{\omega ne} \leq \sum_{n' = n}^{n+ST_e} DUR^p_{\omega n'} gp^p_{\omega n'e} \quad \forall p \omega ne
```

ESS outflows (only for load levels that are multiples of 1, 24, 168, 672, and 8736 h, depending on the ESS outflow cycle, represented as {math}`n|\rho_e`) must
be satisfied [GWh] «`eEnergyOutflows`»

```{math}
\sum_{n' = n-\rho_e}^n (go^p_{\omega n'e} - EO^p_{\omega n'e}) DUR^p_{\omega n'} = 0 \quad \forall p \omega ne, n|\rho_e
```

Maximum and minimum energy production (only for load levels that are multiples of 24, 168, 672, 8736 h depending on the unit energy type, represented as
{math}`n|\sigma_g`) must be satisfied [GWh] «`eMaximumEnergy`» «`eMinimumEnergy`»

```{math}
\sum_{n' = n-\sigma_g}^n (gp^p_{\omega n'g} - \overline{E}^p_{\omega n'g})  DUR^p_{\omega n'} \leq 0 \quad \forall p \omega ng, n|\sigma_g
```

```{math}
\sum_{n' = n-\sigma_g}^n (gp^p_{\omega n'g} - \underline{E}^p_{\omega n'g}) DUR^p_{\omega n'} \geq 0 \quad \forall p \omega ng, n|\sigma_g
```

Maximum and minimum output of the second block of a committed unit (all except the VRES units) [p.u.] «`eMaxOutput2ndBlock`» «`eMinOutput2ndBlock`»

- D.A. Tejada-Arango, S. Lumbreras, P. Sánchez-Martín, and A. Ramos "Which Unit-Commitment Formulation is Best? A Systematic Comparison" IEEE Transactions on
  Power Systems 35 (4): 2926-2936, Jul 2020. [10.1109/TPWRS.2019.2962024](https://doi.org/10.1109/TPWRS.2019.2962024)
- C. Gentile, G. Morales-España, and A. Ramos "A tight MIP formulation of the unit commitment problem with start-up and shut-down constraints" EURO Journal on
  Computational Optimization 5 (1), 177-201, Mar 2017. [10.1007/s13675-016-0066-y](https://doi.org/10.1007/s13675-016-0066-y)
- G. Morales-España, A. Ramos, and J. Garcia-Gonzalez "An MIP Formulation for Joint Market-Clearing of Energy and Reserves Based on Ramp Scheduling" IEEE
  Transactions on Power Systems 29 (1): 476-488, Jan 2014. [10.1109/TPWRS.2013.2259601](https://doi.org/10.1109/TPWRS.2013.2259601)
- G. Morales-España, J.M. Latorre, and A. Ramos "Tight and Compact MILP Formulation for the Thermal Unit Commitment Problem" IEEE Transactions on Power Systems
  28 (4): 4897-4908, Nov 2013. [10.1109/TPWRS.2013.2251373](https://doi.org/10.1109/TPWRS.2013.2251373)

```{math}
\frac{p^p_{\omega ng} + ur^p_{\omega ng} + urr^p_{\omega ng}}{\overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}} \leq uc^p_{\omega ng} - su^p_{\omega ng} - sd^p_{\omega,n+1,g} \quad \forall p \omega ng
```

```{math}
p^p_{\omega ng} - dr^p_{\omega ng} - drr^p_{\omega ng} \geq 0                \quad \forall p \omega ng
```

Maximum and minimum charge of a non-hydropower ESS [p.u.] «`eMaxCharge`» «`eMinCharge`»

```{math}
\frac{c^p_{\omega ne} + dr'^p_{\omega ne}}{\overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}} \leq 1 \quad \forall p \omega ne
```

```{math}
c^p_{\omega ne} - ur'^p_{\omega ne} \geq 0 \quad \forall p \omega ne
```

Maximum charge of a hydro unit [p.u.] «`eMaxCharge`»

```{math}
\frac{c^p_{\omega nh} + dr'^p_{\omega nh}}{\overline{GC}^p_{\omega nh} - \underline{GC}^p_{\omega nh}} \leq ucc^p_{\omega nh} \quad \forall p \omega nh
```

Incompatibility between charge and discharge of a non-hydropower ESS, including the activation energy in the worst direction, and of a hydro unit [p.u.]
«`eChargeDischarge`»

```{math}
\frac{p^p_{\omega ne} + URA \: ur'^p_{\omega ne}}{\overline{GP}^p_{\omega ne} - \underline{GP}^p_{\omega ne}} + \frac{c^p_{\omega ne} + DRA \: dr'^p_{\omega ne}}{\overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}} \leq 1 \quad \forall p \omega ne
```

```{math}
uc^p_{\omega nh} + ucc^p_{\omega nh} \leq 1 \quad \forall p \omega nh
```

If there are operating reserve activation files, the constraint for the non-hydropower ESS is:

```{math}
\frac{p^p_{\omega ne} + ura'^p_{\omega ne}}{\overline{GP}^p_{\omega ne} - \underline{GP}^p_{\omega ne}} + \frac{c^p_{\omega ne} + dra'^p_{\omega ne}}{\overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}} \leq 1 \quad \forall p \omega ne
```

Total output of a committed unit (all except the VRES units) [GW] «`eTotalOutput`»

```{math}
\frac{gp^p_{\omega ng}}{\underline{GP}^p_{\omega ng}} = uc^p_{\omega ng} + \frac{p^p_{\omega ng} + URA \: ur^p_{\omega ng} - DRA \: dr^p_{\omega ng}}{\underline{GP}^p_{\omega ng}} \quad \forall p \omega ng
```

If there are operating reserve activation files, the constraint is:

```{math}
\frac{gp^p_{\omega ng}}{\underline{GP}^p_{\omega ng}} = uc^p_{\omega ng} + \frac{p^p_{\omega ng} + ura^p_{\omega ng} - dra^p_{\omega ng}}{\underline{GP}^p_{\omega ng}} \quad \forall p \omega ng
```

Total charge of a non-hydropower ESS [GW] «`eESSTotalCharge`»

```{math}
\frac{gc^p_{\omega ne}}{\underline{GC}^p_{\omega ne}} = 1 + \frac{c^p_{\omega ne} - URA \: ur'^p_{\omega ne} + DRA \: dr'^p_{\omega ne}}{\underline{GC}^p_{\omega ne}} \quad \forall p \omega ne
```

If there are operating reserve activation files, the constraint is:

```{math}
\frac{gc^p_{\omega ne}}{\underline{GC}^p_{\omega ne}} = 1 + \frac{c^p_{\omega ne} - ura'^p_{\omega ne} + dra'^p_{\omega ne}}{\underline{GC}^p_{\omega ne}} \quad \forall p \omega ne
```

Total charge of a hydro unit [GW] «`eESSTotalCharge`»

```{math}
\frac{gc^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} = ucc^p_{\omega nh} + \frac{c^p_{\omega nh} - URA \: ur'^p_{\omega nh} + DRA \: dr'^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} \quad \forall p \omega nh
```

If there are operating reserve activation files, the constraint is:

```{math}
\frac{gc^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} = ucc^p_{\omega nh} + \frac{c^p_{\omega nh} - ura'^p_{\omega nh} + dra'^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} \quad \forall p \omega nh
```

Incompatibility between charge and outflow use of an ESS [p.u.] «`eChargeOutflows`»

```{math}
\frac{go^p_{\omega ne} + c^p_{\omega ne}}{\overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}} \leq 1 \quad \forall p \omega ne
```

Logical relation between commitment, startup, and shutdown status of a committed unit (all except the VRES units) [p.u.] «`eUCStrShut`»

```{math}
uc^p_{\omega ng} - uc^p_{\omega,n-1,g} = su^p_{\omega ng} - sd^p_{\omega ng} \quad \forall p \omega ng
```

Logical relation between stable, ramp up, and ramp down states (generating units with stable time) [p.u.] «`eStableStates`»

```{math}
rss^p_{\omega nt} + rsu^p_{\omega nt} + rsd^p_{\omega nt} = uc^p_{\omega nt} \quad \forall p \omega nt
```

Maximum commitment of a committable unit (all except the VRES units) for all the load levels [p.u.] «`eMaxCommitmentYearly`»

```{math}
uc^p_{\omega ng} \leq uc'^p_{\omega g} \quad \forall p \omega ng
```

Maximum consumption commitment of a reversible hydro unit for all the load levels [p.u.] «`eMaxCommitmentConsYearly`»

```{math}
ucc^p_{\omega ng} \leq ucc'^p_{\omega g} \quad \forall p \omega ng
```

Maximum commitment of a committable unit (all except the VRES units) for each load level [p.u.] «`eMaxCommitmentHourly`»

```{math}
uc^p_{\omega ng} \leq uc'^p_{\omega ng} \quad \forall p \omega ng
```

Maximum of all the capacity factors [p.u.] «`eMaxCommitGenYearly`»

```{math}
\frac{gp^p_{\omega ng}}{\overline{GP}_g} \leq uc'^p_{\omega g} \quad \forall p \omega ng
```

Maximum of all the capacity factors [p.u.] «`eMaxCommitGenHourly`»

```{math}
\frac{gp^p_{\omega ng}}{\overline{GP}_g} \leq uc'^p_{\omega ng} \quad \forall p \omega ng
```

Yearly mutually exclusive {math}`g` and {math}`g'` units (e.g., thermal, ESS, VRES units) [p.u.] «`eExclusiveGensYearly`»

```{math}
uc'^p_{\omega g} + uc'^p_{\omega g'} + ucc'^p_{\omega g} + ucc'^p_{\omega g'} \leq 1 \quad \forall p \omega gg'
```

Hourly mutually exclusive {math}`g` and {math}`g'` units (e.g., thermal, ESS, VRES units) [p.u.] «`eExclusiveGensHourly`»

```{math}
uc'^p_{\omega ng} + uc'^p_{\omega ng'} + ucc'^p_{\omega ng} + ucc'^p_{\omega ng'} \leq 1 \quad \forall p \omega ngg'
```

The initial commitment of the units for every period, scenario, and stage is determined by the model based on the merit order loading, including the VRES and
ESS units.

Maximum ramp up and ramp down for the second block of a non-renewable (thermal, hydro) unit [p.u.] «`eRampUp`» «`eRampDw`»

- P. Damcı-Kurt, S. Küçükyavuz, D. Rajan, and A. Atamtürk, “A polyhedral study of production ramping,” Math. Program., vol. 158, no. 1–2, pp. 175–205, Jul.
  2016. [10.1007/s10107-015-0919-9](https://doi.org/10.1007/s10107-015-0919-9)

```{math}
\frac{- p^p_{\omega,n-1,g} - dr^p_{\omega,n-1,g} + p^p_{\omega ng} + ur^p_{\omega ng}}{DUR^p_{\omega n} RU_g} \leq   uc^p_{\omega ng}      - su^p_{\omega ng} \quad \forall p \omega ng
```

```{math}
\frac{- p^p_{\omega,n-1,g} - ur^p_{\omega,n-1,g} + p^p_{\omega ng} + dr^p_{\omega ng}}{DUR^p_{\omega n} RD_g} \geq - uc^p_{\omega,n-1,g} + sd^p_{\omega ng} \quad \forall p \omega ng
```

Maximum ramp down and ramp up for the charge of an ESS [p.u.] «`eRampUpCharge`» «`eRampDwCharge`»

```{math}
\frac{- c^p_{\omega,n-1,e} - ur'^p_{\omega,n-1,e} + c^p_{\omega ne} + dr'^p_{\omega ne}}{DUR^p_{\omega n} RD_e} \leq   1 \quad \forall p \omega ne
```

```{math}
\frac{- c^p_{\omega,n-1,e} + dr'^p_{\omega,n-1,e} + c^p_{\omega ne} - ur'^p_{\omega ne}}{DUR^p_{\omega n} RU_e} \geq - 1 \quad \forall p \omega ne
```

Detection of ramp up and ramp down state for the second block of a non-renewable (thermal) unit with minimum stable time [p.u.] «`eRampUpState`»
«`eRampDwState`». The parameter {math}`\epsilon` is added to detect whether the generator is ramping up/down. It is defined in the code as 1e-4 (of the ramp
up/down limit).

- F. Labora, A. Ramos “Tight and Compact Formulations for Nuclear Power Plant Flexible Operation” TechRxiv. February 2026.
  [10.36227/techrxiv.177004916.61674766/v1](https://doi.org/10.36227/techrxiv.177004916.61674766/v1)

```{math}
\frac{- p^p_{\omega,n-1,t} + p^p_{\omega nt}}{DUR^p_{\omega n} RU_t} \leq rsu^p_{\omega nt} - \epsilon \cdot rsd^p_{\omega nt} \quad \forall p \omega nt
```

```{math}
\frac{  p^p_{\omega,n-1,t} - p^p_{\omega nt}}{DUR^p_{\omega n} RD_t} \leq rsd^p_{\omega nt} - \epsilon \cdot rsu^p_{\omega nt} \quad \forall p \omega nt
```

The model can also consider a dead band, which means that ramps below a certain threshold in p.u. set by {math}`\epsilon` should not be restricted. In this
case, {math}`\epsilon` is defined in the code as 1e-2 (of the ramp up/down limit).

```{math}
\frac{- p^p_{\omega,n-1,t} + p^p_{\omega nt}}{DUR^p_{\omega n} RU_t} \leq rsu^p_{\omega nt} - \epsilon (rsd^p_{\omega nt} - rss^p_{\omega nt}) \quad \forall p \omega nt
```

```{math}
\frac{  p^p_{\omega,n-1,t} - p^p_{\omega nt}}{DUR^p_{\omega n} RD_t} \leq rsd^p_{\omega nt} - \epsilon (rsu^p_{\omega nt} - rss^p_{\omega nt}) \quad \forall p \omega nt
```

Minimum uptime and downtime of a thermal unit [p.u.] «`eMinUpTime`» «`eMinDownTime`»

- D. Rajan and S. Takriti, “Minimum up/down polytopes of the unit commitment problem with start-up costs,” IBM, New York, Technical Report RC23628, 2005.
  <https://pdfs.semanticscholar.org/b886/42e36b414d5929fed48593d0ac46ae3e2070.pdf>

```{math}
\sum_{n'=n-TU_t}^n su^p_{\omega n't} \leq     uc^p_{\omega nt} \quad \forall p \omega nt
```

```{math}
\sum_{n'=n-TD_t}^n sd^p_{\omega n't} \leq 1 - uc^p_{\omega nt} \quad \forall p \omega nt
```

Minimum stable time of a thermal unit [p.u.] «`eMinStableTime`». In the code, you can select the simplified formulation (first) or the tight, computationally
efficient formulation (second). With the simplified formulation, ramp-down maneuvers can no longer be split into several periods to avoid restrictions.

```{math}
rsu^p_{\omega nt} + \sum_{n'=n-TS_t-1}^{n-1} rsd^p_{\omega n't} \leq 1 \quad \forall p \omega nt
```

```{math}
rsu^p_{\omega nt} + rsd^p_{\omega n't} \leq 1 \quad \forall p \omega nn't, n' \in [n-TS_t-1,n-1]
```

**Reservoir operation**

Maximum and minimum relative volume of reservoir candidates (only for load levels that are multiples of 1, 24, 168, 672 h depending on the reservoir volume
type, represented as {math}`n|\tau_{e'}`) constrained by the hydro commitment decision times the maximum capacity [p.u.] «`eMaxVolume2Comm`» «`eMinVolume2Comm`»

```{math}
\frac{i'^p_{\omega ne'}}{\overline{I'}^p_{\omega ne'}}  \leq \sum_{h \in dw(e')} uc^p_{\omega nh} \quad \forall p \omega ne', e' \in CR
```

```{math}
\frac{i'^p_{\omega ne'}}{\underline{I'}^p_{\omega ne'}} \geq \sum_{h \in dw(e')} uc^p_{\omega nh} \quad \forall p \omega ne', e' \in CR
```

Operating reserves from a hydropower plant can only be provided if enough water is available for turbining at the upstream reservoirs [p.u.]
«`eTrbReserveUpIfUpstream`»

```{math}
\frac{p^p_{\omega nh} + ur^p_{\omega nh}}{\underline{GP}^p_{\omega nh}} + uc^p_{\omega nh} \leq \frac{\sum_{rs \in up(h)}  (i'^p_{\omega nrs} - \underline{I'}^p_{\omega nrs}) \cdot PF_h}{DUR^p_{\omega n} \underline{GP}^p_{\omega nh}} \quad \forall p \omega nh
```

and if there is enough spare volume to store the water downstream «`eTrbReserveUpIfDownstream`»

```{math}
\frac{p^p_{\omega nh} + ur^p_{\omega nh}}{\underline{GP}^p_{\omega nh}} + uc^p_{\omega nh} \leq \frac{\sum_{rs \in dw(h)}  (\overline{I'}^p_{\omega nrs} - i'^p_{\omega nrs}) \cdot PF_h}{DUR^p_{\omega n} \underline{GP}^p_{\omega nh}} \quad \forall p \omega nh
```

Operating reserves while pumping can only be provided if there is enough water available in the reservoirs the pump draws from «`ePmpReserveDwIfDownstream`»

```{math}
\left(\frac{c^p_{\omega nh} + dr^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} + ucc^p_{\omega nh}\right) \cdot EF_h \leq \frac{\sum_{rs \in up(h)} (i'^p_{\omega nrs} - \underline{I'}^p_{\omega nrs}) \cdot PF_h}{DUR^p_{\omega n} \underline{GC}^p_{\omega nh}} \quad \forall p \omega nh
```

and if there is enough spare volume in the reservoirs into which the pump delivers the water «`ePmpReserveDwIfUpstream`»

```{math}
\left(\frac{c^p_{\omega nh} + dr^p_{\omega nh}}{\underline{GC}^p_{\omega nh}} + ucc^p_{\omega nh}\right) \cdot EF_h \leq \frac{\sum_{rs \in dw(h)}  (\overline{I'}^p_{\omega nrs} - i'^p_{\omega nrs}) \cdot PF_h}{DUR^p_{\omega n} \underline{GC}^p_{\omega nh}} \quad \forall p \omega nh
```

Water volume for each hydro reservoir (only for load levels that are multiples of 1, 24, 168, 672 h, depending on the reservoir storage type, represented as
{math}`n|\tau_{e'}`) \[hm{sup}`3`\] «`eHydroInventory`»

```{math}
i'^p_{\omega,n-\tau_e',e'} + \sum_{n' = n-\tau_e'}^n DUR^p_{\omega n'} (0.0036 HI^p_{\omega n'e'} - 0.0036 ho^p_{\omega n'e'} - \sum_{h \in dw(e')} gp^p_{\omega n'h} / PF_h + \sum_{h \in up(e')} gp^p_{\omega n'h} / PF_h +
```
```{math}
+ \sum_{h \in up(e')} EF_e' gc^p_{\omega n'h} / PF_h - \sum_{h \in dw(e')} EF_e' gc^p_{\omega n'h} / PF_h) = i'^p_{\omega ne'} + s'^p_{\omega ne'} - \sum_{e'' \in up(e')} s'^p_{\omega ne''} \quad \forall p \omega ne', n|\tau_{e'}, e' \in ER
```

```{math}
i'^p_{\omega,n-\tau_e',e'} + \sum_{n' = n-\tau_e'}^n DUR^p_{\omega n'} (0.0036 hi^p_{\omega n'e'} - 0.0036 ho^p_{\omega n'e'} - \sum_{h \in dw(e')} gp^p_{\omega n'h} / PF_h + \sum_{h \in up(e')} gp^p_{\omega n'h} / PF_h +
```
```{math}
+ \sum_{h \in up(e')} EF_e' gc^p_{\omega n'h} / PF_h - \sum_{h \in dw(e')} EF_e' gc^p_{\omega n'h} / PF_h) = i'^p_{\omega ne'} + s'^p_{\omega ne'} - \sum_{e'' \in up(e')} s'^p_{\omega ne''} \quad \forall p \omega ne', n|\tau_{e'}, e' \in CR
```

The initial volume of the hydro reservoir divided by its initial volume {math}`I^p_{\omega e'}` is equal to the final volume divided by its initial volume
[p.u.] «`eIniFinVolume`».

```{math}
\frac{i'^p_{\omega,0,e'}}{I^p_{\omega e'}} = \frac{i'^p_{\omega,N,e'}}{I^p_{\omega e'}} \quad \forall p \omega e', e' \in CR
```

Hydro outflows (only for load levels that are multiples of 1, 24, 168, 672, and 8736 h, depending on the reservoir outflow cycle, represented as
{math}`n|\rho_{e'}`) must be satisfied \[m{sup}`3`/s\] «`eHydroOutflows`»

```{math}
\sum_{n' = n-\rho_e'}^n (ho^p_{\omega n'e'} - HO^p_{\omega n'e'}) DUR^p_{\omega n'} = 0 \quad \forall p \omega ne', n|\rho_e'
```

**Electricity network operation**

Logical relation between transmission investment and switching {0,1} «`eLineStateCand`»

```{math}
swt^p_{\omega nijc} \leq ict^p_{ijc} \quad \forall p \omega nijc, ijc \in CL
```

Logical relation between switching state, switch-on, and switch-off status of a line [p.u.] «`eSWOnOff`»

```{math}
swt^p_{\omega nijc} - swt^p_{\omega,n-1,ijc} = son^p_{\omega nijc} - sof^p_{\omega nijc} \quad \forall p \omega nijc
```

The initial status of the lines is predefined as switched on.

Minimum switch-on and switch-off state of a line [h] «`eMinSwOnState`» «`eMinSwOffState`»

```{math}
\sum_{n'=n-SON_{ijc}}^n son^p_{\omega n'ijc} \leq     swt^p_{\omega nijc} \quad \forall p \omega nijc
```

```{math}
\sum_{n'=n-SOF_{ijc}}^n sof^p_{\omega n'ijc} \leq 1 - swt^p_{\omega nijc} \quad \forall p \omega nijc
```

Power flow limit in transmission lines [p.u.] «`eNetCapacity1`» «`eNetCapacity2`»

```{math}
- swt^p_{\omega nijc} \leq \frac{f^p_{\omega nijc}}{\overline{F}^p_{\omega nijc}} \leq swt^p_{\omega nijc} \quad \forall p \omega nijc
```

DC optimal power flow for existing and non-switchable, and candidate and switchable AC-type lines (Kirchhoff's second law) [rad] «`eKirchhoff2ndLaw1`»
«`eKirchhoff2ndLaw2`»

```{math}
\frac{f^p_{\omega nijc}}{\overline{F}'_{ijc}} - (\theta^p_{\omega ni} - \theta^p_{\omega nj})\frac{S_B}{X_{ijc}\overline{F}'_{ijc}} = 0 \quad \forall p \omega nijc, ijc \in EL
```

```{math}
-1+swt^p_{\omega nijc} \leq \frac{f^p_{\omega nijc}}{\overline{F}'_{ijc}} - (\theta^p_{\omega ni} - \theta^p_{\omega nj})\frac{S_B}{X_{ijc}\overline{F}'_{ijc}} \leq 1-swt^p_{\omega nijc} \quad \forall p \omega nijc, ijc \in CL
```

Half ohmic losses are linearly approximated as a function of the power flow [GW] «`eLineLosses1`» «`eLineLosses2`»

```{math}
l^p_{\omega nijc} \geq - \frac{L_{ijc}}{2} f^p_{\omega nijc}, \quad l^p_{\omega nijc} \geq \frac{L_{ijc}}{2} f^p_{\omega nijc} \quad \forall p \omega nijc
```

**Cycle formulation** of Kirchhoff's second law, activated with the `IndCycleFlow` option set to 1 in the `oT_Data_Option.csv` file. It replaces
«`eKirchhoff2ndLaw1`» and «`eKirchhoff2ndLaw2`», and gives the same solution whenever the angle bound does not bind in the nodal formulation. It follows the cycle formulations of the DC optimal power flow and of
transmission expansion planning:

- J. Hörsch, H. Ronellenfitsch, D. Witthaut, T. Brown "Linear optimal power flow using cycle flows" Electric Power Systems Research 158, 126-135, May
  2018. [10.1016/j.epsr.2017.12.034](https://doi.org/10.1016/j.epsr.2017.12.034)
- F. Neumann, T. Brown "Transmission expansion planning using cycle flows" Proceedings of the Eleventh ACM International Conference on Future Energy
  Systems (e-Energy), 253-263, June 2020. [10.1145/3396851.3397688](https://doi.org/10.1145/3396851.3397688)

and the cycle constraints for the AC power flow formulation in

- E.F. Álvarez, J.C. López, L. Olmos, A. Ramos "An Optimal Expansion Planning of Power Systems Considering Cycle-Based AC Optimal Power Flow" Sustainable
  Energy, Grids and Networks, May 2024. [10.1016/j.segan.2024.101413](https://doi.org/10.1016/j.segan.2024.101413)

The AC lines always in service (existing, not switchable, with capacity at every load level) form a spanning forest {math}`T`, one tree per part of the
network they connect. The root of the tree holding the reference node is the reference node. Only the root angles are variables, within the angle bound
{math}`\overline{\theta}`. The angle of every other node is the angle of its root plus the angle differences along its tree path, and is computed after
the solve

```{math}
\theta^p_{\omega ni} = \theta^p_{\omega n r(i)} - \sum_{jkc \in P_i} \pm f^p_{\omega njkc} \frac{X_{jkc}}{S_B} \quad \forall p \omega ni
```

Every AC line outside the forest closes one cycle with the two tree paths from its ends. For an existing line always in service the angle across the cycle is zero [rad] «`eCycleKirchhoff2ndLawExs`»

```{math}
\Delta^p_{\omega nijc} = \theta^p_{\omega n r(i)} - \theta^p_{\omega n r(j)} - \sum_{klc' \in P_i} \pm f^p_{\omega nklc'} \frac{X_{klc'}}{S_B} + \sum_{klc' \in P_j} \pm f^p_{\omega nklc'} \frac{X_{klc'}}{S_B} - f^p_{\omega nijc} \frac{X_{ijc}}{S_B} = 0 \quad \forall p \omega nijc, ijc \in EL, ijc \notin T
```

The lines shared by the two paths cancel. For a candidate or switchable line the constraint is disjunctive [rad] «`eCycleKirchhoff2ndLawCnd1`»
«`eCycleKirchhoff2ndLawCnd2`»

```{math}
-1+swt^p_{\omega nijc} \leq \frac{\Delta^p_{\omega nijc}}{\overline{\theta}'_{ijc}} \leq 1-swt^p_{\omega nijc} \quad \forall p \omega nijc, ijc \in CL
```

and an existing line with no capacity at some load levels keeps the equality at the other load levels. Each candidate line closes its own cycle, so the
formulation is exact for any set of lines built, including a line that joins two trees, whose root angles are variables. {math}`\overline{\theta}'_{ijc}`
is the angle the line's capacity allows, plus the angle the capacities along the two tree paths allow, plus twice the angle bound when the line joins
two trees. With a variable TTC, the capacities are the largest over the load levels.

The angle bound {math}`\overline{\theta}` is not applied to the nodes other than the roots. It limits each node's angle measured from the reference
node, so in the nodal formulation where it binds depends on which node is the reference. When it does not bind, both formulations give the same
solution. When it binds, the cycle formulation gives the lower cost, and the warning on the angle bound marks the nodes where the nodal formulation would
be clipped.

The disjunctive constraints are only correct with binary AC investment and commitment decisions, so this formulation must be used only with binary AC
investment decisions.

**AC optimal power flow**. Replaces the DC branch flow equation when `IndACPowerFlow` is different from 0. The value
selects the formulation: 1 branch flow, 2 bus injection in {math}`W` space, 3 bus injection in rectangular coordinates.


```{image} ../img/ac_branch_model.png
:alt: Single-line diagram of one AC branch. Two busbars carry the squared voltage magnitude and the angle; between them a tap changer, the series resistance and reactance, and half the charging susceptance to ground at each end. Sending and receiving flows are marked at their own ends.
:width: 60%
:align: center
```

Reactive power balance [Gvar] «`eBalanceReact`»

```{math}
\sum_{g \in i} qg^p_{\omega ng} + \sum_{s \in i} qs^p_{\omega ns} + w^p_{\omega ni} S_B \sum_{ijc \in i} \frac{BC_{ijc}}{2} + qns^{+p}_{\omega ni} - qns^{-p}_{\omega ni} - \sum_{ijc} q^p_{\omega nijc} + \sum_{jic} q'^p_{\omega njic} = QD^p_{\omega ni} \quad \forall p \omega ni
```

{math}`qns^{+}` is reactive power not supplied and {math}`qns^{-}` reactive power not absorbed. The charging of a
switchable or candidate line enters at {math}`V^{nom}` rather than at {math}`w^p_{\omega ni}`, which is the one
approximation in this balance: the exact term multiplies the voltage by the commitment decision.

Voltage drop along a line in service [p.u.] «`eVoltageDropUp`» «`eVoltageDropLo`»

```{math}
w^p_{\omega nj} = T^2_{ijc} w^p_{\omega ni} - \frac{2 (R_{ijc} f^p_{\omega nijc} + X_{ijc} q^p_{\omega nijc})}{S_B} + Z^2_{ijc} cu^p_{\omega nijc} \quad \forall p \omega nijc
```

Definition of the line current [p.u.] «`eCurrentSOC`»

```{math}
(f^p_{\omega nijc})^2 + (q^p_{\omega nijc})^2 \leq w^p_{\omega ni} T^2_{ijc} cu^p_{\omega nijc} S_B^2 \quad \forall p \omega nijc
```

This is the only relaxed constraint of the formulation. As an equality it is the exact definition; as written it is a rotated
second-order cone and the model is convex. `IndACModelType` selects the cone (0), a piecewise-linear staircase that
keeps the problem a MILP (1), or the equality, which needs a non-linear solver (2).

Thermal limit, released out of service [p.u.] «`eCurrentLimit`»

```{math}
cu^p_{\omega nijc} \leq \left( \frac{\overline{S}_{ijc}}{S_B \underline{V}_i T_{ijc}} \right)^2 swt^p_{\omega nijc} \quad \forall p \omega nijc
```

The limit is on the current, so the apparent power admitted is {math}`\frac{\overline{S}_{ijc} \overline{V}_i}{\underline{V}_i}`.

Ohmic losses [GW] «`eLineLossesAC`»

```{math}
2 \, l^p_{\omega nijc} = f^p_{\omega nijc} + f'^p_{\omega nijc} \quad \forall p \omega nijc
```

Angle recovered from the flows [p.u.] «`eAngleEnvM`» «`eAngleEnvMSum`» «`eAngleEnvUp`» «`eAngleEnvLo`»

```{math}
|V_i| |V_j| \sin(\theta^p_{\omega ni} - \theta^p_{\omega nj}) = \frac{X_{ijc} f^p_{\omega nijc} - R_{ijc} q^p_{\omega nijc}}{S_B} \quad \forall p \omega nijc
```

The product of the two voltage magnitudes is not a variable of this formulation, so the relation is imposed as an
envelope over the voltage band rather than as an equality.

Angle difference band [rad] «`eAngleBandUp`» «`eAngleBandLo`»

```{math}
\underline{\theta}_{ijc} \leq \theta^p_{\omega ni} - \theta^p_{\omega nj} \leq \overline{\theta}_{ijc} \quad \forall p \omega nijc
```

**Bus injection formulations**. The voltage products {math}`W_{ij}=V_i V_j^*` replace the current. With
`IndACPowerFlow` = 2 their parts are variables; with 3 they are formed from {math}`vr` and {math}`vm` and the model is
the exact non-convex problem.

Line flows [GW, Gvar] «`eBIMFlowP`» «`eBIMFlowQ`» «`eBIMFlowPBck`» «`eBIMFlowQBck`»

```{math}
f^p_{\omega nijc} = S_B \left[ G_{ijc} T^2_{ijc} w^p_{\omega ni} - T_{ijc} (G_{ijc} wr^p_{\omega nijc} + B_{ijc} wm^p_{\omega nijc}) \right] \quad \forall p \omega nijc
```

```{math}
q^p_{\omega nijc} = S_B \left[ -B_{ijc} T^2_{ijc} w^p_{\omega ni} - T_{ijc} (G_{ijc} wm^p_{\omega nijc} - B_{ijc} wr^p_{\omega nijc}) \right] \quad \forall p \omega nijc
```

These are the series flows; the charging is added by the reactive balance, and including it here as well would count it
twice.

Second-order cone relaxation of the rank-one condition «`eBIMCone`»

```{math}
(wr^p_{\omega nijc})^2 + (wm^p_{\omega nijc})^2 \leq w^p_{\omega ni} w^p_{\omega nj} \quad \forall p \omega nijc
```

Apparent power limit, gated on service [GVA] «`eBIMSLimit`»

```{math}
(f^p_{\omega nijc})^2 + (q^p_{\omega nijc})^2 \leq \left( \frac{\overline{S}_{ijc}}{\underline{V}_i T_{ijc}} \right)^2 w^p_{\omega ni} \, swt^p_{\omega nijc} \quad \forall p \omega nijc
```

Angle difference band [p.u.] «`eBIMAngleUp`» «`eBIMAngleLo`», linear because {math}`\arg(W_{ij}) = wm/wr`

```{math}
\tan(\underline{\theta}_{ijc}) \, wr^p_{\omega nijc} \leq wm^p_{\omega nijc} \leq \tan(\overline{\theta}_{ijc}) \, wr^p_{\omega nijc} \quad \forall p \omega nijc
```

Squared voltage magnitude, rectangular formulation only «`eVoltageSquare`»

```{math}
w^p_{\omega ni} = (vr^p_{\omega ni})^2 + (vm^p_{\omega ni})^2 \quad \forall p \omega ni
```

Loop condition, {math}`W` space only, switched on with `IndACCycle` «`eBIMTangent`»

```{math}
wm^p_{\omega nijc} = \tan(\theta^p_{\omega ni} - \theta^p_{\omega nj}) \, wr^p_{\omega nijc} \quad \forall p \omega nijc
```

Nothing in {math}`W` space ties the angle around a loop, so a solution can carry flows that no set of bus angles
reproduces. Tying it to a node potential removes that. The tangent is non-convex and needs a non-linear solver.

Reactive power capability of a generator [Gvar] «`eReactiveCapabilityUp`» «`eReactiveCapabilityLo`» «`eReactiveIdle`»

```{math}
- \tan(\arccos(PF^{ind})) \, gp^p_{\omega ng} \leq qg^p_{\omega ng} \leq \tan(\arccos(PF^{cap})) \, gp^p_{\omega ng} \quad \forall p \omega ng
```

A synchronous condenser is the exception: it has no active capability and is limited by its own reactive bounds.

Reactive power of a shunt device wired in [Gvar] «`eShuntQExisting`»

```{math}
qs^p_{\omega ns} = BS_s \, w^p_{\omega ni} \, S_B \quad \forall p \omega ns, s \in i
```

The injection follows the square of the voltage, so a bank delivers about 10% more than its nameplate at
{math}`\overline{V}_i`. A device with a conductance also draws {math}`-GS_s w^p_{\omega ni} S_B` of active power.

A switchable or candidate device is the same relation under a disjunction [Gvar] «`eShuntQCandUp`» «`eShuntQCandLo`»
«`eShuntQOffUp`» «`eShuntQOffLo`»

```{math}
| qs^p_{\omega ns} - BS_s w^p_{\omega ni} S_B | \leq M_s (1 - x), \qquad | qs^p_{\omega ns} | \leq M_s \, x \quad \forall p \omega ns
```

with {math}`M_s = |BS_s| \overline{V}_i^2 S_B` and {math}`x` the state that applies: {math}`us^p_{\omega ns}` for a
switchable device, {math}`ics_s` for a candidate one. A device that is both may close only once built,
{math}`us^p_{\omega ns} \leq ics_s` «`eShuntSwitchInvest`». A bank of {math}`N` identical units is expanded into
{math}`N` devices whose states are chained, so the count in service is its position «`eShuntStepOrder`»
«`eShuntBuildOrder`»

```{math}
us^p_{\omega n s_{k+1}} \leq us^p_{\omega n s_k} \quad \forall p \omega n k
```

**HVDC converters**. Switched on with `IndACConverter`, which selects the model: 1 line-commutated, 2 voltage-source.
Each terminal of a DC link then exchanges reactive power with the AC node it sits on, and that term enters the reactive
balance above. {math}`PF^{conv}` is the converter power factor and {math}`T^{conv} = \tan(\arccos(PF^{conv}))`.


```{image} ../img/ac_hvdc_converter.png
:alt: Single-line diagram of an HVDC link under both converter models. The line-commutated case draws reactive power at both terminals; the voltage-source case supplies or absorbs it independently at each. Station losses are marked at both terminals.
:width: 60%
:align: center
```

A line-commutated converter draws reactive power at BOTH terminals, in proportion to the active power it carries
«`eDCFlowSplit`» «`eDCFlowDirPos`» «`eDCFlowDirNeg`»

```{math}
f^p_{\omega nijc} = f^{+p}_{\omega nijc} - f^{-p}_{\omega nijc}, \qquad f^{+p}_{\omega nijc} \leq \overline{F}_{ijc} \, y^p_{\omega nijc}, \qquad f^{-p}_{\omega nijc} \leq \overline{F}_{ijc} (1 - y^p_{\omega nijc}) \quad \forall p \omega nijc
```

with the reactive draw at each terminal equal to {math}`T^{conv} (f^{+} + f^{-})`. The flow is split into its positive
and negative parts because the draw follows the magnitude of the active power, not its sign; {math}`y` is a binary that
keeps only one part non-zero.

A voltage-source converter supplies or absorbs reactive power within its rating, independently at each terminal, and is
released only while the link is in service «`eQConvFrwOffUp`» «`eQConvFrwOffLo`» «`eQConvBckOffUp`» «`eQConvBckOffLo`»

```{math}
- T^{conv} \overline{F}_{ijc} \, uc^p_{\omega nijc} \leq qc^p_{\omega nijc} \leq T^{conv} \overline{F}_{ijc} \, uc^p_{\omega nijc} \quad \forall p \omega nijc
```

The station rating bounds the apparent power at each terminal «`eConvSLimit`»

```{math}
(f^p_{\omega nijc})^2 + (qc^p_{\omega nijc})^2 \leq \overline{F}_{ijc}^2 \quad \forall p \omega nijc
```

It is imposed as a ring of tangent lines rather than as the disc itself, so that the piecewise variant of
`IndACModelType` remains a mixed-integer linear problem. The bound is therefore loose by
{math}`1/\cos(\pi/n)` for {math}`n` lines, which is 3.5% at the twelve used. For a line-commutated converter the
reactive power is a fixed ratio of the active power, so the same limit reduces to
{math}`|f^p_{\omega nijc}| \leq \overline{F}_{ijc} PF^{conv}` and is exact.


```{image} ../img/ac_converter_capability.png
:alt: Capability chart of one converter terminal. The disc of radius equal to the rating is approximated from outside by twelve tangent lines, and a line-commutated station moves along a straight locus through the origin.
:width: 60%
:align: center
```

Each terminal also carries a station loss, set by `ConverterNoLoadLoss` {math}`(L^{nl})` and `ConverterMarginalLoss`
{math}`(L^{mg})`. The no-load part is drawn while the link is in service and the marginal part on the power the station
carries, so a link is charged twice, once at each end. Both default to zero, and the terms enter the active power
balance of the terminal node

```{math}
L^{nl} \overline{F}_{ijc} \, swt^p_{\omega nijc} + L^{mg} \left( f^{+,p}_{\omega nijc} + f^{-,p}_{\omega nijc} \right)
```

where {math}`f^{+}` and {math}`f^{-}` are the two non-negative halves of the link flow, so that their sum is
{math}`|f|`. The split is made exact by the same direction binary the line-commutated model uses, and switching a loss
on brings that binary in even under the voltage-source model: without it the model could inflate both halves and
discard surplus energy into a loss that does not exist.

**Flow-based market coupling**. Switched on with `IndPTDF`, as an alternative to the DC branch flow equation. It cannot
be combined with the AC formulations, which already determine the flows.

Net position of a node [GW] «`eNetPosition`» and the line flow it implies [GW] «`eFlowBasedCalcu1`» «`eFlowBasedCalcu2`»

```{math}
np^p_{\omega ni} = \sum_{g \in i} gp^p_{\omega ng} - \sum_{e \in i} gc^p_{\omega ne} + ens^p_{\omega ni} - D^p_{\omega ni}, \qquad f^p_{\omega nijc} = \sum_{k} PTDF_{ijc,k} \, np^p_{\omega nk} \quad \forall p \omega nijc
```

With `IndPTDF` = 1 the factors are read from the case; with 2 they are computed as {math}`PTDF = B_f B^{-1}`, with
{math}`B` built on {math}`1/X_{ijc}`, the reference node removed and the DC links left out. The computed factors are
refused when the case has candidate or switchable AC lines, because they belong to one topology. The representation is
lossless.

**Hydrogen network operation**

Balance at each node of hydrogen produced by electrolyzers and by sources that consume no electricity, against the hydrogen taken by the heaters and by the
hydrogen-fired generators that burn it, the net change in hydrogen storage, and demand [tH2/h] «`eBalanceH2`». A transport model is used to model the hydrogen
network. The balance is skipped at a node carrying none of these, so a node outside the hydrogen system adds no row. Every term is a rate, as in the electric
balance, so the duration of the load level appears nowhere in it.

```{math}
\sum_{e \in i} \frac{gc^p_{\omega ne}}{PF'_e} - \sum_{g \in i} PF'''_e gh^p_{\omega ng} + hns^p_{\omega ni} - hex^p_{\omega ni} = DH^p_{\omega ni} + \sum_{jc} fh^p_{\omega nijc} - \sum_{jc} fh^p_{\omega njic} \quad \forall p \omega ni
```

Inventory of a hydrogen store over its storage cycle, carrying forward what was injected less what was withdrawn, each multiplied by the duration of its load
level [tH2] «`eH2Inventory`». Without it the balance clears within the hour and the electrolyzer-store-turbine chain reduces to an instantaneous converter.

A hydrogen store ends the horizon at the level it started from [tH2] «`eH2IniFinInventory`», as candidate storage does on the electricity side. Without it
the model can drain a full store and never refill it, which is hydrogen for nothing.

Hydrogen flow limit in a candidate pipeline [p.u.] «`eH2PipeCapacity1`» «`eH2PipeCapacity2`». A candidate carries flow in proportion to the capacity bought for
it, and none at all until it is bought. Existing pipelines are bounded by their rating instead.

```{math}
- ich^p_{ijc} \leq \frac{fh^p_{\omega nijc}}{\overline{FH}_{ijc}} \leq ich^p_{ijc} \quad \forall p \omega nijc, ijc \in CH
```


**Heat network operation**

Energy conversion from any energy type to heating [p.u.] «`eEnergy2Heat`»

```{math}
gh_{ne} = \frac{DUR^p_{\omega n}}{PF''_e} gc_{ne} \quad \forall ne
```

Balance of heat generation produced by CHPs and fuel heaters, and demand at each node [GW] «`eBalanceHeat`». A transport model is used to model the heat
network.

```{math}
\sum_{g \in i} gh^p_{\omega ng} + htns^p_{\omega ni} = DUR^p_{\omega n} DHt^p_{\omega ni} + \sum_{jc} fp^p_{\omega nijc} - \sum_{jc} fp^p_{\omega njic} \quad \forall p \omega ni
```

Heat flow limit in a candidate pipe [p.u.] «`eHeatPipeCapacity1`» «`eHeatPipeCapacity2`», the same form the hydrogen network takes.

```{math}
- icp^p_{ijc} \leq \frac{fp^p_{\omega nijc}}{\overline{FP}_{ijc}} \leq icp^p_{ijc} \quad \forall p \omega nijc, ijc \in CP
```

**Flow-based market coupling method**

It is based on the flow-based approach presented in:

- Huang D. "[Dynamic PTDF Implementation in the Market Model](https://repository.tudelft.nl/file/File_a8993444-6599-4912-b6bb-92c459d7b80d)" TU Delft, Delft
  University of Technology. Sep 2011.

The approach is based on the following equations [GW] [p.u.] «`eNetPosition`», «`eFlowBasedCalcu1`», and «`eFlowBasedCalcu2`»:

```{math}
f^p_{\omega nijc} = \sum_{i'} PTDF_{nijci'} (\sum_{g \in i'} gp^p_{\omega ng} - \sum_{e \in i'} gc^p_{\omega ne} + ens^p_{\omega ni'} - D^p_{\omega ni'})  \quad \forall p \omega n, ijc \in EL
```

```{math}
-1+ict_{ijc'} \leq f^p_{\omega nijc} - \sum_{i'} PTDF_{nijci'} (\sum_{g \in i'} gp^p_{\omega ng} - \sum_{e \in i'} gc^p_{\omega ne} + ens^p_{\omega ni'} - D^p_{\omega ni'}) \leq 1-ict_{ijc'} \quad \forall p \omega nijcc', i', ijc \in EL, ijc' \in CL
```

**Bounds on generation and ESS variables** [GW]

```{math}
0 \leq gp^p_{\omega ng}  \leq \overline{GP}^p_{\omega ng}                                   \quad \forall p \omega ng
```

```{math}
0 \leq go^p_{\omega ne}  \leq \max(\overline{GP}^p_{\omega ne},\overline{GC}^p_{\omega ne}) \quad \forall p \omega ne
```

```{math}
0 \leq gc^p_{\omega ne}  \leq \overline{GC}^p_{\omega ne}                                   \quad \forall p \omega ne
```

```{math}
\underline{GH}^p_{\omega ng} \leq gh^p_{\omega ng} \leq \overline{GH}^p_{\omega ng}         \quad \forall p \omega ng
```

```{math}
0 \leq ur^p_{\omega ng}  \leq \overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}    \quad \forall p \omega ng
```

```{math}
0 \leq ur'^p_{\omega ne} \leq \overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}    \quad \forall p \omega ne
```

```{math}
0 \leq dr^p_{\omega ng}  \leq \overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}    \quad \forall p \omega ng
```

```{math}
0 \leq dr'^p_{\omega ne} \leq \overline{GC}^p_{\omega ne} - \underline{GC}^p_{\omega ne}    \quad \forall p \omega ne
```

```{math}
0 \leq  p^p_{\omega ng}  \leq \overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}    \quad \forall p \omega ng
```

```{math}
0 \leq  c^p_{\omega ne}  \leq \overline{GC}^p_{\omega ne}                                   \quad \forall p \omega ne
```

```{math}
0 \leq urr^p_{\omega ng} \leq \min(\overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}, RU_g)  \quad \forall p \omega ng
```

```{math}
0 \leq drr^p_{\omega ng} \leq \min(\overline{GP}^p_{\omega ng} - \underline{GP}^p_{\omega ng}, RD_g)  \quad \forall p \omega ng
```

```{math}
\underline{I}^p_{\omega ne} \leq  i^p_{\omega ne}  \leq \overline{I}^p_{\omega ne}          \quad \forall p \omega ne
```

```{math}
0 \leq  s^p_{\omega ne}                                                                     \quad \forall p \omega ne
```

```{math}
0 \leq ens^p_{\omega ni} \leq D^p_{\omega ni}                                               \quad \forall p \omega ni
```

**Bounds on reservoir variables** \[m{sup}`3`/s, hm{sup}`3`\]

```{math}
0 \leq ho^p_{\omega ne'} \leq \sum_{h \in dw(e')} \overline{GP}^p_{\omega nh} / PF_h   \quad \forall p \omega ne'
```

```{math}
\underline{I'}^p_{\omega ne'} \leq i'^p_{\omega ne'} \leq \overline{I'}^p_{\omega ne'} \quad \forall p \omega ne'
```

```{math}
0 \leq s'^p_{\omega ne'}                                                               \quad \forall p \omega ne'
```

**Bounds on electricity network variables** [GW]

```{math}
0 \leq l^p_{\omega nijc} \leq \frac{L_{ijc}}{2} \overline{F}^p_{\omega nijc}  \quad \forall p \omega nijc
```

```{math}
- \overline{F}^p_{\omega nijc} \leq f^p_{\omega nijc} \leq \overline{F}^p_{\omega nijc} \quad \forall p \omega nijc, ijc \in EL
```

Voltage angle of the reference node fixed to 0 for each scenario, period, and load level [rad]

```{math}
\theta^p_{\omega n,node_{ref}} = 0
```

**Bounds on hydrogen network variables** [tH2/h]

```{math}
- \overline{FH}_{ijc} \leq fh^p_{\omega nijc} \leq \overline{FH}_{ijc} \quad \forall p \omega nijc, ijc \in EH
```

**Bounds on heat network variables** [GW]

```{math}
- \overline{FP}_{ijc} \leq fp^p_{\omega nijc} \leq \overline{FP}_{ijc} \quad \forall p \omega nijc, ijc \in EP
```
