"""Deterministic, subprocess-isolated timeline auditing for AlibiTrace."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from itertools import combinations
from typing import Sequence

from pydantic import ValidationError

from models import TimelineAuditResult, TimelineConflict, TimelineEvent


class SandboxExecutionError(RuntimeError):
    """Raised when the isolated deterministic audit cannot return a result."""


def _parse_time_interval(value: str) -> tuple[datetime, datetime] | None:
    """Parse an explicit timestamp or interval without inferring missing times."""
    candidate = value.strip()
    if not candidate or candidate.casefold() == "unknown":
        return None

    interval_match = re.fullmatch(r"(.+?)\s+(?:through|to)\s+(.+)", candidate, re.IGNORECASE)
    pieces = (interval_match.group(1).strip(), interval_match.group(2).strip()) if interval_match else (candidate, candidate)
    formats = ("%Y-%m-%d %H:%M", "%Y-%m-%d %I:%M %p", "%B %d, %Y %I:%M %p")
    parsed: list[datetime] = []
    for piece in pieces:
        normalized = piece.strip().replace("Z", "+00:00")
        try:
            parsed_value = datetime.fromisoformat(normalized)
        except ValueError:
            parsed_value = None
        if parsed_value is not None:
            parsed.append(parsed_value)
            continue
        for date_format in formats:
            try:
                parsed.append(datetime.strptime(piece, date_format))
                break
            except ValueError:
                continue
        else:
            return None
    if len(parsed) != 2 or parsed[1] < parsed[0]:
        return None
    return parsed[0], parsed[1]


def _audit_timeline(events: Sequence[TimelineEvent]) -> TimelineAuditResult:
    """Compare explicit times and locations without any language-model output."""
    intervals: dict[int, tuple[datetime, datetime]] = {}
    warnings: list[str] = []
    for index, event in enumerate(events):
        interval = _parse_time_interval(event.time)
        if interval is None:
            warnings.append(f"No auditable timestamp for event EVT-{index + 1:03d} (source {event.source_id}).")
        else:
            intervals[index] = interval

    conflicts: list[TimelineConflict] = []
    for first_index, second_index in combinations(range(len(events)), 2):
        first = events[first_index]
        second = events[second_index]
        if first.actor.casefold() == "unknown" or first.actor.casefold() != second.actor.casefold():
            continue
        first_interval = intervals.get(first_index)
        second_interval = intervals.get(second_index)
        if first_interval is None or second_interval is None:
            continue
        first_location = first.location.strip().casefold()
        second_location = second.location.strip().casefold()
        if not first_location or first_location == "unknown" or not second_location or second_location == "unknown":
            continue
        if first_location == second_location:
            continue
        try:
            overlaps = first_interval[0] <= second_interval[1] and second_interval[0] <= first_interval[1]
        except TypeError:
            warnings.append(
                f"Cannot compare timezone-aware and unspecified times for {first.source_id} and {second.source_id}."
            )
            continue
        if overlaps:
            conflicts.append(
                TimelineConflict(
                    actor=first.actor,
                    event_ids=[f"EVT-{first_index + 1:03d}", f"EVT-{second_index + 1:03d}"],
                    locations=[first.location, second.location],
                    source_ids=[first.source_id, second.source_id],
                    reason="The explicit source times overlap while the recorded locations differ.",
                )
            )
    return TimelineAuditResult(
        passed=not conflicts,
        conflicts=conflicts,
        warnings=warnings,
        events_examined=len(events),
        backend="deterministic-local",
        sandbox_api_key_configured=bool(os.environ.get("SANDCOVERY_API_KEY")),
    )


def verify_timeline_in_sandbox(
    events: Sequence[TimelineEvent],
    timeout_seconds: float = 10.0,
    api_key: str | None = None,
) -> TimelineAuditResult:
    """Run the deterministic audit in a separate Python process with a timeout."""
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero.")
    payload = json.dumps([event.model_dump(mode="json") for event in events])
    environment = os.environ.copy()
    if api_key:
        environment["SANDCOVERY_API_KEY"] = api_key
    try:
        completed = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--worker"],
            input=payload,
            capture_output=True,
            check=False,
            encoding="utf-8",
            timeout=timeout_seconds,
            env=environment,
        )
    except subprocess.TimeoutExpired as error:
        raise SandboxExecutionError(
            f"Timeline audit exceeded its {timeout_seconds:g}-second limit."
        ) from error
    except OSError as error:
        raise SandboxExecutionError(f"Unable to start the timeline audit worker: {error}") from error

    if completed.returncode != 0:
        detail = completed.stderr.strip() or "The worker exited without diagnostic output."
        raise SandboxExecutionError(f"Timeline audit worker failed: {detail}")
    try:
        return TimelineAuditResult.model_validate_json(completed.stdout)
    except (ValidationError, ValueError) as error:
        raise SandboxExecutionError("Timeline audit worker returned an invalid result.") from error


def _run_worker() -> int:
    """Validate worker input and print one JSON result for the parent process."""
    try:
        raw_events = json.load(sys.stdin)
        if not isinstance(raw_events, list):
            raise ValueError("Worker input must be a JSON list.")
        events = [TimelineEvent.model_validate(item) for item in raw_events]
        result = _audit_timeline(events)
    except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as error:
        print(f"Invalid timeline worker input: {error}", file=sys.stderr)
        return 2
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--worker":
        raise SystemExit(_run_worker())
    print("Use verify_timeline_in_sandbox() from the application or MCP server.", file=sys.stderr)
    raise SystemExit(2)
