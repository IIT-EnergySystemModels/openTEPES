"""A HiPO solve that returns no solution, or one of unknown status, is solved again with the method HiGHS chooses.

HiGHS 1.16's HiPO sometimes stops with "NaN detected" on a small LP, and Pyomo then raises
NoFeasibleSolutionError. It can also return a solution whose model status is Unknown, and Pyomo raises nothing.
These tests use a stand-in solver, so no HiGHS is needed.
"""
import pytest
from pyomo.contrib.solver.common.util import NoFeasibleSolutionError
from pyomo.environ import SolverFactory

from openTEPES.openTEPES_ProblemSolving import _solve_without_duals_if_unavailable


class _Solver:
    """Fails while the method is HiPO (or always, if told to) and records the method of every solve.

    It carries Pyomo's own HiGHS options object, because that object does not return set values through .get().
    """

    def __init__(self, method, always_fail=False):
        self.options = SolverFactory("highs").options
        self.options["solver"] = method
        self.always_fail = always_fail
        self.methods = []

    def solve(self, model, **kwargs):
        method = self.options["solver"] if "solver" in self.options else None
        self.methods.append(method)
        if self.always_fail or method == "hipo":
            raise NoFeasibleSolutionError()
        return "results"


def test_a_failed_hipo_solve_is_solved_again_with_choose():
    solver = _Solver("hipo")
    assert _solve_without_duals_if_unavailable(solver, object()) == "results"
    assert solver.methods == ["hipo", "choose"]
    assert solver.options["solver"] == "hipo"


def test_an_infeasible_model_still_raises():
    solver = _Solver("hipo", always_fail=True)
    with pytest.raises(NoFeasibleSolutionError):
        _solve_without_duals_if_unavailable(solver, object())
    assert solver.methods == ["hipo", "choose"]
    assert solver.options["solver"] == "hipo"


def test_other_methods_are_not_solved_again():
    solver = _Solver("choose", always_fail=True)
    with pytest.raises(NoFeasibleSolutionError):
        _solve_without_duals_if_unavailable(solver, object())
    assert solver.methods == ["choose"]


def test_a_solver_with_no_method_option_is_not_solved_again():
    solver = _Solver("choose", always_fail=True)
    solver.options = SolverFactory("highs").options
    with pytest.raises(NoFeasibleSolutionError):
        _solve_without_duals_if_unavailable(solver, object())
    assert solver.methods == [None]


class _HighsStatus:
    """Stand-in for highspy's model, reporting the status HiGHS ended with."""

    def __init__(self, name):
        self.name = name

    def getModelStatus(self):
        return self


@pytest.mark.parametrize("status", ["kTimeLimit", "kIterationLimit", "kSolutionLimit"])
def test_a_hipo_solve_stopped_by_a_limit_is_not_solved_again(status):
    solver = _Solver("hipo")
    solver._solver_model = _HighsStatus(status)
    with pytest.raises(NoFeasibleSolutionError):
        _solve_without_duals_if_unavailable(solver, object())
    assert solver.methods == ["hipo"]


def test_a_hipo_solve_that_failed_for_another_reason_is_still_solved_again():
    solver = _Solver("hipo")
    solver._solver_model = _HighsStatus("kSolveError")
    assert _solve_without_duals_if_unavailable(solver, object()) == "results"
    assert solver.methods == ["hipo", "choose"]


class _UnknownWithHipo(_Solver):
    """Returns a solution with model status Unknown while the method is HiPO, and an optimal one otherwise."""

    def solve(self, model, **kwargs):
        method = self.options["solver"] if "solver" in self.options else None
        self.methods.append(method)
        self._solver_model = _HighsStatus("kUnknown" if method == "hipo" else "kOptimal")
        return method


def test_a_hipo_solution_of_unknown_status_is_solved_again_with_choose():
    solver = _UnknownWithHipo("hipo")
    assert _solve_without_duals_if_unavailable(solver, object()) == "choose"
    assert solver.methods == ["hipo", "choose"]
    assert solver.options["solver"] == "hipo"


def test_an_optimal_hipo_solution_is_kept():
    solver = _Solver("hipo")
    solver.solve = lambda model, **kwargs: (solver.methods.append("hipo"), setattr(solver, "_solver_model", _HighsStatus("kOptimal")), "results")[-1]
    assert _solve_without_duals_if_unavailable(solver, object()) == "results"
    assert solver.methods == ["hipo"]


def test_an_unknown_status_with_another_method_is_left_alone():
    solver = _UnknownWithHipo("choose")
    solver.solve = lambda model, **kwargs: (solver.methods.append("choose"), setattr(solver, "_solver_model", _HighsStatus("kUnknown")), "results")[-1]
    assert _solve_without_duals_if_unavailable(solver, object()) == "results"
    assert solver.methods == ["choose"]
