"""Offline behavioral checks for the new homework and interview boundaries."""
from fractions import Fraction
from types import SimpleNamespace

import pytest

import exp3_interview as interview
from exp2_budget import evaluate, parse
from exp4_day import Item, Schedule, check, minutes
from exp5_tools import Arg, Plan, Step, execute, sum_eur
from homework_a_vouchers import Operation, State, combine, reachable, verify
from homework_b_lessons import run_generated


def test_exact_voucher_validation_and_multiplicity():
    assert verify("(13 - 9) * (10 - 4)", (4, 9, 10, 13))[0]
    assert verify("5 * (5 - 1 / 5)", (1, 5, 5, 5))[0]
    assert not verify("24", (1, 5, 5, 5))[0]
    assert not verify("5 * 5 - 1", (1, 5, 5, 5))[0]
    assert not verify("__import__('os').getcwd()", (1, 5, 5, 5))[0]
    assert not verify("5 / (5 - 5) + 1", (1, 5, 5, 5))[0]


def test_search_transition_uses_exact_fractions_and_distinct_operands():
    s = State(tuple(map(Fraction, [1, 5, 5, 5])), ("1", "5", "5", "5"))
    result = combine(s, Operation(left=0, right=1, operator="/"))
    assert result.values == (Fraction(5), Fraction(5), Fraction(1, 5))
    assert combine(s, Operation(left=0, right=0, operator="+")) is None
    assert reachable(tuple(sorted(s.values)))
    assert not reachable((Fraction(1), Fraction(1)))


def test_generated_code_runs_tests_and_times_out():
    good = '''from datetime import date
import re
def nights_between(check_in, check_out):
    if any(not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", x) for x in (check_in, check_out)):
        raise ValueError("format")
    days = (date.fromisoformat(check_out) - date.fromisoformat(check_in)).days
    if days < 0:
        raise ValueError("reversed")
    return days
'''
    assert run_generated(good)["passed"]
    assert not run_generated("def nights_between(a, b): return 4")["passed"]
    assert not run_generated("raise SystemExit(0)")["passed"]
    assert "TIMEOUT" in run_generated("while True: pass", timeout=0.3)["output"]


def test_interview_harness_overrides_early_done_and_final_answer_is_extracted(monkeypatch):
    monkeypatch.setattr(interview, "MAX_QUESTIONS", 1)
    complete = interview.TravelBrief(origin="Iasi", destination="Rome", dates="12-16 May 2027",
                                     travelers=2, budget_eur=1000, interests=["history"])
    replies = iter([interview.InterviewTurn(brief=interview.TravelBrief(), next_question=""),
                    interview.InterviewTurn(brief=complete, next_question="Another unnecessary question?")])
    monkeypatch.setattr(interview, "ask", lambda *a, **k: SimpleNamespace(parsed=next(replies)))
    questions = []
    brief, count = interview.interview("Hello", lambda transcript, question: questions.append(question) or "Facts")
    assert questions == ["Which city will you depart from?"]
    assert brief is complete and count == 1


def test_budget_final_line_parser_and_safe_calculator():
    assert parse("Work\nAnswer: yes, 34") == ("yes", 34)
    assert parse("Work\n**Answer: yes, 34 EUR**") == ("yes", 34)
    assert parse("Answer: yes, 34\nExtra text") is None
    assert evaluate("2*2*129 + 4*85 + 2*4*2.50 + 2*45") == 966
    assert evaluate("__import__('os')") is None


def test_open_budget_is_explicit_and_not_invented():
    brief = interview.TravelBrief(origin="Iasi", destination="Vancouver", dates="27 Dec 2026 to 3 Jan 2027",
                                  travelers=2, interests=["filming locations"], budget_open=True)
    assert interview.missing_required(brief) == []
    brief.budget_open = False
    assert interview.missing_required(brief) == ["budget_eur"]


@pytest.mark.parametrize("text", ["12:99", "09:60", "24:00", "9:00", "noon"])
def test_bad_clock_times(text):
    with pytest.raises(ValueError):
        minutes(text)


def test_pantheon_closing_is_checked_independently_of_duration():
    result = check(Schedule(items=[Item(name="Pantheon", start="18:00", end="19:30")]))
    assert "Pantheon: must finish by 19:00" in result


def test_exact_euros_and_cyclic_plan_terminate(monkeypatch):
    import exp5_tools
    monkeypatch.setattr(exp5_tools, "TOOL_LATENCY", 0)
    assert sum_eur([0.1, 0.2]) == "0.3"
    assert sum_eur([39, 167, 222]) == "428"
    plan = Plan(steps=[Step(id="s1", why="test", tool="weather", args=[Arg(name="city", value="@s2")]),
                       Step(id="s2", why="test", tool="weather", args=[Arg(name="city", value="@s1")])])
    assert set(execute(plan, parallel=True)) == {"s1", "s2"}
