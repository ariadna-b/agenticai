"""Run measured deliverables, save JSON results, transcripts and per-call usage.

python run_lab4.py                    # all sections (uses the configured Gemini API)
python run_lab4.py exp2 exp4          # selected sections
python run_lab4.py --resume          # skip sections already saved successfully
"""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
import io
import json
import os
from pathlib import Path
import statistics
import sys
import time

import llm
import agent_core
import exp1_knowledge as ex1
import exp2_budget as ex2
import exp3_interview as ex3
import exp4_day as ex4
import exp5_tools as ex5
import homework_a_vouchers as hw_a
import homework_b_lessons as hw_b

RESULTS = Path(__file__).resolve().parents[1] / "results"


class Tee(io.TextIOBase):
    def __init__(self, console, file):
        self.console, self.file = console, file

    def write(self, text):
        self.console.write(text)
        self.file.write(text)
        self.console.flush()
        self.file.flush()
        return len(text)

    def flush(self):
        self.console.flush()
        if not self.file.closed:
            self.file.flush()


def measured_agent_call(contents, config, retries=5):
    """Keep Lab 3 run_agent unchanged; instrument its model-call boundary."""
    t0 = time.perf_counter()
    response = llm._generate(contents, config)
    u = response.usage_metadata
    reply = llm.Reply(response.text or "", None, u.prompt_token_count or 0,
                      (u.candidates_token_count or 0) + (u.thoughts_token_count or 0),
                      time.perf_counter() - t0)
    # Include tool calls and their dates, not just the final natural-language answer.
    serial = response.model_dump(mode="json", exclude_none=True)
    reply.text = json.dumps(serial, ensure_ascii=False)
    llm.record_call(str(contents), reply, kind="agent")
    return response


def exp1():
    rows = []
    for prompt in ex1.PROBES:
        r = llm.ask(prompt)
        print(f"\n{prompt}\n{r.text}")
        rows.append({"prompt": prompt, "answer": r.text})
    return rows


def exp2():
    data = []
    for label, prompt in [("short", ex2.SHORT), ("better", ex2.BETTER)]:
        rows = ex2.run(prompt)
        votes = Counter(parsed for parsed, _, _ in rows if parsed is not None)
        row = {"variant": label, "correct": sum(p == ex2.EXPECTED for p, _, _ in rows),
               "parsed": sum(p is not None for p, _, _ in rows), "runs": len(rows),
               "average_output_tokens": statistics.mean(t for _, t, _ in rows),
               "vote": votes.most_common(1), "samples": rows}
        data.append(row)
        print(json.dumps(row, indent=2))
    rows = []
    import re
    for _ in range(5):
        r = llm.ask(ex2.EXPRESSION_ONLY, temperature=0.7)
        m = re.search(r"Total:\s*(.+)", r.text.replace("**", "").replace("×", "*"))
        expression = m.group(1).strip().strip("`") if m else ""
        total = ex2.evaluate(expression)
        rows.append({"expression": expression, "total": str(total), "correct": total == 966,
                     "output_tokens": r.out_tokens})
    data.append({"variant": "code", "correct": sum(r["correct"] for r in rows), "runs": 5,
                 "average_output_tokens": statistics.mean(r["output_tokens"] for r in rows), "samples": rows})
    print(json.dumps(data[-1], indent=2))
    return data


def exp3():
    vague = llm.ask(ex3.FIRST_MESSAGE).text
    print("Vague prompt answer:\n" + vague)
    # These are the user's actual answers supplied in this chat, including confirmed dates.
    personal_reply = ("Iasi to Vancouver, departure 27 December 2026 and return 3 January 2027, "
                      "two travelers (girls), open budget with no fixed cap. Interests: "
                      "a Supernatural convention, filming locations and city sights.")
    personal, n_personal = ex3.interview("Help me plan a trip.", lambda _t, _q: personal_reply)
    simulated, n_simulated = ex3.interview(ex3.FIRST_MESSAGE, ex3.simulated_answer)
    data = {"vague": vague, "personal": {"brief": personal.model_dump(), "questions": n_personal,
                                         "missing": ex3.missing_required(personal)},
            "simulated": {"brief": simulated.model_dump(), "questions": n_simulated,
                          "missing": ex3.missing_required(simulated)}}
    print(json.dumps(data, indent=2))
    return data


