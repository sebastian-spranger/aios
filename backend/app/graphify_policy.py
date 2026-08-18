"""Cost policy for routing graphify's semantic stages through DeepSeek."""

from __future__ import annotations

from collections.abc import Sequence

SEMANTIC_COMMANDS = {"extract", "label", "cluster-only"}


def command_uses_llm(args: Sequence[str]) -> bool:
    if not args or args[0] not in SEMANTIC_COMMANDS:
        return False
    if args[0] == "extract" and "--code-only" in args:
        return False
    if args[0] == "cluster-only" and "--no-label" in args:
        return False
    return True


def _without_option(args: Sequence[str], option: str) -> list[str]:
    cleaned: list[str] = []
    index = 0
    while index < len(args):
        value = args[index]
        if value == option:
            index += 2
            continue
        if value.startswith(f"{option}="):
            index += 1
            continue
        cleaned.append(value)
        index += 1
    return cleaned


def apply_deepseek_policy(args: Sequence[str]) -> list[str]:
    routed = list(args)
    if not command_uses_llm(routed):
        return routed
    routed = _without_option(routed, "--backend")
    routed = _without_option(routed, "--model")
    routed.extend(("--backend=deepseek", "--model=deepseek-chat"))
    return routed
