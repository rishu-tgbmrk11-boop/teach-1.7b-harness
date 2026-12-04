"""The agent loop. One call to run_episode = one episode (one task, one seed)."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import openai

from . import config
from .tools import TOOL_SCHEMAS, Tools

_TOKENIZER = None


def _tok():
    global _TOKENIZER
    if _TOKENIZER is None:
        from tokenizers import Tokenizer
        _TOKENIZER = Tokenizer.from_pretrained(config.TOKENIZER)
    return _TOKENIZER


def prompt_size(messages: list[dict]) -> int:
    """The harness's own, server-independent prompt size: Qwen3 tokens of every message's content and
    every tool call's name + arguments, plus PER_MESSAGE_OVERHEAD per message, plus FIXED_OVERHEAD
    (chat template and tool definitions). Servers differ in how they report or cut long prompts, so
    the context limit is enforced on this number, before each model call."""
    texts: list[str] = []
    for m in messages:
        texts.append(m.get("content") or "")
        for tc in m.get("tool_calls") or []:
            texts.append(tc["function"]["name"] + (tc["function"]["arguments"] or ""))
    n = sum(len(e.ids) for e in _tok().encode_batch(texts, add_special_tokens=False))
    return n + config.PER_MESSAGE_OVERHEAD * len(messages) + config.FIXED_OVERHEAD


_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S)


def strip_thinking(content: str | None) -> str:
    """Remove thinking from visible text. Ollama returns thinking in `reasoning`; this also handles
    servers that leave it inline in the text."""
    text = content or ""
    text = _THINK_BLOCK.sub("", text)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    return text.strip()


class InfraError(Exception):
    """Server trouble that is not the submission's fault. Grading re-runs such episodes."""


@dataclass
class Episode:
    end_reason: str = ""             # finish | max_calls | context | time | infra_error
    finished: bool = False
    answer: str | None = None
    model_calls: int = 0
    prompt_tokens_last: int = 0
    completion_tokens_total: int = 0
    seconds: float = 0.0
    trace: list[dict] = field(default_factory=list)


def _is_context_error(e: Exception) -> bool:
    msg = str(e).lower()
    return "context length" in msg or "maximum context" in msg or "too long" in msg or "max_model_len" in msg


def _chat(client: openai.OpenAI, model: str, messages: list, seed: int, timeout: float):
    delay = 2.0
    for attempt in range(config.MAX_RETRIES + 1):
        try:
            return client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                temperature=config.TEMPERATURE,
                top_p=config.TOP_P,
                presence_penalty=config.PRESENCE_PENALTY,
                max_tokens=config.MAX_TOKENS,
                seed=seed,
                extra_body={"top_k": config.TOP_K, "min_p": config.MIN_P},
                timeout=timeout,
            )
        except openai.BadRequestError as e:
            if _is_context_error(e):
                raise
            raise InfraError(f"bad request: {e}") from e
        except openai.APITimeoutError:
            raise
        except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError) as e:
            if attempt == config.MAX_RETRIES:
                raise InfraError(f"server unavailable after retries: {e}") from e
            time.sleep(delay)
            delay = min(delay * 2, 30.0)
        except openai.APIStatusError as e:  # 401/403/404 etc.: wrong key or URL, not the submission's fault
            raise InfraError(f"server returned HTTP {e.status_code}: {e}") from e
    raise InfraError("unreachable")


def run_episode(client: openai.OpenAI, model: str, agents_md: str, instruction: str,
                host_workspace: Path, sandbox, seed: int) -> Episode:
    tools = Tools(host_workspace, sandbox)
    ep = Episode()
    messages: list[dict] = [
        {"role": "system", "content": agents_md},
        {"role": "user", "content": config.TASK_TEMPLATE.format(instruction=instruction)},
    ]
    start = time.monotonic()

    def elapsed() -> float:
        return time.monotonic() - start

    def end(reason: str) -> Episode:
        ep.end_reason = reason
        ep.seconds = round(elapsed(), 2)
        ep.trace.append({"end": reason, "finished": ep.finished, "answer": ep.answer,
                         "model_calls": ep.model_calls, "completion_tokens_total": ep.completion_tokens_total,
                         "seconds": ep.seconds})
        return ep

    while True:
        if ep.model_calls >= config.MAX_MODEL_CALLS:
            return end("max_calls")
        remaining = config.EPISODE_SECONDS - elapsed()
        if remaining <= 0:
            return end("time")
        size = prompt_size(messages)
        if size > config.MAX_PROMPT_TOKENS:
            ep.trace.append({"context_exceeded": size})
            return end("context")

        try:
            resp = _chat(client, model, messages, seed, timeout=remaining)
        except openai.BadRequestError:
            return end("context")
        except openai.APITimeoutError:
            return end("time")
        except InfraError as e:
            ep.trace.append({"infra_error": str(e)})
            return end("infra_error")

        ep.model_calls += 1
        usage = resp.usage
        if usage is not None:
            ep.prompt_tokens_last = usage.prompt_tokens or 0
            ep.completion_tokens_total += usage.completion_tokens or 0
        msg = resp.choices[0].message
        reasoning = getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)
        content = strip_thinking(msg.content)
        tool_calls = msg.tool_calls or []

        step = {"call": ep.model_calls, "t": round(elapsed(), 2),
                "prompt_tokens": usage.prompt_tokens if usage else None,
                "completion_tokens": usage.completion_tokens if usage else None,
                "finish_reason": resp.choices[0].finish_reason,
                "reasoning": reasoning, "content": content, "tool_calls": []}
        ep.trace.append(step)

        assistant: dict = {"role": "assistant", "content": content}
        if tool_calls:
            assistant["tool_calls"] = [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in tool_calls]
        messages.append(assistant)

        if not tool_calls:
            messages.append({"role": "user", "content": config.NO_TOOL_CALL_MESSAGE})
            step["nudged"] = True
            continue

        for tc in tool_calls:
            if elapsed() > config.EPISODE_SECONDS:
                return end("time")
            result, finished, answer = tools.call(tc.function.name, tc.function.arguments)
            step["tool_calls"].append({"name": tc.function.name, "arguments": tc.function.arguments,
                                       "result": result})
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            if finished:
                ep.finished = True
                ep.answer = answer
                return end("finish")


def write_trace(ep: Episode, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for row in ep.trace:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