def exp4():
    rows = []
    for label, prompt, schema in [("plain", ex4.DAY_RULES, ex4.Schedule),
                                   ("hint in prompt", ex4.WITH_HINT, ex4.Schedule),
                                   ("hint and plan field", ex4.WITH_HINT, ex4.ScheduleWithPlan)]:
        samples = ex4.sample(prompt, schema)
        chosen = ex4.best(samples)
        row = {"variant": label, "valid": sum(not errors for _, errors, _ in samples), "runs": len(samples),
               "average_output_tokens": statistics.mean(t for _, _, t in samples),
               "chosen": chosen.model_dump() if chosen else None,
               "samples": [{"schedule": s.model_dump() if s else None, "errors": e, "output_tokens": t}
                           for s, e, t in samples]}
        rows.append(row)
        print(json.dumps(row, indent=2))
    return rows


def exp5():
    rows = []
    ex5.VERBOSE = True
    for q, (question, expected) in ex5.QUESTIONS.items():
        for mode, fn in ex5.MODES.items():
            samples = []
            for run in range(1, 4):
                print(f"\nquestion {q}, {mode}, run {run}", flush=True)
                t0 = time.perf_counter()
                answer, calls, tokens, tool_s = fn(question)
                samples.append({"run": run, "answer": answer, "correct": expected in answer.replace(",", ""),
                                "calls": calls, "input_tokens": tokens, "tool_seconds": tool_s,
                                "total_seconds": time.perf_counter() - t0})
                print(answer, flush=True)
            rows.append({"question": q, "mode": mode, "correct": sum(s["correct"] for s in samples),
                         "runs": 3, "median_calls": statistics.median(s["calls"] for s in samples),
                         "median_input_tokens": statistics.median(s["input_tokens"] for s in samples),
                         "median_tool_seconds": statistics.median(s["tool_seconds"] for s in samples),
                         "median_total_seconds": statistics.median(s["total_seconds"] for s in samples),
                         "samples": samples})
            print(json.dumps({k: v for k, v in rows[-1].items() if k != "samples"}), flush=True)
    return rows


def exp5_sum():
    rows = []
    sys.argv.append("--sum")
    ex5.VERBOSE = True
    try:
        for _ in range(3):
            answer, calls, tokens, tool_s = ex5.mode_loop(ex5.QUESTIONS[3][0])
            rows.append({"answer": answer, "correct": "428" in answer.replace(",", ""),
                         "calls": calls, "input_tokens": tokens, "tool_seconds": tool_s})
            print(json.dumps(rows[-1]), flush=True)
    finally:
        sys.argv.remove("--sum")
    return rows


def date_fix():
    ex5.VERBOSE = True
    answer, calls, tokens, tool_s = ex5.mode_loop(ex5.QUESTIONS[4][0])
    print(answer, flush=True)
    return {"system": ex5.SYSTEM, "answer": answer, "calls": calls,
            "input_tokens": tokens, "tool_seconds": tool_s}


SECTIONS = {"exp1": exp1, "exp2": exp2, "exp3": exp3, "exp4": exp4,
            "exp5": exp5, "exp5_sum": exp5_sum,
            "homework_a": hw_a.experiment, "homework_b": hw_b.experiment, "date_fix": date_fix}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("sections", nargs="*", help="Sections: " + ", ".join(SECTIONS))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if unknown := set(args.sections) - set(SECTIONS):
        parser.error("Unknown sections: " + ", ".join(sorted(unknown)))
    RESULTS.mkdir(parents=True, exist_ok=True)
    agent_core.call_llm = measured_agent_call
    for label in args.sections or SECTIONS:
        target = RESULTS / f"{label}.json"
        if args.resume and target.exists():
            print(f"Skipping completed {label}")
            continue
        os.environ["LAB_LOG"] = str(RESULTS / f"{label}_calls.jsonl")
        start = len(llm.CALLS)
        print(f"\n=== {label} ===", flush=True)
        with (RESULTS / f"{label}_transcript.txt").open("w", encoding="utf-8") as transcript:
            with redirect_stdout(Tee(sys.stdout, transcript)):
                try:
                    data = SECTIONS[label]()
                    calls = llm.CALLS[start:]
                    result = {"recorded_at": datetime.now().astimezone().isoformat(), "model": llm.MODEL,
                              "calls": len(calls), "input_tokens": sum(c["in_tokens"] for c in calls),
                              "output_tokens": sum(c["out_tokens"] for c in calls), "data": data}
                    target.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
                    print(f"Saved {target}", flush=True)
                except Exception as exc:
                    (RESULTS / f"{label}_error.txt").write_text(f"{type(exc).__name__}: {exc}", encoding="utf-8")
                    raise
