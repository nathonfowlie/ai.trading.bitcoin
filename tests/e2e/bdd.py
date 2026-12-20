"""A minimal, dependency-free BDD harness for the end-to-end suite.

Scenarios are written Gherkin-style (``Scenario:`` / ``Given`` / ``When`` /
``Then`` / ``And`` lines).  :func:`run_scenario` parses the text and
dispatches every line to a step function registered with the :func:`given`,
:func:`when` or :func:`then` decorator.  Steps are plain functions taking a
shared ``context`` dict plus any named regex capture groups.

Deliberately tiny: the repo rule is that the test toolchain stays
*stdlib + pytest* — no pytest-bdd, no gherkin parser dependency.  Keyword
matching is case-insensitive; step patterns are matched with
``re.fullmatch`` against the text following the keyword.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

__all__ = ["given", "when", "then", "run_scenario", "parse_scenario", "StepNotFound"]


class StepNotFound(Exception):
    """Raised when no registered step matches a scenario line."""


@dataclass
class _Step:
    keyword: str  # "given" | "when" | "then"
    pattern: "re.Pattern[str]"
    func: Callable[..., None]


_STEPS: list[_Step] = []

_START_KEYWORDS = ("given", "when", "then")
_CONTINUE_KEYWORDS = ("and", "but")


def _register(keyword: str, pattern: str) -> Callable:
    def decorator(func):
        _STEPS.append(_Step(keyword, re.compile(pattern), func))
        return func

    return decorator


def given(pattern: str):
    """Register a step function for ``Given <pattern>`` lines."""
    return _register("given", pattern)


def when(pattern: str):
    """Register a step function for ``When <pattern>`` lines."""
    return _register("when", pattern)


def then(pattern: str):
    """Register a step function for ``Then <pattern>`` lines."""
    return _register("then", pattern)


def parse_scenario(text: str) -> list[tuple[str, str]]:
    """Parse Gherkin-ish scenario text into ``(keyword, step_text)`` pairs.

    ``Scenario:`` opens the scenario (its title is not a step).  Blank lines
    and ``#`` comments are ignored.  ``And``/``But`` continue with the last
    Given/When/Then keyword.
    """
    steps: list[tuple[str, str]] = []
    keyword: str | None = None
    seen_scenario = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head, _, rest = line.partition(" ")
        word = head.lower().rstrip(":")
        if word == "scenario":
            seen_scenario = True
            keyword = None
            continue
        if word in _START_KEYWORDS:
            keyword = word
        elif word in _CONTINUE_KEYWORDS:
            if keyword is None:
                raise ValueError(f"'{word}' without a preceding Given/When/Then: {line!r}")
        else:
            raise ValueError(f"not a Gherkin line: {line!r}")
        steps.append((keyword or "", rest.strip()))
    if not seen_scenario:
        raise ValueError("scenario text has no 'Scenario:' line")
    if not steps:
        raise ValueError("scenario has no steps")
    return steps


def run_scenario(text: str, **context) -> dict:
    """Run a Gherkin-ish scenario; return the shared context dict.

    Every line is matched against the steps registered for its keyword
    (``re.fullmatch``); the first match runs with the context dict plus the
    pattern's named groups.  Raises :class:`StepNotFound` if a line matches
    nothing.
    """
    ctx = dict(context)
    for keyword, step_text in parse_scenario(text):
        for step in _STEPS:
            if step.keyword != keyword:
                continue
            match = step.pattern.fullmatch(step_text)
            if match is None:
                continue
            step.func(ctx, **match.groupdict())
            break
        else:
            raise StepNotFound(f"no step matches '{keyword} {step_text}'")
    return ctx
