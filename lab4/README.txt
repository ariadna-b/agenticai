Lab 4 Python submission

REPORT.txt contains the proposal, measured tables, checkpoint answers, final
architecture, homework comparisons and limitations. results/ contains the raw
JSON data, full transcripts and model-call logs used to write the report.
The Rust files are the original alternative-track starters. This submission
completes the Python track only.

Run from PowerShell in D:\uni\iao1\sem1\agenticai:

  .\lab2\.venv\Scripts\python.exe -m pytest lab4/python -q
  .\lab2\.venv\Scripts\python.exe -u lab4/python/run_lab4.py --resume
  .\lab2\.venv\Scripts\python.exe lab4/python/write_report.py

The runner skips existing completed JSON sections with --resume. To repeat a
section deliberately, specify it without --resume, for example:

  .\lab2\.venv\Scripts\python.exe -u lab4/python/run_lab4.py exp2 exp4

Repeated calls append to *_calls.jsonl for audit; the section's JSON and
transcript describe its latest complete run. Token totals in each section JSON
refer to that complete run, rather than earlier unsuccessful invocations.

For individual interactive scripts, change to lab4\python and use:

  ..\..\lab2\.venv\Scripts\python.exe exp3_interview.py
  ..\..\lab2\.venv\Scripts\python.exe exp3_interview.py --simulate
  ..\..\lab2\.venv\Scripts\python.exe exp5_tools.py --runs 3
  ..\..\lab2\.venv\Scripts\python.exe exp5_tools.py loop 3 --sum --runs 3
  ..\..\lab2\.venv\Scripts\python.exe homework_a_vouchers.py --runs 5
  ..\..\lab2\.venv\Scripts\python.exe homework_b_lessons.py --runs 5

The scripts load lab2/.env without copying or printing the API key. Existing
environment variables and a nearer .env take priority. The existing Lab 2
environment has the dependencies; requirements.txt lists them for a fresh setup.
Clients are created on the first model call, so offline tests need no API key.
LAB_MODEL and LAB_TIMEOUT override the configured model and request timeout.

The Lab 3 agent harness is copied unchanged into python/agent_core.py.
run_lab4.py instruments its model-call boundary for measured runs, sharing the
Lab 4 retry/timeout policy. Standalone exp5_tools.py uses its original policy.
Call counts are logical model requests and exclude provider retry attempts.
Per-call times include the provider wait/retry time.

The personal interview uses the user's answers supplied in chat: Iasi to
Vancouver, 27 December 2026 to 3 January 2027, two travelers, open budget,
Supernatural convention, filming locations and city sights. The user confirmed
the year and return date. This lab does not verify event or booking availability.

Homework B runs generated date functions in a separate Python process, with
isolated interpreter flags, no inherited API credentials, and a timeout. This
is a process boundary for this experiment, not an OS security sandbox for
untrusted programs. Seven test methods cover the required cases and several
malformed-date subcases. Candidate source and test output are retained in JSON.

Course instructions:
https://gdt050579.github.io/agenticai_course_fii/labs/lab-4.html
