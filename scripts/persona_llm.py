#!/usr/bin/env python3
"""Manage skill-local personas and call llm without tools or logging."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]
PERSONA_DIR = SKILL_ROOT / "personas"
INDEX_PATH = PERSONA_DIR / "index.json"
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def config_path() -> Path:
    override = os.environ.get("LLM_PERSONA_CONFIG")
    if override:
        return Path(override).expanduser()
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "llm-persona" / "config.json"


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as ex:
        raise ValueError(f"Invalid JSON in {path}: {ex}") from ex


def write_json(path: Path, value: Any, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False, indent=2, sort_keys=True)
            output.write("\n")
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def fail(message: str, code: int = 2) -> int:
    print(message, file=sys.stderr)
    return code


def llm_path() -> str | None:
    return shutil.which("llm")


def llm_capture(*args: str) -> subprocess.CompletedProcess[str]:
    executable = llm_path()
    if not executable:
        raise FileNotFoundError("llm")
    return subprocess.run(
        [executable, *args],
        check=False,
        capture_output=True,
        text=True,
    )


def model_available(model: str) -> bool:
    if not model.strip():
        return False
    try:
        result = llm_capture("models", "list", "-m", model)
    except FileNotFoundError:
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def load_index() -> dict[str, Any]:
    index = read_json(INDEX_PATH, {"version": 1, "personas": {}})
    if index.get("version") != 1 or not isinstance(index.get("personas"), dict):
        raise ValueError(f"Unsupported persona index format in {INDEX_PATH}")
    return index


def persona_record(persona_id: str) -> tuple[dict[str, Any], Path]:
    index = load_index()
    record = index["personas"].get(persona_id)
    if not isinstance(record, dict):
        raise KeyError(persona_id)
    filename = record.get("file")
    if not isinstance(filename, str) or Path(filename).name != filename:
        raise ValueError(f"Unsafe persona file entry for {persona_id}")
    path = PERSONA_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(path)
    return record, path


def cmd_doctor(args: argparse.Namespace) -> int:
    executable = llm_path()
    config = read_json(config_path(), {})
    preferred = config.get("default_model") if isinstance(config, dict) else None
    preferred = preferred if isinstance(preferred, str) and preferred else None
    version = None
    if executable:
        result = llm_capture("--version")
        if result.returncode == 0:
            version = result.stdout.strip()
    available = bool(preferred and executable and model_available(preferred))
    if not executable:
        action = "configure_llm"
    elif not preferred:
        action = "select_model"
    elif not available:
        action = "replace_unavailable_model"
    else:
        action = "ready"
    status = {
        "action": action,
        "config_path": str(config_path()),
        "llm_found": bool(executable),
        "llm_version": version,
        "persona_count": len(load_index()["personas"]),
        "preferred_model": preferred,
        "preferred_model_available": available,
        "ready": action == "ready",
    }
    if args.json:
        print(json.dumps(status, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for key, value in status.items():
            print(f"{key}: {value}")
    return 0


def cmd_models(_args: argparse.Namespace) -> int:
    if not llm_path():
        return fail("LLM_NOT_CONFIGURED: Install and configure the llm CLI first.")
    result = llm_capture("models", "list")
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def cmd_model_get(_args: argparse.Namespace) -> int:
    config = read_json(config_path(), {})
    preferred = config.get("default_model") if isinstance(config, dict) else None
    if not isinstance(preferred, str) or not preferred:
        return fail(
            "MODEL_SELECTION_REQUIRED: No persistent model preference is configured."
        )
    print(preferred)
    return 0


def cmd_model_set(args: argparse.Namespace) -> int:
    if not llm_path():
        return fail("LLM_NOT_CONFIGURED: Install and configure the llm CLI first.")
    if not model_available(args.model):
        return fail(f"MODEL_NOT_AVAILABLE: {args.model}")
    write_json(config_path(), {"default_model": args.model}, 0o600)
    print(f"Saved default model: {args.model}")
    return 0


def cmd_model_clear(_args: argparse.Namespace) -> int:
    write_json(config_path(), {}, 0o600)
    print("Cleared default model.")
    return 0


def cmd_personas_list(args: argparse.Namespace) -> int:
    personas = load_index()["personas"]
    if args.json:
        print(json.dumps(personas, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    for persona_id, record in sorted(personas.items()):
        label = record.get("label", persona_id)
        description = record.get("description", "")
        print(f"{persona_id}\t{label}\t{description}")
    return 0


def cmd_personas_show(args: argparse.Namespace) -> int:
    try:
        record, path = persona_record(args.persona_id)
    except (KeyError, ValueError, FileNotFoundError) as ex:
        return fail(f"PERSONA_NOT_AVAILABLE: {args.persona_id} ({ex})")
    if args.json:
        value = dict(record)
        value["prompt"] = path.read_text(encoding="utf-8")
        print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"id: {args.persona_id}")
        for key in ("label", "description", "source_url", "license"):
            if record.get(key):
                print(f"{key}: {record[key]}")
        print("\n--- system prompt ---\n")
        print(path.read_text(encoding="utf-8"), end="")
    return 0


def cmd_personas_add(args: argparse.Namespace) -> int:
    if not ID_RE.fullmatch(args.persona_id) or len(args.persona_id) > 64:
        return fail("INVALID_PERSONA_ID: Use kebab-case with at most 64 characters.")
    source = Path(args.prompt_file).expanduser().resolve()
    if not source.is_file():
        return fail(f"PROMPT_FILE_NOT_FOUND: {source}")
    try:
        prompt = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as ex:
        return fail(f"PROMPT_FILE_UNREADABLE: {ex}")
    if not prompt.strip():
        return fail("EMPTY_PERSONA_PROMPT: The prompt file is empty.")

    index = load_index()
    existing = index["personas"].get(args.persona_id)
    if existing and not args.replace:
        return fail(f"PERSONA_EXISTS: {args.persona_id}; pass --replace after approval.")

    target = PERSONA_DIR / f"{args.persona_id}.md"
    target.write_text(prompt.rstrip() + "\n", encoding="utf-8")
    index["personas"][args.persona_id] = {
        "description": args.description,
        "file": target.name,
        "label": args.label,
        "license": args.license,
        "source_url": args.source_url,
    }
    write_json(INDEX_PATH, index, 0o644)
    print(f"Added persona: {args.persona_id}")
    return 0


def cmd_personas_remove(args: argparse.Namespace) -> int:
    if not args.yes:
        return fail("CONFIRMATION_REQUIRED: Pass --yes after explicit user approval.")
    index = load_index()
    record = index["personas"].get(args.persona_id)
    if not isinstance(record, dict):
        return fail(f"PERSONA_NOT_AVAILABLE: {args.persona_id}")
    filename = record.get("file")
    if not isinstance(filename, str) or Path(filename).name != filename:
        return fail(f"UNSAFE_PERSONA_ENTRY: {args.persona_id}")
    path = PERSONA_DIR / filename
    if path.exists():
        path.unlink()
    del index["personas"][args.persona_id]
    write_json(INDEX_PATH, index, 0o644)
    print(f"Removed persona: {args.persona_id}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    executable = llm_path()
    if not executable:
        return fail("LLM_NOT_CONFIGURED: Install and configure the llm CLI first.")
    try:
        _record, prompt_path = persona_record(args.persona_id)
    except (KeyError, ValueError, FileNotFoundError) as ex:
        return fail(f"PERSONA_NOT_AVAILABLE: {args.persona_id} ({ex})")

    config = read_json(config_path(), {})
    preferred = config.get("default_model") if isinstance(config, dict) else None
    model = args.model or preferred
    if not isinstance(model, str) or not model:
        return fail(
            "MODEL_SELECTION_REQUIRED: Choose --model for this call or save a default."
        )
    if not model_available(model):
        return fail(f"MODEL_NOT_AVAILABLE: {model}")

    prompt = args.prompt
    if prompt is None and not sys.stdin.isatty():
        prompt = sys.stdin.read()
    if not prompt or not prompt.strip():
        return fail("PROMPT_REQUIRED: Provide a prompt argument or pipe it on stdin.")

    references: list[str] = []
    for raw_path in args.ref:
        path = Path(raw_path).expanduser().resolve()
        if not path.is_file():
            return fail(f"REFERENCE_NOT_FOUND: {path}")
        references.append(str(path))

    system_prompt = prompt_path.read_text(encoding="utf-8")
    command = [
        executable,
        "prompt",
        "-n",
        "-m",
        model,
        "-s",
        system_prompt,
    ]
    for reference in references:
        command.extend(["-f", reference])
    command.append(prompt)
    return subprocess.call(command)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run skill-local personas through llm without tools or logging."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor = subparsers.add_parser("doctor", help="Check llm and model preference state.")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=cmd_doctor)

    models = subparsers.add_parser("models", help="List models known to llm.")
    models.set_defaults(func=cmd_models)

    model = subparsers.add_parser("model", help="Manage the persistent model preference.")
    model_subparsers = model.add_subparsers(dest="model_command", required=True)
    model_get = model_subparsers.add_parser("get")
    model_get.set_defaults(func=cmd_model_get)
    model_set = model_subparsers.add_parser("set")
    model_set.add_argument("model")
    model_set.set_defaults(func=cmd_model_set)
    model_clear = model_subparsers.add_parser("clear")
    model_clear.set_defaults(func=cmd_model_clear)

    personas = subparsers.add_parser("personas", help="Manage skill-local personas.")
    persona_subparsers = personas.add_subparsers(dest="persona_command", required=True)
    persona_list = persona_subparsers.add_parser("list")
    persona_list.add_argument("--json", action="store_true")
    persona_list.set_defaults(func=cmd_personas_list)
    persona_show = persona_subparsers.add_parser("show")
    persona_show.add_argument("persona_id")
    persona_show.add_argument("--json", action="store_true")
    persona_show.set_defaults(func=cmd_personas_show)
    persona_add = persona_subparsers.add_parser("add")
    persona_add.add_argument("persona_id")
    persona_add.add_argument("prompt_file")
    persona_add.add_argument("--label", required=True)
    persona_add.add_argument("--description", default="")
    persona_add.add_argument("--source-url", default="local")
    persona_add.add_argument("--license", default="private-local")
    persona_add.add_argument("--replace", action="store_true")
    persona_add.set_defaults(func=cmd_personas_add)
    persona_remove = persona_subparsers.add_parser("remove")
    persona_remove.add_argument("persona_id")
    persona_remove.add_argument("--yes", action="store_true")
    persona_remove.set_defaults(func=cmd_personas_remove)

    run = subparsers.add_parser("run", help="Run a persona using llm.")
    run.add_argument("persona_id")
    run.add_argument("prompt", nargs="?")
    run.add_argument("--model")
    run.add_argument("--ref", action="append", default=[])
    run.set_defaults(func=cmd_run)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except ValueError as ex:
        return fail(f"CONFIGURATION_ERROR: {ex}")


if __name__ == "__main__":
    raise SystemExit(main())
