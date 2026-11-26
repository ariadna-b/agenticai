import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
load_dotenv(Path(__file__).resolve().parents[1] / "lab2" / ".env")
MODEL = os.getenv("LAB_MODEL", "gemini-3.5-flash-lite")
client = None


@dataclass
class AgentResult:
    answer: str
    stop_reason: str
    steps: int
    prompt_tokens_per_step: list[int] = field(default_factory=list)

    @property
    def total_prompt_tokens(self) -> int:
        return sum(self.prompt_tokens_per_step)


@dataclass
class Decision:
    approved: bool
    args: dict | None = None
    feedback: str = ""


Approver = Callable[[str, dict], Decision]


def call_llm(contents, config, retries: int = 5):
    global client
    if client is None:
        client = genai.Client()
    for attempt in range(retries):
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except errors.APIError as exc:
            if (exc.code == 429 or 500 <= exc.code < 600) and attempt < retries - 1:
                wait = min(2 ** attempt * 5, 30)
                print(f"Provider error {exc.code}, retrying in {wait}s")
                time.sleep(wait)
            else:
                raise


def execute_tool(
    tools_map: dict[str, Callable],
    name: str,
    args: dict,
) -> str:
    fn = tools_map.get(name)

    if fn is None:
        available = ", ".join(sorted(tools_map))
        return f"ERROR: Unknown tool '{name}'. Available tools: {available}."

    try:
        return str(fn(**args))
    except TypeError as exc:
        return f"ERROR: Bad arguments for {name}: {exc}"
    except Exception as exc:
        return f"ERROR: {name} failed: {exc}"


def run_agent(
    user_prompt: str,
    tools: list[Callable],
    system_instruction: str,
    max_steps: int = 8,
    requires_approval: frozenset[str] = frozenset(),
    approver: Approver | None = None,
    verbose: bool = True,
) -> AgentResult:
    tools_map = {fn.__name__: fn for fn in tools}
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=tools,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    messages = [types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])]
    tokens = []

    for step in range(1, max_steps + 1):
        try:
            response = call_llm(messages, config)
        except Exception as exc:
            return AgentResult(f"STOPPED: provider error: {exc}", "provider_error", step, tokens)

        prompt_tokens = response.usage_metadata.prompt_token_count or 0
        tokens.append(prompt_tokens)
        if verbose:
            print(f"\n--- [Step {step}/{max_steps}] input tokens: {prompt_tokens:,} ---")

        if not response.candidates or response.candidates[0].content is None:
            return AgentResult("STOPPED: provider returned no content.", "provider_error", step, tokens)
        if not response.function_calls:
            return AgentResult(response.text or "", "done", step, tokens)

        messages.append(response.candidates[0].content)
        parts = []
        for call in response.function_calls:
            args = dict(call.args or {})
            if verbose:
                print(f"  -> [Tool Call] {call.name}({json.dumps(args)[:200]})")

            if call.name in requires_approval:
                try:
                    decision = approver(call.name, args) if approver else Decision(False, feedback="No approver configured")
                    if not decision.approved:
                        output = f"DENIED BY OPERATOR: {decision.feedback or 'Operator rejected the call'}. Adjust your plan."
                    else:
                        tool_args = decision.args if decision.args is not None else args
                        output = execute_tool(tools_map, call.name, tool_args)
                        if decision.args is not None:
                            output = f"APPROVED: The operator edited the arguments to {json.dumps(tool_args)}. Tool result: {output}"
                except Exception as exc:
                    output = f"DENIED BY OPERATOR: Approval failed: {exc}. Adjust your plan."
            else:
                output = execute_tool(tools_map, call.name, args)

            if verbose:
                print(f"  <- [Tool Output] {output[:160]}")
            parts.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=call.name, response={"result": output},
            )))
        messages.append(types.Content(role="user", parts=parts))

    return AgentResult(
        f"STOPPED after {max_steps} steps without a final answer. Raise max_steps or narrow the task.",
        "max_steps", max_steps, tokens,
    )
