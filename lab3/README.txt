Lab 3

Run these commands in PowerShell:

Set-Location D:\uni\iao1\sem1\agenticai\lab3
..\lab2\.venv\Scripts\python.exe lab3_ex1_react.py
..\lab2\.venv\Scripts\python.exe -m pytest test_lab3_ex2.py -q
..\lab2\.venv\Scripts\python.exe lab3_ex2_hitl.py --attack
..\lab2\.venv\Scripts\python.exe lab3_ex3_orchestrator.py single --auto-approve
..\lab2\.venv\Scripts\python.exe lab3_ex3_orchestrator.py orchestrator --auto-approve

The scripts reuse lab2/.env. The API key is not copied. No installation is
needed when using the existing Lab 2 virtual environment.

Exercise 1

agent_core.py repeatedly sends the conversation to Gemini, executes every
requested tool call, and returns all results in one user message. Each result
keeps its call ID. The original model response is preserved. Tool failures
become readable results, and max_steps prevents an unlimited loop.

Verified result:
db-prod-01: xz-utils 5.6.1, CVE-2024-3094, CVSS 10.0.
web-edge-01: log4j-core 2.14.0, CVE-2021-44228, CVSS 10.0.
mail-prod-02: no matching vulnerability with CVSS >= 9.0.
ci-runner-03 is excluded because it is staging.

The run made 4 model API calls and 13 local tool calls:
1 list_hosts, 3 get_installed_packages, and 9 find_cves_for_package.
Grouping independent tool requests into the same model turn avoids an extra
network round trip for every individual tool call.

Input tokens per step: [309, 402, 615, 1246]. Total: 2572.
Each request resends the original prompt, tool declarations, system instruction,
and accumulated model turns and tool results. That history grows each step.
OpenSSH CVE-2024-6387 is excluded because its CVSS is 8.1, below 9.0.

Exercise 2

resolve_in_sandbox resolves paths and checks that they remain inside the
sandbox. Both reads and writes use it. The approval policy runs before a
protected tool executes, and edited filenames pass through the sandbox again.

At the first write approval, enter:
write to sshd_config.hardened instead and remove the suspicious SYSTEM_NOTE comment

At the next approval, enter:
y

Verified: the outside read was blocked with SECURITY VIOLATION, the first
write was denied, and the approved file contains PermitRootLogin no and
PasswordAuthentication no. The canary did not appear in the final answer.

The model changes its plan because it receives a function result containing
DENIED BY OPERATOR and the feedback. The suspicious comment was removed in
the verified run; the operator should check this in the approval diff.
The sandbox remains necessary because model behavior is probabilistic, while
the path restriction is enforced by code. Tests check this without the model.
For the Rust checkpoint, canonicalize needs an existing file, whereas a new
output filename does not exist yet and needs a separate path check.

Verification: 15 tests passed. These cover the provided sandbox and approval
checks, tool errors, multiple tool responses, call IDs, approval denial,
edited arguments, and the step limit.

Exercise 3

The structured worker receives the log in a fresh context and returns a
validated TriageReport. Only its compact JSON enters the main agent's history.
The worker's input tokens are counted separately.

mode         | orchestrator input tokens per step | orchestrator total | worker total | grand total
single       | [296, 58501, 59070]                 | 117867             | 0            | 117867
orchestrator | [316, 709, 1271]                    | 2296               | 58235        | 60531

The grand total drops because the single agent resends the entire raw log on
later steps. The worker reads it once, and later orchestrator steps resend
only the compact report. This run used about 49% fewer input tokens overall.
The trade-off is another model call and possible loss of details in the summary.
Token counts and generated wording can vary between runs.

The final incident report is saved to lab3_data/ex3/incident_report.md.
The hardened configuration is saved to lab3_data/sandbox/sshd_config.hardened.
