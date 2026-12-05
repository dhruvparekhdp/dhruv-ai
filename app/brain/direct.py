"""Answers that Python can settle without a model call."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from app.memory import store as memory_store

_CALC = re.compile(
    r"(?i)^\s*(?:what(?:'s| is)|calculate|compute)\s+(.+?)\s*\??\s*$"
)
_BARE = re.compile(r"^\s*[0-9(][0-9.+\-*/%()\s]*$")
_MEMORY = re.compile(
    r"(?i)^\s*what(?:'s| is) (my|the project) ([a-z][a-z0-9 _-]{0,40})\s*\??\s*$"
)
def _add(left: float, right: float) -> float:
    return left + right


def _sub(left: float, right: float) -> float:
    return left - right


def _mul(left: float, right: float) -> float:
    return left * right


def _div(left: float, right: float) -> float:
    return left / right


def _mod(left: float, right: float) -> float:
    return left % right


_OPS = {
    ast.Add: _add,
    ast.Sub: _sub,
    ast.Mult: _mul,
    ast.Div: _div,
    ast.Mod: _mod,
}


@dataclass(frozen=True)
class DirectAnswer:
    text: str
    reason: str


def direct_answer(prompt: str) -> DirectAnswer | None:
    """A calculation or one exact stored fact. Anything else returns None."""
    calculated = _calculate(prompt or "")
    if calculated is not None:
        return calculated
    return _memory(prompt or "")


def _calculate(prompt: str) -> DirectAnswer | None:
    expression = _expression(prompt)
    if expression is None:
        return None
    if len(expression) > 80:
        return DirectAnswer("I can't compute that safely.", "deterministic_calculation")
    try:
        parsed = ast.parse(expression, mode="eval")
        value = _eval(parsed)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return DirectAnswer("I can't compute that safely.", "deterministic_calculation")
    return DirectAnswer(_format(value), "deterministic_calculation")


def _expression(prompt: str) -> str | None:
    wrapped = _CALC.match(prompt)
    if wrapped is not None:
        candidate = wrapped.group(1).strip()
    elif _BARE.match(prompt) and re.search(r"[+\-*/%]", prompt):
        candidate = prompt.strip()
    else:
        return None
    if not re.fullmatch(r"[0-9.+\-*/%()\s]+", candidate):
        return None
    if not re.search(r"[+\-*/%]", candidate):
        return None
    return candidate


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _eval(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    raise ValueError("unsupported expression")


def _format(value: float) -> str:
    if value.is_integer() and abs(value) < 10**12:
        return str(int(value))
    return f"{value:.8f}".rstrip("0").rstrip(".")


def _memory(prompt: str) -> DirectAnswer | None:
    match = _MEMORY.match(prompt)
    if match is None:
        return None
    prefix = match.group(1).lower()
    key = " ".join(match.group(2).split())
    lookups: list[tuple[str, str]]
    if prefix == "the project":
        lookups = [("project", key)]
    else:
        lookups = [("user", key), ("project", key)]
        if key.lower().startswith("project ") and len(key) > len("project "):
            lookups.append(("project", key[len("project "):].strip()))
    for scope, candidate_key in lookups:
        try:
            rows = memory_store.read(scope, candidate_key)
        except Exception:  # noqa: BLE001 - a lookup failure must not invent a fact
            return None
        if len(rows) != 1:
            continue
        row = rows[0]
        if row.get("sensitivity") == "private":
            return None
        return DirectAnswer(
            f"Stored fact {row['entry_id']}: {row['value']}",
            "stored_memory",
        )
    return None
