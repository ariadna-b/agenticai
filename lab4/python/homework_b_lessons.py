"""Homework B: compare fresh retries with accumulated test-failure lessons.

Generated code runs ONLY in a separate isolated Python process with a timeout.
python homework_b_lessons.py --runs 5
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from pydantic import BaseModel, Field

from llm import CALLS, ask

TASK = """Write Python code defining nights_between(check_in: str, check_out: str) -> int.
Dates must have exactly the format YYYY-MM-DD. Return the number of nights.
Same day returns 0. Handle month ends, year ends and leap years.
Raise ValueError for checkout before checkin, invalid dates and badly formatted dates.
Use only Python's standard library. No input, printing, files, network or top-level calls.
"""

TEST_HARNESS = r'''
import unittest

class DateTests(unittest.TestCase):
    def test_same_day(self):
        self.assertEqual(nights_between("2027-05-12", "2027-05-12"), 0)
    def test_month_end(self):
        self.assertEqual(nights_between("2027-01-30", "2027-02-02"), 3)
    def test_year_end(self):
        self.assertEqual(nights_between("2026-12-30", "2027-01-02"), 3)
    def test_leap_year(self):
        self.assertEqual(nights_between("2028-02-28", "2028-03-01"), 2)
    def test_ordinary_year(self):
        self.assertEqual(nights_between("2027-02-28", "2027-03-01"), 1)
    def test_reverse_dates(self):
        with self.assertRaises(ValueError):
            nights_between("2027-05-16", "2027-05-12")
    def test_bad_format_and_invalid_date(self):
        for bad in ["12/05/2027", "2027-5-12", "2027-05-2", "2027-02-29",
                    "2027-13-01", "2027-05-12x", " 2027-05-12", "noon"]:
            for first, second in [(bad, "2027-06-01"), ("2027-01-01", bad)]:
                with self.subTest(first=first, second=second):
                    with self.assertRaises(ValueError):
                        nights_between(first, second)

if __name__ == "__main__":
    unittest.main(verbosity=2)
'''


class Program(BaseModel):
    code: str = Field(description="Python source code only, no Markdown fences")


def run_generated(code: str, timeout: float = 5.0) -> dict:
    """No exec/import of the candidate in the parent; do not inherit API credentials."""
    with tempfile.TemporaryDirectory(prefix="lab4_dates_") as folder:
        path = Path(folder) / "candidate_tests.py"
        path.write_text(code + "\n" + TEST_HARNESS, encoding="utf-8")
        safe_env = {key: value for key, value in os.environ.items()
                    if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
        stdout_path, stderr_path = Path(folder) / "stdout.txt", Path(folder) / "stderr.txt"
        # Files avoid holding arbitrary generated stdout in the parent's memory.
        try:
            with stdout_path.open("w", encoding="utf-8") as out, stderr_path.open("w", encoding="utf-8") as err:
                result = subprocess.run([sys.executable, "-I", "-B", str(path)], cwd=folder,
                                        env=safe_env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                        timeout=timeout, check=False)
            output = stdout_path.read_text(encoding="utf-8", errors="replace")[:12000]
            output += stderr_path.read_text(encoding="utf-8", errors="replace")[:12000]
            # A clean exit without running tests must not count as a pass.
            passed = result.returncode == 0 and "Ran 7 tests" in output and output.rstrip().endswith("OK")
            return {"passed": passed, "returncode": result.returncode, "output": output}
        except subprocess.TimeoutExpired:
            return {"passed": False, "returncode": None, "output": f"TIMEOUT after {timeout:g} seconds"}


def trial(mode: str, max_attempts: int = 3) -> dict:
    start = len(CALLS)
    lessons, attempts = [], []
    for attempt in range(1, max_attempts + 1):
        prompt = TASK
        if lessons:
            prompt += "\nLessons from previous attempts:\n" + "\n".join(lessons)
        reply = ask(prompt, schema=Program, temperature=1.0)
        code = reply.parsed.code if reply.parsed else ""
        outcome = run_generated(code) if code else {"passed": False, "output": "Unparseable code output"}
        row = {"attempt": attempt, "code": code, **outcome}
        attempts.append(row)
        if outcome["passed"]:
            break
        if mode == "lessons" and attempt < max_attempts:
            lesson = ask("Why did it fail, and what will you change? Two sentences.\n"
                         "Task:\n" + TASK + "\nCandidate:\n" + code + "\nTest output:\n" + outcome["output"],
                         temperature=1.0).text.strip()
            lessons.append(lesson)
            row["lesson"] = lesson
    calls = CALLS[start:]
    return {"mode": mode, "success": attempts[-1]["passed"], "attempts": len(attempts),
            "rows": attempts, "lessons": lessons, "calls": len(calls),
            "in_tokens": sum(c["in_tokens"] for c in calls),
            "out_tokens": sum(c["out_tokens"] for c in calls),
            "seconds": sum(c["seconds"] for c in calls)}


def experiment(runs: int = 5) -> list[dict]:
    rows = []
    # Interleave the two modes to reduce order effects.
    for run in range(1, runs + 1):
        for mode in ("plain", "lessons"):
            row = {"run": run, **trial(mode)}
            rows.append(row)
            print(f"run {run} {mode}: success={row['success']}, attempts={row['attempts']}, "
                  f"calls={row['calls']}, output tokens={row['out_tokens']}", flush=True)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "results/homework_b_standalone.json")
    args = parser.parse_args()
    data = experiment(args.runs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2), encoding="utf-8")
