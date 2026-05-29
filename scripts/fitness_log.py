#!/usr/bin/env python3
"""Persistence and parsing helper for gym-coach-skill."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


VALID_GOALS = {"hypertrophy", "fat_loss"}
VALID_ENVIRONMENTS = {"gym", "non_gym"}
VALID_TRAINING_MODES = {"machine", "machine_freeweight", "none"}


def data_dir() -> Path:
    return Path(os.environ.get("GYM_COACH_DATA_DIR", "~/.codex/data/gym-coach-skill")).expanduser()


def skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def profile_path() -> Path:
    return data_dir() / "profile.json"


def history_path() -> Path:
    return data_dir() / "exercise_history.json"


def sessions_dir() -> Path:
    return data_dir() / "sessions"


def session_path(session_id: str) -> Path:
    return sessions_dir() / f"{session_id}.json"


def ensure_data_dirs() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    sessions_dir().mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def emit(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def load_exercise_library() -> dict[str, Any]:
    path = skill_dir() / "references" / "exercise_library.json"
    return load_json(path, {"exercises": []})


def exercise_lookup() -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for exercise in load_exercise_library().get("exercises", []):
        keys = [exercise["id"], exercise.get("name_zh", ""), exercise.get("name_en", "")]
        keys.extend(exercise.get("aliases", []))
        for key in keys:
            if key:
                lookup[normalize_name(key)] = exercise
    return lookup


def normalize_name(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def fallback_exercise_id(name: str) -> str:
    text = normalize_name(name)
    text = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "_", text)
    return text.strip("_") or "unknown_exercise"


def resolve_exercise(name: str) -> dict[str, Any]:
    lookup = exercise_lookup()
    normalized = normalize_name(name)
    if normalized in lookup:
        return lookup[normalized]
    return {
        "id": fallback_exercise_id(name),
        "name_zh": name.strip(),
        "name_en": name.strip(),
        "aliases": [],
        "primary_muscles": [],
        "secondary_muscles": [],
        "equipment": [],
        "type": "unknown",
        "difficulty": "unknown",
        "training_modes": [],
        "environment": []
    }


def parse_weight(line: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|公斤)?", line, re.IGNORECASE)
    if not match:
        return None
    return float(match.group(1))


def parse_reps(line: str) -> list[int]:
    return [int(value) for value in re.findall(r"\d+", line)]


def normalize_weight(weight: float) -> int | float:
    return int(weight) if weight.is_integer() else weight


def parse_record_text(text: str) -> list[dict[str, Any]]:
    slash_records = parse_slash_records(text)
    if slash_records:
        return slash_records
    return parse_block_records(text)


def parse_slash_records(text: str) -> list[dict[str, Any]]:
    records = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or "/" not in line:
            continue
        parts = [part.strip() for part in line.split("/") if part.strip()]
        if len(parts) < 3:
            continue
        weight = parse_weight(parts[1])
        reps = parse_reps(" ".join(parts[2:]))
        if weight is None or not reps:
            continue
        records.append(build_result(parts[0], weight, reps))
    return records


def parse_block_records(text: str) -> list[dict[str, Any]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    records = []
    index = 0
    while index + 2 < len(lines):
        name = lines[index]
        weight = parse_weight(lines[index + 1])
        reps = parse_reps(lines[index + 2])
        if weight is None or not reps:
            index += 1
            continue
        records.append(build_result(name, weight, reps))
        index += 3
    return records


def build_result(name: str, weight: float, reps: list[int]) -> dict[str, Any]:
    exercise = resolve_exercise(name)
    clean_weight = normalize_weight(weight)
    volume = float(weight) * sum(reps)
    return {
        "exercise": exercise.get("name_en") or name.strip(),
        "exercise_id": exercise["id"],
        "name_zh": exercise.get("name_zh") or name.strip(),
        "weight": clean_weight,
        "reps": reps,
        "sets": len(reps),
        "volume": normalize_weight(volume)
    }


def load_history() -> dict[str, Any]:
    return load_json(history_path(), {"exercises": {}})


def save_history(history: dict[str, Any]) -> None:
    write_json(history_path(), history)


def append_history(session: dict[str, Any]) -> None:
    history = load_history()
    exercise_map = history.setdefault("exercises", {})
    for result in session.get("result", {}).get("exercises", []):
        exercise_id = result["exercise_id"]
        entry = exercise_map.setdefault(
            exercise_id,
            {
                "exercise": result["exercise"],
                "name_zh": result["name_zh"],
                "records": []
            },
        )
        records = entry.setdefault("records", [])
        if any(record.get("session_id") == session["session_id"] for record in records):
            continue
        records.append(
            {
                "date": session["date"],
                "session_id": session["session_id"],
                "weight": result["weight"],
                "reps": result["reps"],
                "volume": result["volume"]
            }
        )
    save_history(history)


def previous_record(exercise_id: str, session_id: str) -> dict[str, Any] | None:
    records = load_history().get("exercises", {}).get(exercise_id, {}).get("records", [])
    previous = [record for record in records if record.get("session_id") != session_id]
    return previous[-1] if previous else None


def next_suggestion(result: dict[str, Any]) -> str:
    reps = result["reps"]
    weight = float(result["weight"])
    if reps and min(reps) >= 12:
        return f"下次可尝试 {normalize_weight(weight + 2.5)}kg，目标 8-10 次。"
    if reps and min(reps) < 8:
        reduced = max(weight * 0.9, 0)
        return f"下次保持 {result['weight']}kg 降低目标次数，或降至约 {normalize_weight(round(reduced, 1))}kg。"
    return f"下次继续使用 {result['weight']}kg，目标增加总次数或提升动作稳定性。"


def build_summary(session: dict[str, Any]) -> dict[str, Any]:
    results = session.get("result", {}).get("exercises", [])
    total_volume = sum(float(result.get("volume", 0)) for result in results)
    best = max(results, key=lambda item: float(item.get("volume", 0)), default=None)
    comparisons = []
    suggestions = []
    for result in results:
        previous = previous_record(result["exercise_id"], session["session_id"])
        comparison: dict[str, Any] = {
            "exercise_id": result["exercise_id"],
            "name_zh": result["name_zh"],
            "previous": previous,
            "change_percent": None
        }
        if previous and previous.get("volume"):
            change = (float(result["volume"]) - float(previous["volume"])) / float(previous["volume"]) * 100
            comparison["change_percent"] = round(change, 1)
        comparisons.append(comparison)
        suggestions.append(
            {
                "exercise_id": result["exercise_id"],
                "name_zh": result["name_zh"],
                "suggestion": next_suggestion(result)
            }
        )
    return {
        "session_id": session["session_id"],
        "date": session["date"],
        "focus": session["focus"],
        "exercise_count": len(results),
        "total_volume": normalize_weight(total_volume),
        "best_performance": best,
        "comparisons": comparisons,
        "next_suggestions": suggestions
    }


def command_profile_get(_: argparse.Namespace) -> None:
    emit(load_json(profile_path(), {}))


def command_profile_set(args: argparse.Namespace) -> None:
    if args.goal not in VALID_GOALS:
        raise SystemExit(f"Invalid goal: {args.goal}")
    if args.environment not in VALID_ENVIRONMENTS:
        raise SystemExit(f"Invalid environment: {args.environment}")
    if args.training_mode not in VALID_TRAINING_MODES:
        raise SystemExit(f"Invalid training mode: {args.training_mode}")
    if args.environment == "non_gym" and args.training_mode != "none":
        raise SystemExit("non_gym profiles must use --training-mode none")
    if args.environment == "gym" and args.training_mode == "none":
        raise SystemExit("gym profiles must use machine or machine_freeweight")
    profile = {
        "goal": args.goal,
        "environment": args.environment,
        "training_mode": args.training_mode,
        "updated_at": now_iso()
    }
    ensure_data_dirs()
    write_json(profile_path(), profile)
    emit(profile)


def command_history_get(args: argparse.Namespace) -> None:
    exercise = resolve_exercise(args.exercise)
    entry = load_history().get("exercises", {}).get(
        exercise["id"],
        {
            "exercise": exercise.get("name_en", args.exercise),
            "name_zh": exercise.get("name_zh", args.exercise),
            "records": []
        },
    )
    emit(entry)


def make_session_id(focus: list[str]) -> str:
    base = f"{today()}-{'-'.join(focus)}"
    candidate = base
    suffix = 2
    while session_path(candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def command_session_create(args: argparse.Namespace) -> None:
    focus = [item.strip() for item in args.focus.split(",") if item.strip()]
    if not focus:
        raise SystemExit("--focus must include at least one muscle")
    try:
        plan = json.loads(args.plan_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid --plan-json: {exc}") from exc
    ensure_data_dirs()
    session = {
        "session_id": make_session_id(focus),
        "date": today(),
        "focus": focus,
        "plan": plan,
        "result": {},
        "summary": {}
    }
    write_json(session_path(session["session_id"]), session)
    emit(session)


def command_session_record(args: argparse.Namespace) -> None:
    path = session_path(args.session_id)
    if not path.exists():
        raise SystemExit(f"Session not found: {args.session_id}")
    input_path = Path(args.input_file)
    if not input_path.exists():
        raise SystemExit(f"Input file not found: {input_path}")
    results = parse_record_text(input_path.read_text(encoding="utf-8"))
    if not results:
        raise SystemExit("No workout records could be parsed")
    session = load_json(path, {})
    session["result"] = {
        "recorded_at": now_iso(),
        "exercises": results
    }
    session["summary"] = build_summary(session)
    write_json(path, session)
    append_history(session)
    emit(session["result"])


def command_session_summary(args: argparse.Namespace) -> None:
    path = session_path(args.session_id)
    if not path.exists():
        raise SystemExit(f"Session not found: {args.session_id}")
    session = load_json(path, {})
    summary = build_summary(session)
    session["summary"] = summary
    write_json(path, session)
    emit(summary)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage gym-coach-skill workout data.")
    subparsers = parser.add_subparsers(dest="area", required=True)

    profile_parser = subparsers.add_parser("profile")
    profile_sub = profile_parser.add_subparsers(dest="command", required=True)
    profile_get = profile_sub.add_parser("get")
    profile_get.set_defaults(func=command_profile_get)
    profile_set = profile_sub.add_parser("set")
    profile_set.add_argument("--goal", required=True, choices=sorted(VALID_GOALS))
    profile_set.add_argument("--environment", required=True, choices=sorted(VALID_ENVIRONMENTS))
    profile_set.add_argument("--training-mode", required=True, choices=sorted(VALID_TRAINING_MODES))
    profile_set.set_defaults(func=command_profile_set)

    history_parser = subparsers.add_parser("history")
    history_sub = history_parser.add_subparsers(dest="command", required=True)
    history_get = history_sub.add_parser("get")
    history_get.add_argument("--exercise", required=True)
    history_get.set_defaults(func=command_history_get)

    session_parser = subparsers.add_parser("session")
    session_sub = session_parser.add_subparsers(dest="command", required=True)
    session_create = session_sub.add_parser("create")
    session_create.add_argument("--focus", required=True)
    session_create.add_argument("--plan-json", required=True)
    session_create.set_defaults(func=command_session_create)
    session_record = session_sub.add_parser("record")
    session_record.add_argument("--session-id", required=True)
    session_record.add_argument("--input-file", required=True)
    session_record.set_defaults(func=command_session_record)
    session_summary = session_sub.add_parser("summary")
    session_summary.add_argument("--session-id", required=True)
    session_summary.set_defaults(func=command_session_summary)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except BrokenPipeError:
        sys.exit(1)


if __name__ == "__main__":
    main()
