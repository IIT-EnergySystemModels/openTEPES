---
openTEPES documentation master file, created by Andres Ramos
---

```{image} /../img/Escudo.png
:alt: Coat of arms of Universidad Pontificia Comillas
:align: left
:scale: 70%
```

```{image} /../img/IIT40.png
:alt: IIT 40th anniversary logo
:align: right
:scale: 20%
```

**Open** Generation, Storage, and **T**ransmission Operation and **E**xpansion **P**lanning Model with RES and **ES**S (**openTEPES**)

"*Simplicity and Transparency in Energy Systems Planning*"

The **openTEPES** model has been developed at the [Instituto de Investigación Tecnológica (IIT)](https://www.iit.comillas.edu/index.php.en) of the [Universidad
Pontificia Comillas](https://www.comillas.edu/en/).

The **openTEPES** model is a decision support system for defining the integrated generation, storage, and transmission expansion plan (GEP+SEP+TEP) —**Capacity
Expansion Planning** (CEP) or **Integrated Resource Planning** (IRP)— of a **large-scale electric system** at the tactical level (i.e., time horizons of 5-20
years), defined as a set of **dynamic investment decisions for generation, storage, and (electricity, hydrogen, and heat) networks for multiple future years**.

It is integrated into the [open energy system modeling platform](https://openenergymodels.net/), helping model Europe's energy system, and it is in the list of
[energy models published under open-source licenses](https://wiki.openmod-initiative.org/wiki/Open_Models). It is also part of [Africa's open energy system
modeling toolbox](https://africaenergymodels.net/), which is a suite of linked, state-of-the-art open-source energy system models for Africa, and of the
[African Energy Modelling Network Open-Source Tools](https://africanenergymodellingnetwork.net/en/focus-area-3-open-source-tools-and-data).

Scripts are provided to exchange information with Integrated Assessment Models (IAMs) using their [nomenclature and data
formats](https://nomenclature-iamc.readthedocs.io/en/stable/); `Tool_openTEPES_To_IAMC.py` writes the model results in IAMC format.

It has been used by the **Ministry for the Ecological Transition and the Demographic Challenge (MITECO)** to analyze the electricity sector in the latest
Spanish [National Energy and Climate Plan (NECP) Update
2023-2030](https://www.miteco.gob.es/content/dam/miteco/es/energia/files-1/pniec-2023-2030/PNIEC_2024_240924.pdf) in September 2024.

**Reference**: A. Ramos, E. Quispe, S. Lumbreras "[OpenTEPES: Open-source Transmission and Generation Expansion
Planning](https://www.sciencedirect.com/science/article/pii/S235271102200053X/pdfft?md5=ece8d3328c853a4795eda29acd2ad140&pid=1-s2.0-S235271102200053X-main.pdf)",
SoftwareX 18, June 2022, [10.1016/j.softx.2022.101070](https://doi.org/10.1016/j.softx.2022.101070)

**openTEPES**: [summary presentation (English)](https://pascua.iit.comillas.edu/aramos/openTEPES.pdf), [présentation
(French)](https://pascua.iit.comillas.edu/aramos/openTEPES_fr.pdf), and [installation guide](https://pascua.iit.comillas.edu/aramos/openTEPES_installation.pdf)

**Authors**: [Andrés Ramos](https://pascua.iit.comillas.edu/aramos/Ramos_CV.htm), [Erik Álvarez](https://www.iit.comillas.edu/people/ealvarezq), [Francisco
Labora](https://www.iit.comillas.edu/people/flabora), [Sara Lumbreras](https://www.iit.comillas.edu/people/slumbreras). Universidad Pontificia Comillas,
Instituto de Investigación Tecnológica, Alberto Aguilera 23, 28015 Madrid, Spain

Contact: [andres.ramos@comillas.edu](mailto:andres.ramos@comillas.edu)

```{image} /../img/GitHub.png
:alt: GitHub logo
:align: left
:scale: 20%
```

[openTEPES GitHub repository](https://github.com/IIT-EnergySystemModels/openTEPES)

# Index

```{toctree}
:maxdepth: 2

Introduction.md
Characteristics.md
InputData.md
OutputResults.md
MathematicalFormulation.md
SolutionMethods.md
Sweeps.md
Testing.md
Projects.md
Papers.md
Download.md
QA.md
ContactUs.md
```
