"""Build the repository's plain-text lab report from saved measured results."""
import json
from pathlib import Path
import statistics
import textwrap

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def load(name):
    path = RESULTS / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def table(headers, rows):
    rows = [[str(value) for value in row] for row in [headers, *rows]]
    widths = [max(len(row[i]) for row in rows) for i in range(len(headers))]
    return "\n".join(" | ".join(value.ljust(widths[i]) for i, value in enumerate(row)) for row in rows)


def prose(text):
    return textwrap.dedent(text).strip()


def build():
    sections = [prose("""
        Lab 4 trip planner experiments and homework

        This Python submission develops the team's travel-planner proposal and
        evaluates which work belongs in a model, deterministic code, external tools,
        or a human decision. The measurements below are from actual Gemini calls;
        product cost estimates are labeled separately. Raw answers, plans, tool
        arguments and usage are retained in results/.

        Course: https://gdt050579.github.io/agenticai_course_fii/labs/lab-4.html

        Part 0  Team proposal completed

        1. Required information and its source
        Traveler: departure point, destination or openness to suggestions, exact
        travel dates, number of people, budget policy, interests, pace, accessibility
        needs and dealbreakers. World: transport and hotel quotes, availability,
        venue/event hours, distances, route durations and weather. Code: nights,
        round-trip/group costs, taxes, remaining budget and schedule feasibility.

        2. Tasks and dependencies
        First extract and clarify the brief. After that, transport/accommodation
        searches and attraction/hour/weather searches can run independently. Filter
        the options against constraints and calculate their costs. Build a schedule
        using the filtered candidates, opening hours and route times. Check timing
        and cost, revise failures, and show the verified proposal to the traveler.

        Budget filtering can start as soon as price evidence arrives. Schedule
        construction needs both activity evidence and the filtered candidate set.
        Verification also runs during construction, so errors are caught early.

        3. Exact outputs and checks
        Compute totals in decimal currency, with each passenger, direction, night
        and tax counted correctly. Require total <= cap when a cap exists. Check
        activity duration, opening/closing times, entry slots, overlap and transfer
        buffers with code. Compare event and travel dates explicitly. Geographic
        grouping and travel-time estimates need maps or routing data, not intuition.

        4. Model knowledge
        Use the model for extracting messy requests, suggesting activities and
        explaining tradeoffs. Treat even these as proposals that the traveler may
        correct. Obtain current prices, availability, hours and routes from tools;
        compute exact arithmetic in code. Model familiarity is not verification.

        5. Human decisions
        The traveler chooses among meaningful alternatives and approves the exact
        itinerary before booking. Require explicit approval before reservations,
        payments or any commitment. Read-only searches and reversible draft plans
        can proceed automatically. Approval should show dates, travelers, price,
        cancellation terms and the action to be taken.

        6. Initial cost estimate
        The team's 2-3 clarification calls plus 1-2 query-planning calls cover only
        the start of the workflow. A draft also needs scheduling and a final summary.
        A reasonable design estimate is 5-8 logical model calls if intake takes
        2-3 turns, evidence retrieval is planned in one call, scheduling takes 1-3
        calls and the summary takes one call. Tool requests are counted separately.
        Human typing time, retries and real provider latencies must be added.
    """)]
    ex1 = load("exp1")
    if ex1:
        sections.append(prose("""
            Experiment 1  Knowledge boundaries

            The model declined to supply today's date, current flight prices and
            future concert listings without real-time access. It confidently supplied
            gallery hours and booking advice from memory. That is an observation of
            its answer, not confirmation that its current venue details are correct.
            A production planner would query the official venue or booking provider.

            It did not supply a current year when asked the date. The application
            must provide the clock, timezone and date-interpretation rule explicitly.
        """))
    ex2 = load("exp2")
    if ex2:
        rows = []
        for row in ex2["data"]:
            vote = row.get("vote")
            pick = str(vote[0][0]) if vote else "not applicable"
            rows.append([row["variant"], f"{row['correct']}/{row['runs']}",
                         row.get("parsed", "expression check"), f"{row['average_output_tokens']:.1f}", pick])
        sections.append("Experiment 2  Budget calculation\n\n" + table(
            ["Prompt", "Correct", "Parsed", "Mean output tokens", "Vote"], rows))
        sections.append(prose("""
            The independent calculation is 4 nights; flights 2*2*129 = 516 EUR,
            shared hotel 4*85 = 340 EUR, tax 2*4*2.50 = 20 EUR, passes 2*45 = 90 EUR.
            Total = 966 EUR, leaving 34 EUR from 1000 EUR.

            Short-answer failures show that a plausible final number is not a
            checked calculation. An itemized prompt exposes the components and gives
            the model space to work, but correctness still needs an external check.
            Voting cannot repair a systematic error shared by several samples;
            tied votes are especially weak evidence. The implementation excludes
            unparseable samples and resolves a tie by first occurrence, not confidence.

            The final-line parser tolerates an EUR prefix or suffix and Markdown
            bold while rejecting extra lines after the answer. Bonus 2 uses a safe
            AST calculator with Fraction, never eval(). Its prompt explicitly asks
            for total cost and excludes the budget and remaining-balance expression.
            Code guarantees arithmetic, not that the model selected the right costs.
            For a product, extract structured cost components from provider data,
            validate units/counts, and calculate the total entirely in code.
        """))
        initial = load("exp2_initial")
        if initial:
            old = {r["variant"]: r for r in initial["data"]}
            sections.append(f"Initial-run debugging evidence: the short prompt scored {old['short']['correct']}/5. "
                            f"The itemized prompt had {old['better']['parsed']}/5 accepted by the original strict "
                            f"final-line parser; currency suffixes accounted for the rejected lines. "
                            f"The first calculator prompt scored {old['code']['correct']}/5 because some outputs "
                            "encoded the remaining balance rather than total cost. Initial raw results are "
                            "preserved in exp2_initial.json; the table above uses a fresh run after the corrections.")
    ex3 = load("exp3")
    if ex3:
        data = ex3["data"]
        sections.append(prose("""
            Experiment 3  Interview before planning

            The vague prompt produced a Seattle/Olympic National Park itinerary.
            At least six choices were made without user evidence: destination,
            activities, transport mode/car rental, daily pace, restaurants and
            departure timing. The answer only asked for preferences after planning.
        """))
        for label in ("personal", "simulated"):
            row = data[label]
            sections.append(f"{label.capitalize()} interview: {row['questions']} question(s); "
                            f"missing fields at stop: {row['missing']}.\n" +
                            json.dumps(row["brief"], indent=2, ensure_ascii=False))
        sections.append(prose("""
            The personal answers came from the user in chat, including explicit
            confirmation of the year and return date. The runner replays those
            answers as one complete reply rather than inventing personal preferences.
            An open budget is represented by budget_open=true and budget_eur=null.
            This distinguishes an answered budget question from an unknown amount.

            The loop stops when missing_required() returns an empty list, regardless
            of next_question. If the model stops asking too early, the harness asks
            about the first missing field. The final allowed reply is extracted in
            another model turn before the question limit is enforced.
        """))
        sim = data["simulated"]["brief"]
        sections.append("Checkpoint 1: Ana's final avoid field is " + str(sim["avoid"]) +
                        "; pace is " + str(sim["pace"]) + ". Compare the transcript against PERSONA: "
                        "these are model-extracted fields, so any preference must be grounded in her reply. "
                        "The simulated traveler mentioned early mornings while discussing interests; "
                        "it was not silently omitted in this run. The baseline required list would still "
                        "allow completion without asking about dislikes or pace, so another run could miss them.")
        sections.append("Extraction issue in the simulated run: pace='relaxed' was inferred even though Ana "
                        "never explicitly chose that pace. Her stated dislike of early mornings should stay "
                        "in avoid; pace should remain unknown until asked. All listed hidden-profile facts "
                        "were otherwise recovered, including the volunteered morning preference.")
        sections.append(prose("""
            Checkpoint 2: Ana's dates still lack a year and the destination is only
            Italy. The brief is sufficient for suggestions, not a flight booking.
            Completion must be task-specific: booking needs validated full dates,
            concrete airports, passenger details and explicit approval. Empty avoid
            also cannot distinguish 'not asked' from an explicit 'nothing to avoid'.
            The personal brief's convention interest is not proof that an event
            actually takes place during those travel dates.
        """))
    ex4 = load("exp4")
    if ex4:
        sections.append("Experiment 4  Schedule verification\n\n" + table(
            ["Variant", "Valid", "Mean output tokens"],
            [[r["variant"], f"{r['valid']}/{r['runs']}", f"{r['average_output_tokens']:.1f}"] for r in ex4["data"]]))
        base, hint, plan = ex4["data"]
        sections.append(f"Checkpoint 1, measured: plain={base['valid']}/5 and hint-only={hint['valid']}/5, "
                        f"so the hint did not improve validity here. With an explicit planning field, "
                        f"validity was {plan['valid']}/5 at {plan['average_output_tokens']:.1f} mean output tokens. "
                        "The items-only schema has no place to write a plan before the schedule. "
                        "That is a plausible explanation for the hint's limited effect, not a claim "
                        "that we can observe or rule out the model's internal reasoning.")
        for row in ex4["data"]:
            if row["chosen"]:
                sections.append("Selected for " + row["variant"] + ":\n" + table(
                    ["Activity", "Start", "End"],
                    [[i["name"], i["start"], i["end"]] for i in row["chosen"]["items"]]))
        sections.append(prose("""
            check() validates exact names and multiplicities, strict HH:MM times,
            durations, allowed starts, Pantheon closing, 30-minute transfers and
            the 09:00-20:00 boundary. It sorts activities before comparing transfers.
            best() keeps only valid samples and chooses the latest earliest start;
            it optimizes among sampled schedules, not all possible schedules.

            The prompt hint is not a correctness guarantee. A plan field declared
            before items gives the model an explicit place to plan; its extra tokens
            also cost more. Compare the three measured rows rather than assuming
            that more planning always improves performance. Five samples per variant
            give a small, model-specific comparison.

            The verifier has exact executable rules and time arithmetic; the model
            can read those same rules but does not apply them consistently. Without
            checking, the first fluent answer would be an arbitrary choice. Return
            no schedule when all candidates fail instead of showing an invalid one.
        """))
    ex5 = load("exp5")
    if ex5:
        per_call = statistics.median(
            (sample["total_seconds"] - sample["tool_seconds"]) / sample["calls"]
            for row in ex5["data"] for sample in row["samples"] if sample["calls"]
        )
        sections.append(f"Product latency estimate: the median observed model time per logical call "
                        f"in Experiment 5 was {per_call:.2f} s, estimated as (total-tool)/calls. "
                        f"With 5-8 model calls and a 2 s mock-tool critical path, a draft would take "
                        f"roughly {5*per_call+2:.0f}-{8*per_call+2:.0f} s, excluding human typing. "
                        "This extrapolates from the lab's one-second mock tools, not real booking APIs; "
                        "provider retries and missing evidence can add substantial time.")
        sections.append("Experiment 5 and homework C  Tool execution\n\n" + table(
            ["Q", "Mode", "Correct", "Median calls", "Median input tok", "Tool s", "Total s"],
            [[r["question"], r["mode"], f"{r['correct']}/3", r["median_calls"],
              r["median_input_tokens"], f"{r['median_tool_seconds']:.2f}",
              f"{r['median_total_seconds']:.2f}"] for r in ex5["data"]]))
        sections.append(prose("""
            These are medians over three runs per cell. Each mock tool waits one
            second; prices and forecasts are fixed fixtures, not live travel data.
            The original correctness marker checks an expected substring in the
            answer. It is a useful lab signal, not a complete semantic validator.

            Q1 reference totals: Rome 142 + 3*96 = 430 EUR; Barcelona 118 + 3*121
            = 481 EUR. Q3 reference: 39 + 167 + 3*74 = 428 EUR. Q4: Vaslui maps
            to Iasi, then Barcelona's 118 EUR flight is cheaper than Rome's 142 EUR.

            execute() resolves @s references from completed results. It runs ready
            calls sequentially or concurrently in a ThreadPoolExecutor, then checks
            dependencies again. If no step is ready, it executes the first pending
            step as written; missing references/cycles therefore terminate with
            tool output or an error. Tool failures become evidence rather than
            crashing execution. Duplicate step IDs are rejected.

            Checkpoint 1: the three weather calls are independent. Sequential
            execution takes about 3 seconds of tool wait; parallel execution about
            1 second. Model response time, server load and retries add noise to total
            time, so tool time better isolates the effect of concurrency.

            Checkpoint 2: flight searches need nearest_airport's result as their
            origin. They must wait for that result, then can run together. With
            one-second tools the critical path is about 2 seconds, versus 3 in
            sequential execution.

            Checkpoint 3: the first Iasi-Lisbon query reveals a required connection
            through Bucharest. A fixed plan cannot append missing queries after it
            sees that surprise. A loop can inspect the result, request both legs and
            continue. Supplying a final solver with incomplete evidence does not
            give it the missing prices. Inspect the saved answers below for what
            each mode actually did.
        """))
        sections.append("Actual Q3 failure classification: the loop's second run returned 328 EUR "
                        "despite having fetched 39, 167 and 222 EUR, so that failure was arithmetic. "
                        "The plan and parallel runs called nearest_airport for Iasi and Lisbon, "
                        "although those cities were outside that tool's intended scope. Lisbon "
                        "returned unknown, the flight query lacked usable evidence, and no fixed "
                        "plan repaired it. They did not even reach the useful Iasi-Lisbon surprise "
                        "in those runs; this is a planning/tool-selection failure leading to missing facts.")
        for row in ex5["data"]:
            if row["question"] == 3:
                sections.append("Q3 " + row["mode"] + " answers:\n" +
                                "\n".join(f"run {i+1}: {s['answer']}" for i, s in enumerate(row["samples"])))
        sections.append(prose("""
            Checkpoint 4: SYSTEM injects today's Bucharest date and explicitly tells
            the model to interpret future travel dates relative to it and include
            a year in tool arguments. In this run, 12 May means the next May after
            26 November 2026. The stored agent call log and plan transcript retain
            the actual date strings. A system date supplies context; a production
            application must still validate dates and ask about ambiguity.
        """))
        sections.append("Observed date failure: Q4 loop runs 1 and 3 used 12 May 2026 even with the "
                        "initial general date instruction; run 2 used 2027. The substring correctness "
                        "marker did not detect these past dates. SYSTEM was then strengthened with an "
                        "explicit next-May date, and date_fix.json records a separate follow-up run. "
                        "The three-repeat table retains the original measurements rather than hiding the failure.")
        for q in (1, 2, 3, 4):
            summaries = []
            for row in ex5["data"]:
                if row["question"] == q:
                    summaries.append(f"{row['mode']}: calls {[s['calls'] for s in row['samples']]}, "
                                     f"tool seconds {[round(s['tool_seconds'], 2) for s in row['samples']]}, "
                                     f"correct {[s['correct'] for s in row['samples']]}")
            sections.append(f"Repeatability audit, Q{q}:\n" + "\n".join(summaries))
    sums = load("exp5_sum")
    if sums:
        sections.append("Calculator-assisted Q3 loop: " + str(sum(r["correct"] for r in sums["data"])) +
                        "/3 correct. Answers:\n" + "\n".join(r["answer"] for r in sums["data"]))
        sections.append(prose("""
            sum_eur uses Decimal(str(amount)) to avoid binary-float addition errors.
            It returns 428 for [39, 167, 222], and exactly 0.3 for [0.1, 0.2].
            In plan mode @s substitutes the entire tool-result string. A flight
            result is JSON, not a numeric list element, so sum_eur cannot simply
            receive @s1 as a price. Supporting it needs typed references such as
            @s1.price_eur, extraction/conversion and a list-valued argument schema.
            The loop can read each result and form the calculator's numeric list.
        """))
    fixed_date = load("date_fix")
    if fixed_date:
        sections.append("Date instruction follow-up\n" + fixed_date["data"]["system"] + "\n" +
                        fixed_date["data"]["answer"])
        sections.append("The follow-up final answer stated 2027, but its flight tool arguments still "
                        "contained only '12 May'. Thus the explicit sentence corrected the answer's "
                        "year in this sample without ensuring complete tool dates; a product needs "
                        "date normalization and validation before dispatch.")
    sections.append("Part 6  Revised product architecture\n\n" + table(
        ["Task", "Source", "Build", "Check", "Rough model cost"],
        [["Collect wishes", "traveler", "structured interview", "completion gate", "2 calls personal; 7 interviewer calls Ana"],
         ["Total cost", "quotes + calculation", "typed costs + Decimal", "counts, units, cap", "0 arithmetic calls"],
         ["Day schedule", "rules + preferences", "propose then verify", "timing verifier", "up to 5 candidate calls"],
         ["Prices for 5 cities", "provider tools", "parallel ready searches", "coverage + quote age", "2 calls + 10 price tools (estimate)"],
         ["Unexpected routes", "tool results", "bounded adaptive loop", "evidence completeness", "extra calls when needed"],
         ["Bookings", "approved proposal", "approval then action", "exact action and price", "human approval; optional summary"]]))
    sections.append(prose("""
        Task: collect the travel brief. Source: traveler. Build: structured model
        interviewer plus a deterministic completion policy. Check: missing fields,
        contradictions and explicit acknowledgment of open constraints. Cost: one
        extraction per reply, no simulator in the product. Experiment 3 provides
        the actual question counts and shows why booking needs stricter criteria.

        Task: total trip cost. Source: provider quotes plus traveler counts/dates.
        Build: typed cost records and Decimal calculations. Check: currency, units,
        passenger/direction/night counts, quote age and budget comparison. Model
        calls for arithmetic: zero. Experiment 2 shows the danger of answer-only
        arithmetic and of confusing total cost with remaining budget.

        Task: valid day schedule. Source: traveler preferences plus venue and route
        data. Build: model proposes several candidates; code rejects violations
        and ranks valid candidates. Check: the Experiment 4 verifier extended with
        real opening calendars and routing data. Cost: up to five candidate calls,
        or fewer with a constraint solver. The measured validity/token table shows
        the tradeoff. Do not assume that five candidates guarantee one valid result.

        Task: prices for five destinations. Source: external providers. Build:
        plan independent searches, run them concurrently, then summarize compact
        typed results. Check: all requested destinations and components covered,
        valid quote timestamps/currencies and dependency completion. Model cost:
        typically one planner and one summary call, plus tool requests. Experiment
        5 isolates concurrency gains and the limitation of a plan facing surprises.

        Task: unexpected connections or missing evidence. Source: tool results.
        Build: bounded loop for the affected branch, followed by recalculation.
        Check: completeness, error status, step limit and repeated requests. Model
        cost: extra calls only when adaptation is needed. Q3 tests this case.

        Task: commit the itinerary. Source: checked proposal and traveler decision.
        Build: explicit approval UI before any booking/payment tool. Check: exact
        dates, price and action match the approved preview; refresh stale quotes.
        Cost: one human decision, provider action, and an optional summary call.

        Boxes and arrows

        [Traveler]
            |
            v
        [Orchestrator: interview and maintain typed TravelBrief]
            |                        ^
            v                        | missing fields or contradictions
        [Code: completion gate] -----+
            |
            +--> [Worker A: transport/hotels; its own search context] --+
            |                                                        |
            +--> [Worker B: venues/events/routes; own context] --------+--> [Typed evidence]
                                                                              |
                                      +---------------------------------------+
                                      v
                         [Code: normalize quotes and calculate costs]
                                      |
                                      v
                         [Worker C: propose daily schedules; own context]
                                      |
                                      v
                         [Code: verify rules and rank valid candidates]
                                      |                  |
                                      | invalid          | missing evidence
                                      +--> Worker C      +--> Orchestrator/tools
                                      |
                                      v
                         [Orchestrator: explain checked alternatives]
                                      |
                                      v
                         [Human: approve exact dates, prices and commitments]
                                      |
                                      v
                         [Booking/payment tools] --> [Confirmation]

        Workers receive only the brief and evidence relevant to their task, and
        return compact results to the orchestrator. They do not repeatedly resend
        unrelated raw searches. Parallelize independent read-only work; preserve
        dependencies and put approval at the commitment boundary.

        Remaining failure modes in two sentences
        A plan can obey its encoded rules while using stale availability, omitted
        fees or inaccurate route/event data; detect this by retaining sources and
        timestamps, refreshing before approval and checking evidence coverage.
        The brief can still miss a preference or ambiguous date; detect this with
        task-specific required fields and a traveler review of the extracted brief.

        Another project: study planner, information sources
        Student: exam goals, available hours, existing mastery, preferred pace and
        breaks. World: syllabus, official exam/deadline calendar, required readings
        and room/session availability. Code: days until exams, available study
        hours, workload per topic, overlap and whether revision fits the calendar.
    """))
    a = load("homework_a")
    if a:
        rows = []
        for puzzle in a["data"]:
            for mode in ("direct", "search"):
                r = puzzle[mode]
                success = f"{r['correct']}/{r['runs']}" if mode == "direct" else f"{int(r['valid'])}/1"
                rows.append([str(puzzle["vouchers"]), mode, success, r["calls"], r["in_tokens"], r["out_tokens"]])
        sections.append("Homework A  Voucher puzzle\n\n" + table(
            ["Vouchers", "Method", "Correct", "Calls", "Input tokens", "Output tokens"], rows))
        sections.append(prose("""
            The direct baseline makes five calls for each puzzle. The search makes
            one independent width-three attempt per puzzle: at each of three depths
            the model proposes three pair operations per frontier state, code applies
            them using Fraction, the model rates every deduplicated candidate, and
            code retains the three highest-ranked states. Operand indices preserve
            repeated voucher identities; negative/fractional intermediates are allowed.

            Every final expression is parsed as an AST. Only integer leaves and
            + - * / are allowed; the voucher multiset must match exactly and the
            exact result must be 24. A numerical answer alone cannot pass.
            Reference witnesses checked independently in the offline tests:
              (13 - 9) * (10 - 4) = 24
              5 * (5 - 1 / 5) = 24

            A separate exhaustive exact oracle labels where the search lost all
            solvable continuations. It does not supply answers to the model, rank
            candidates or choose the frontier. If no proposed child is solvable,
            proposal coverage failed; if a solvable child exists but all retained
            states are unsolvable, rating/pruning failed. A failed beam search
            means no solution found by that search, not that the puzzle is impossible.
        """))
        for puzzle in a["data"]:
            r = puzzle["search"]
            failures = [step["failure"] for step in r["trace"] if step.get("failure")]
            sections.append(f"{puzzle['vouchers']}: search expression={r['expression']}; "
                            f"verified={r['valid']}; diagnostic failures={failures}.")
        sections.append("Concrete proposal failure for [4,9,10,13]: the search reached [4,9,-3], "
                        "which is solvable as 4*(9+(-3))=24. Its next proposals combined 9*(-3), "
                        "4+9 or 4-(-3), missing 9+(-3). The exhaustive audit therefore locates "
                        "the lost solution at proposal depth 2, rather than blaming arithmetic or rating alone.")
        sections.append("Search is worth its extra calls only when its verified-success gain justifies "
                        "the added latency and tokens. This experiment has five direct trials and one "
                        "search trial per puzzle, so it cannot establish a reliable search success rate. "
                        "For a small arithmetic problem with exact rules, a fully deterministic solver "
                        "would be simpler than repeatedly asking a model.")
    b = load("homework_b")
    if b:
        rows = []
        for mode in ("plain", "lessons"):
            trials = [r for r in b["data"] if r["mode"] == mode]
            rows.append([mode, f"{sum(r['success'] for r in trials)}/{len(trials)}",
                         f"{statistics.mean(r['attempts'] for r in trials):.2f}",
                         sum(r["calls"] for r in trials), sum(r["in_tokens"] for r in trials),
                         sum(r["out_tokens"] for r in trials)])
        sections.append("Homework B  Learning from failed tests\n\n" + table(
            ["Mode", "Success", "Mean attempts used", "Calls", "Input tokens", "Output tokens"], rows))
        sections.append(prose("""
            Each mode has five runs, with at most three candidate implementations
            per run. Plain retries start fresh. Lessons mode sends the failed source
            and exact test output to a separate model call, asks for a two-sentence
            diagnosis, and includes every accumulated lesson in the next code prompt.
            Lesson-generation calls and tokens are included in the costs above.
            Mean attempts counts attempts actually used, including exhausted failures;
            inspect success separately rather than interpreting it as success time.

            Generated code runs in a separate Python process with -I, no inherited
            API credentials and a five-second timeout. It is never imported or exec'd
            in the experiment harness. Tests cover same-day, month end, year end,
            leap/ordinary years, reversed dates, invalid dates, unpadded components
            and other malformed formats. A zero exit without running the seven
            test methods is rejected. This is not an OS security sandbox.
        """))
        lessons = [(r["run"], i + 1, text) for r in b["data"] if r["mode"] == "lessons"
                   for i, text in enumerate(r["lessons"])]
        if lessons:
            sections.append("Lessons to assess against the saved source and test output:\n" +
                            "\n".join(f"run {run}, lesson {i}: {text}" for run, i, text in lessons))
            sections.append("Lesson review: all five diagnoses correctly identified the observed failure: "
                            "strptime accepted one-digit month/day components. Each proposed an explicit "
                            "format check, and each following implementation added that check and passed "
                            "all seven test methods. In these five trials, lessons succeeded in two code "
                            "attempts each, while plain retries exhausted three attempts without success. "
                            "Both used three logical model calls per trial because the lessons mode also "
                            "made a diagnostic call; its extra feedback input must be counted. This is "
                            "evidence for this task and test set, not a general guarantee about reflection.")
            sections.append("The first passing generated implementation is saved separately as "
                            "results/nights_between_verified.py for convenient inspection.")
        else:
            sections.append("No failed lessons-mode candidate generated a lesson in these runs. "
                            "There is consequently no empirical evidence here that feedback improves retries; "
                            "the mechanism is implemented and can be rerun on a harder task.")
    records = [load(name) for name in ("exp1", "exp2", "exp3", "exp4", "exp5", "exp5_sum", "homework_a", "homework_b", "date_fix")]
    completed = [r for r in records if r]
    if (RESULTS / "offline-tests.txt").exists():
        sections.append("Offline verification\n\n" + (RESULTS / "offline-tests.txt").read_text(encoding="utf-8").strip() +
                        "\nThis includes the supplied schedule/executor tests and additional checks for "
                        "exact voucher use, subprocess timeout, date cases, explicit open budgets, "
                        "interview completion/fallback and exact decimal addition. The Lab 3 harness "
                        "copy was also verified byte-for-byte against lab3/agent_core.py.")
    sections.append("Measurement notes\n\n" +
                    f"Model(s): {', '.join(sorted({r['model'] for r in completed}))}. " +
                    f"Logical calls in the latest complete sections: {sum(r['calls'] for r in completed)}. " +
                    "Counts exclude provider retry attempts; times include their wait. Output usage includes "
                    "reported thinking tokens. There is no monetary-cost estimate because provider billing "
                    "and key tier were not measured. Timing and model accuracy vary; deterministic rules, "
                    "dependency structure and the limits of mock data are the stable conclusions.")
    return "\n\n".join(sections) + "\n"


if __name__ == "__main__":
    b = load("homework_b")
    if b:
        passing = [row["code"] for run in b["data"] for row in run["rows"] if row["passed"]]
        if passing:
            (RESULTS / "nights_between_verified.py").write_text(
                '# First generated candidate that passed the Homework B tests.\n' + passing[0] + '\n',
                encoding="utf-8",
            )
    target = ROOT / "REPORT.txt"
    target.write_text(build(), encoding="utf-8")
    print(target)
