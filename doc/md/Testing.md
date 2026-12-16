---
openTEPES documentation master file, created by Andres Ramos
---

# Testing

The test suite in `tests` contains about 430 tests for [pytest](https://docs.pytest.org). About 130 build and solve a model;
the rest check input reading, options and helper functions.

## Test Execution

From the root of the repository:

```bash
pip install "pytest<9.2" pytest-xdist pytest-timeout
OTEPES_THREADS=1 pytest -n logical --dist loadgroup tests/
```

- `-n logical` starts one worker per virtual CPU.
- `OTEPES_THREADS=1` limits each solver to one thread. Otherwise the workers compete for the cores, and HiGHS may return
  an alternative optimum: the same cost with a different dispatch.
- `--dist loadgroup` keeps the tests that share a solved model on one worker, so the model is solved once.
- pytest 9.2 ignores the test groups of pytest-xdist 3.8; the bound can be removed once pytest-xdist releases its fix
  ([pytest-xdist#1407](https://github.com/pytest-dev/pytest-xdist/issues/1407)).

| Marker  | Selects the tests that                                                     | Example                                  |
| ------- | -------------------------------------------------------------------------- | ---------------------------------------- |
| `solve` | build and solve a model                                                    | `pytest -m "not solve" tests/`           |
| `large` | solve 9n7y, NG2030, RTS-GMLC or RTS-GMLC_Oper, the four largest cases      | `pytest -m "solve and not large" tests/` |

With eight workers on a ten-core laptop, the suite takes about 2 min.

## Solvers

The tests solve with HiGHS. The package `highspy-extras` adds HiPO, the interior-point method **openTEPES** uses by
default:

```bash
pip install "highspy==1.16.0" "highspy-extras==1.16.0"
```

`OTEPES_HIGHS_SOLVER=choose` lets HiGHS select the method instead. When HiPO returns no solution, or one of model status
Unknown, **openTEPES** solves the stage again in that way; a stage stopped by a time, iteration or solution limit is not
solved again.

Tests that need another solver are skipped when it is absent:

- ipopt ([conda-forge](https://anaconda.org/conda-forge/ipopt)): the second-order cone, the exact non-linear model and
  the AC restoration pass. These tests are all in `test_ac_input.py` and `test_ac_hvdc_and_setpoints.py`.
- Gurobi: a few comparisons between solvers.

## Test Cases

Most tests solve a distributed case over its first week: 168 hours, with a stage weight of 52. The annual RES energy
requirement and the annual CO2 cap are removed, since a yearly limit imposed on one week makes the result depend on the
week chosen. `week_of_case` in `tests/case_week.py` writes the case to a temporary folder, so an interrupted test leaves
the distributed case unchanged.

`test_run.py` compares the total system cost of each distributed case with a stored value. For eight cases it also
compares the energy not served, the CO2 emissions and the energy by technology, so a change of dispatch at equal cost is
detected. The AC tests solve the IEEE 118-bus case of [pglib-opf](https://github.com/power-grid-lib/pglib-opf) against
its published optimum.

## Continuous Integration

The workflow `.github/workflows/ci.yml` runs on every pull request and every push to master.

| Job                          | Runners                                      | Tests                                                |
| ---------------------------- | -------------------------------------------- | ---------------------------------------------------- |
| lint (flake8)                | Linux                                        | syntax errors                                        |
| docs (sphinx build)          | Linux                                        | this documentation, warnings as errors               |
| fast (unit)                  | Linux, Python 3.11 to 3.13; Windows, 3.11 and 3.13 | `not solve`                                    |
| solve (full model suite)     | Windows; macOS on a push to master           | `solve and not large`; on macOS, `not large`         |
| solve (AC tests, with ipopt) | Linux                                        | `solve`, in the two AC test files                    |
| pandas 2 floor               | Linux, pandas 2                              | all                                                  |

On Windows, `OTEPES_HIGHS_SOLVER=choose` is set, because HiPO in highspy 1.16.0 occasionally crashes the Python process
there. The workflow `colab-compatibility.yml` installs **openTEPES** as Google Colab does and runs `test_run.py`.

A run takes 6 to 9 min, usually set by the Windows solve job, whose time depends mainly on the speed of the runner.

## Guidelines for New Tests

- Mark a test that solves a model with `@pytest.mark.solve`, and a test of a case as large as RTS-GMLC with
  `@pytest.mark.large`.
- Take a one-week case from `week_of_case`.
- Solve a model shared by several tests once, in a module fixture, and mark the module with
  `pytestmark = pytest.mark.xdist_group("<name>")`, as in `test_cycle_flow.py`.
- Place a test that needs ipopt in one of the two AC test files, or add its file to the ipopt job.
