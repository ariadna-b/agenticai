"""Homework A: direct answers versus a width-three model-guided search.

python homework_a_vouchers.py --runs 5
All arithmetic and final-expression checks use Fraction, never eval().
The exact oracle is diagnostic only: it never chooses the search frontier.
"""
import argparse
import ast
import itertools
import json
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from llm import CALLS, ask

PUZZLES = [(4, 9, 10, 13), (1, 5, 5, 5)]


class Expression(BaseModel):
    expression: str = Field(description="One arithmetic expression using each given voucher once")


class Operation(BaseModel):
    left: int = Field(description="Zero-based index of the left operand in the current list")
    right: int = Field(description="Different zero-based index of the right operand")
    operator: Literal["+", "-", "*", "/"]


class Proposals(BaseModel):
    operations: list[Operation] = Field(min_length=3, max_length=3)


class Rating(BaseModel):
    id: int
    rating: Literal["sure", "likely", "impossible"]


class Ratings(BaseModel):
    ratings: list[Rating]


def calculate(a: Fraction, b: Fraction, op: str) -> Fraction:
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        return a / b
    raise ValueError("Unknown operation")


def verify(expression: str, vouchers: tuple[int, ...]) -> tuple[bool, str]:
    leaves = []
    operators = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}

    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            leaves.append(node.value)
            return Fraction(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            return calculate(walk(node.left), walk(node.right), operators[type(node.op)])
        raise ValueError("Only integer vouchers and + - * / are allowed")

    if len(expression) > 1000:
        return False, "Expression too long"
    try:
        value = walk(ast.parse(expression, mode="eval").body)
        if Counter(leaves) != Counter(vouchers):
            return False, "Must use each voucher exactly once"
        return value == 24, f"Exact result: {value}"
    except (ValueError, SyntaxError, ZeroDivisionError, RecursionError) as exc:
        return False, type(exc).__name__ + ": " + str(exc)


@dataclass(frozen=True)
class State:
    values: tuple[Fraction, ...]
    expressions: tuple[str, ...]


def combine(state: State, op: Operation) -> State | None:
    a, b = op.left, op.right
    if a == b or not (0 <= a < len(state.values) and 0 <= b < len(state.values)):
        return None
    try:
        value = calculate(state.values[a], state.values[b], op.operator)
    except ZeroDivisionError:
        return None
    keep = [i for i in range(len(state.values)) if i not in (a, b)]
    expression = f"({state.expressions[a]} {op.operator} {state.expressions[b]})"
    return State(tuple(state.values[i] for i in keep) + (value,),
                 tuple(state.expressions[i] for i in keep) + (expression,))


@lru_cache(maxsize=None)
def reachable(values: tuple[Fraction, ...]) -> bool:
    """Exhaustive audit of solvability, deliberately excluded from beam selection."""
    if len(values) == 1:
        return values[0] == 24
    for a, b in itertools.permutations(range(len(values)), 2):
        rest = tuple(v for i, v in enumerate(values) if i not in (a, b))
        for op in "+-*/":
            if op == "/" and values[b] == 0:
                continue
            if reachable(tuple(sorted(rest + (calculate(values[a], values[b], op),)))):
                return True
    return False


def cost(start: int) -> dict:
    calls = CALLS[start:]
    return {"calls": len(calls), "in_tokens": sum(c["in_tokens"] for c in calls),
            "out_tokens": sum(c["out_tokens"] for c in calls),
            "seconds": sum(c["seconds"] for c in calls)}


def direct(vouchers: tuple[int, ...], runs: int = 5) -> dict:
    start = len(CALLS)
    rows = []
    for _ in range(runs):
        reply = ask(f"Make exactly 24 using the vouchers {list(vouchers)}. Use each once. "
                    "Only + - * / and parentheses are allowed. Return one expression.",
                    schema=Expression, temperature=1.0)
        expression = reply.parsed.expression if reply.parsed else ""
        valid, reason = verify(expression, vouchers)
        rows.append({"expression": expression, "valid": valid, "check": reason})
    return {"correct": sum(r["valid"] for r in rows), "runs": runs, "rows": rows, **cost(start)}


def search(vouchers: tuple[int, ...]) -> dict:
    start = len(CALLS)
    frontier = [State(tuple(map(Fraction, vouchers)), tuple(map(str, vouchers)))]
    trace = []
    for depth in range(3):
        candidates = []
        seen = set()
        for state in frontier:
            prompt = (f"Reach 24 from this indexed list: {list(enumerate(map(str, state.values)))}. "
                      "Propose exactly 3 promising next operations. Each combines two different indices "
                      "using + - * or /. Preserve fractions; avoid division by zero.")
            reply = ask(prompt, schema=Proposals, temperature=1.0)
            for op in reply.parsed.operations if reply.parsed else []:
                candidate = combine(state, op)
                if candidate is not None and (key := tuple(sorted(candidate.values))) not in seen:
                    candidates.append(candidate)
                    seen.add(key)
        if not candidates:
            trace.append({"depth": depth + 1, "failure": "propose returned no legal new states"})
            break
        payload = [{"id": i, "numbers": list(map(str, s.values))} for i, s in enumerate(candidates)]
        reply = ask("Rate EVERY candidate set for whether its remaining numbers can reach exactly 24 "
                    "using each once and + - * /. Ratings: sure, likely, impossible. "
                    "For a single number only 24 is a success. Candidates: " + json.dumps(payload),
                    schema=Ratings, temperature=1.0)
        ratings = {r.id: r.rating for r in reply.parsed.ratings} if reply.parsed else {}
        order = {"sure": 0, "likely": 1, "impossible": 2}
        chosen = sorted(range(len(candidates)), key=lambda i: order[ratings.get(i, "impossible")])[:3]
        frontier_solvable = any(reachable(tuple(sorted(s.values))) for s in frontier)
        candidates_solvable = any(reachable(tuple(sorted(s.values))) for s in candidates)
        frontier = [candidates[i] for i in chosen]
        kept_solvable = any(reachable(tuple(sorted(s.values))) for s in frontier)
        failure = None
        if frontier_solvable and not candidates_solvable:
            failure = "propose lost every solvable continuation"
        elif candidates_solvable and not kept_solvable:
            failure = "value pruned every solvable continuation"
        trace.append({"depth": depth + 1, "candidates": payload, "ratings": ratings,
                      "chosen": chosen, "failure": failure})
    expression = next((s.expressions[0] for s in frontier
                       if len(s.values) == 1 and s.values[0] == 24), None)
    valid, reason = verify(expression, vouchers) if expression else (False, "no solution found by this search")
    return {"expression": expression, "valid": valid, "check": reason, "trace": trace, **cost(start)}


def experiment(runs: int = 5) -> list[dict]:
    results = []
    for vouchers in PUZZLES:
        print(f"Vouchers {vouchers}", flush=True)
        d = direct(vouchers, runs)
        print(f"  direct: {d['correct']}/{runs}, {d['calls']} calls", flush=True)
        s = search(vouchers)
        print(f"  search: {s['valid']}, {s['calls']} calls, {s['expression']}", flush=True)
        results.append({"vouchers": vouchers, "direct": d, "search": s})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "results/homework_a_standalone.json")
    args = parser.parse_args()
    data = experiment(args.runs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2), encoding="utf-8")
