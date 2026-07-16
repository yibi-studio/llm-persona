---
name: llm-persona
description: Manage and run skill-local persona system prompts through the Datasette llm CLI with an explicitly selected model, an optional persistent model preference, no model tools, no response logging, and direct local Markdown/text references. Use when the user asks for a non-assistant persona, character voice, role-based answer, persona library management, or a separate tool-free LLM call that can still read local reference files.
---

# LLM Persona

Run a separate model as a persona without giving it Codex, MCP, shell, or other tools. Keep personas in this skill and pass authorized local references directly through `llm` fragments.

## Required Workflow

Set the runner path once:

```bash
RUNNER="$HOME/.codex/skills/llm-persona/scripts/persona_llm.py"
```

1. Check readiness before the first call:

   ```bash
   python3 "$RUNNER" doctor --json
   ```

2. If `llm_found` is false, tell the user that `llm` must be installed and configured. Do not install software, create keys, or change an upstream without explicit approval.

3. If `action` is `select_model`, run `python3 "$RUNNER" models`, ask the user which model to use, and ask whether to save it as the persistent default. Do not guess or call a model before the answer.

4. For a persistent choice, run `python3 "$RUNNER" model set <model-or-alias>`. For a one-off choice, pass `--model <model-or-alias>` only to `run`.

5. If the requested persona is unclear, run `python3 "$RUNNER" personas list` and ask the user to choose. Otherwise use the named persona directly.

6. Pass the user's prompt verbatim. Put persona complexity in the persona file; do not append style, length, structure, or concept instructions unless the user requested them.

7. Run:

   ```bash
   python3 "$RUNNER" run <persona-id> '<exact user prompt>' [--model <model>] [--ref <local-file> ...]
   ```

8. Relay the response as generated. If the model or upstream returns an error, preserve the exact error and stop instead of guessing alternate model names or credentials.

## Model Preference

Use these commands:

```bash
python3 "$RUNNER" models
python3 "$RUNNER" model get
python3 "$RUNNER" model set metana-deepseek
python3 "$RUNNER" model clear
```

The persistent preference contains only a model ID or alias and defaults to `~/.config/llm-persona/config.json`. Never store API keys in this skill or its preference file.

When a saved model is missing from the current `llm` registry, tell the user it is unavailable and request a new choice. Do not silently fall back.

## Local References

Use repeated `--ref` options for local Markdown or text files:

```bash
python3 "$RUNNER" run my-persona '判断这份材料里的真实冲突。' \
  --ref ./brief.md --ref ./interviews.md
```

The runner maps each file to `llm -f`. Prefer this path over reading a long document into the main agent context and concatenating it into the prompt. Only pass files the user placed in scope. The runner rejects URLs and missing paths.

## Persona Management

List or inspect the skill-local library:

```bash
python3 "$RUNNER" personas list
python3 "$RUNNER" personas show my-persona
```

Import a reviewed raw system-prompt file:

```bash
python3 "$RUNNER" personas add <persona-id> <prompt-file> \
  --label '<display name>' --description '<short description>' \
  --source-url '<source URL>' --license '<SPDX or local>'
```

Use `--replace` only after the user approves replacing an existing persona. Remove a persona only on an explicit user request and pass `--yes`.

Before authoring or importing a persona, read [persona-libraries.md](references/persona-libraries.md). Keep identity, motivation, knowledge boundary, relationship, bias, and a few natural voice samples in the system prompt. Do not put tool permissions, authorization rules, or task-specific user instructions into a persona.

## Isolation Contract

The runner constructs the `llm` subprocess itself and always includes `-n`. It exposes no passthrough arguments and never emits `-T`, `--tool`, `--functions`, or tool-approval flags. The external model receives only:

- the selected persona as its system prompt;
- the exact user prompt;
- local files explicitly supplied with `--ref`.

This is an external model call, not a Codex subagent. It cannot use Codex or MCP tools. Do not bypass the runner with a raw `llm` command while this skill is active.
