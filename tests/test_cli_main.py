"""The command line, ``openTEPES_Main``.

``main()`` turns the flags into the arguments of ``openTEPES_run``, into settings outside the case files, and into the
time log. Most tests here replace ``openTEPES_run`` with a stand-in that records its arguments, so they need no solver;
the last one solves the first week of ``9n`` through ``main()``.
"""
import os

import pytest

import openTEPES.openTEPES_Main as cli
from case_week import week_of_case
from openTEPES.openTEPES import DEFAULT_GZIP_PATTERNS, OUTPUT_CATEGORIES

SETTINGS = ("OTEPES_THREADS", "OTEPES_CROSSOVER", "OTEPES_MAX_THETA", "OTEPES_ZERO_ENS", "OTEPES_WARM_RESOLVE",
            "OTEPES_WARM_RESOLVE_CAP", "OTEPES_WARM_RESOLVE_SIMPLEX")
# every argument main() would otherwise ask for at the prompt
ANSWERED = ["--solver", "highs", "--result", "No", "--log", "No"]


@pytest.fixture(autouse=True)
def settings():
    """Put back the settings main() writes as they were before the test. monkeypatch.delenv cannot do it: a variable
    absent when it is called is not removed again when the test ends. They are not removed before the test, because CI
    sets OTEPES_THREADS to 1, and HiGHS refuses another thread count in a process that has already solved with one."""
    saved = {name: os.environ.get(name) for name in SETTINGS}
    yield
    for name, value in saved.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Call main() with the given flags and return the arguments it passed to openTEPES_run."""
    (tmp_path / "9n").mkdir()

    def call(*flags, answers=()):
        seen = {}

        def fake_run(DirName, CaseName, SolverName, pIndOutputResults, pIndLogConsole, **kwargs):
            seen.update(DirName=DirName, CaseName=CaseName, SolverName=SolverName, pIndOutputResults=pIndOutputResults,
                        pIndLogConsole=pIndLogConsole, **kwargs)
            return "model"

        prompts = iter(answers)
        monkeypatch.setattr(cli, "openTEPES_run", fake_run)
        monkeypatch.setattr("builtins.input", lambda prompt: next(prompts))
        monkeypatch.setattr("sys.argv", ["openTEPES_Main", *flags])
        assert cli.main() == "model"
        return seen

    return call


def test_the_flags_reach_openTEPES_run(run, tmp_path):
    seen = run("--dir", str(tmp_path), "--case", "9n", "--solver", " HiGHS ", "--result", "Yes", "--log", "No",
               "--output-format", "both", "--save-solution", "--from-solution", "sol.parquet")
    assert (seen["DirName"], seen["CaseName"], seen["SolverName"]) == (str(tmp_path), "9n", "highs")
    assert (seen["pIndOutputResults"], seen["pIndLogConsole"]) == ("Yes", "No")
    assert (seen["output_format"], seen["save_solution"], seen["from_solution"]) == ("both", True, "sol.parquet")
    assert seen["output_spec"] is None and seen["gzip_patterns"] is None and seen["option_overrides"] is None


def test_an_empty_answer_at_each_prompt_takes_the_default(run, monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "DIR", str(tmp_path))     # so that the time log is not written into the shipped case
    seen = run(answers=[""] * 5)
    assert (seen["DirName"], seen["CaseName"], seen["SolverName"]) == (cli.DIR, cli.CASE, cli.SOLVER)
    assert (seen["pIndOutputResults"], seen["pIndLogConsole"]) == (cli.RESULT, cli.LOG)


def test_a_case_missing_from_a_cases_folder_is_looked_for_in_its_parent(run, tmp_path):
    (tmp_path / "cases").mkdir()
    seen = run("--dir", str(tmp_path / "cases"), "--case", "9n", *ANSWERED)
    assert seen["DirName"] == str(tmp_path)


def test_results_expands_aliases_and_no_plots_wins(run, tmp_path):
    seen = run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--results", "Cost, investment,plots", "--no-plots")
    assert set(seen["output_spec"]) == set(OUTPUT_CATEGORIES)
    assert {c for c, on in seen["output_spec"].items() if on} == {"cost", "investment"}

    seen = run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--results", "min")
    assert any(seen["output_spec"].values())


def test_an_unknown_results_category_stops_before_the_run(run, tmp_path):
    with pytest.raises(SystemExit, match="Unknown --results categories"):
        run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--results", "cost,prices")


def test_gzip_patterns_default_and_given(run, tmp_path):
    assert run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--gzip-large-csvs")["gzip_patterns"] == DEFAULT_GZIP_PATTERNS
    seen = run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--gzip-large-csvs", "--gzip-patterns", "Generation, Network,")
    assert seen["gzip_patterns"] == ("Generation", "Network")
    # the patterns alone do nothing
    assert run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--gzip-patterns", "Generation")["gzip_patterns"] is None


def test_options_are_split_on_commas_and_repeatable(run, tmp_path):
    seen = run("--dir", str(tmp_path), "--case", "9n", *ANSWERED,
               "--option", "IndSectorDecomposition=1, IndCompleteProblem = 0", "--option", "Note=a=b")
    assert seen["option_overrides"] == {"IndSectorDecomposition": "1", "IndCompleteProblem": "0", "Note": "a=b"}


def test_an_option_without_a_value_stops_before_the_run(run, tmp_path):
    with pytest.raises(SystemExit, match="Key=Value"):
        run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--option", "IndSectorDecomposition")


def test_solver_flags_become_settings_outside_the_case(run, tmp_path):
    run("--dir", str(tmp_path), "--case", "9n", *ANSWERED, "--threads", "4", "--crossover", "0", "--max-theta", "1.5",
        "--zero-ens", "--warm-resolve", "--warm-resolve-cap", "3", "--warm-resolve-simplex")
    assert {name: os.environ[name] for name in SETTINGS} == {
        "OTEPES_THREADS": "4", "OTEPES_CROSSOVER": "0", "OTEPES_MAX_THETA": "1.5", "OTEPES_ZERO_ENS": "1",
        "OTEPES_WARM_RESOLVE": "1", "OTEPES_WARM_RESOLVE_CAP": "3", "OTEPES_WARM_RESOLVE_SIMPLEX": "1"}


def test_without_solver_flags_no_setting_is_written(run, tmp_path):
    before = {name: os.environ.get(name) for name in SETTINGS}
    run("--dir", str(tmp_path), "--case", "9n", *ANSWERED)
    assert {name: os.environ.get(name) for name in SETTINGS} == before


@pytest.mark.parametrize("case,out,folder", [
    ("9n",        None,  "9n"),          # in the case folder
    ("9n",        "out", "out"),         # in the result folder
    ("9n.duckdb", None,  ""),            # next to the database file
])
def test_the_time_log_is_written_where_the_results_go(run, tmp_path, case, out, folder):
    flags = ["--dir", str(tmp_path), "--case", case, *ANSWERED]
    if out:
        flags += ["--out", str(tmp_path / out)]
    run(*flags)
    with open(tmp_path / folder / "openTEPES_time_9n.log") as f:
        assert f.read().startswith("Elapsed time ")


@pytest.mark.parametrize("missing", [True, False])
def test_the_time_log_is_written_without_a_cpu_frequency(run, monkeypatch, tmp_path, missing):
    # some psutil builds have no cpu_freq (a macOS runner of CI), and on some Linux machines it returns None
    if missing:
        monkeypatch.delattr(cli.psutil, "cpu_freq", raising=False)
    else:
        monkeypatch.setattr(cli.psutil, "cpu_freq", lambda: None, raising=False)
    run("--dir", str(tmp_path), "--case", "9n", *ANSWERED)
    with open(tmp_path / "9n" / "openTEPES_time_9n.log") as f:
        assert "physical cores at unknown frequency;" in f.read()


@pytest.mark.solve
def test_main_solves_a_case_and_writes_its_results(monkeypatch, tmp_path):
    week_of_case("9n", tmp_path / "case")
    monkeypatch.setattr("sys.argv", ["openTEPES_Main", "--dir", str(tmp_path / "case"), "--case", "9n", "--solver", "highs", "--result", "No",
                                     "--log", "No", "--results", "cost", "--out", str(tmp_path / "out")])
    mTEPES = cli.main()
    assert mTEPES.vTotalSCost() > 0.0
    assert os.path.exists(tmp_path / "out" / "oT_Result_CostSummary_9n.csv")
    assert os.path.exists(tmp_path / "out" / "openTEPES_time_9n.log")
