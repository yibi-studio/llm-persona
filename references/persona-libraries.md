# Persona Library Research

Checked on 2026-07-15. Treat repository state and licensing as time-sensitive and re-check before copying new material.

## Sources

| Project | License relevant here | Useful for | Limits for this skill |
|---|---|---|---|
| [prompts.chat](https://github.com/f/prompts.chat) | Prompt data is CC0 1.0; source code is MIT | Large discovery pool of short “Act as...” prompts | Many entries are thin role labels or task prompts, not durable voices |
| [agency-agents](https://github.com/msitarzewski/agency-agents) | MIT | Structured roles with identity, mission, rules, workflow, and communication style | Mostly professional agents; often preserves assistant-like deliverable structure |
| [code-abyss](https://github.com/telagod/code-abyss) | Repository MIT; Persona Voice Card v1.0 spec says CC-BY-4.0 | Separating voice from judgment/capabilities; composable persona and style | Designed to modify coding-agent runtimes; do not install it for tool-free calls |
| [OpenPersona](https://github.com/acnlabs/OpenPersona) | MIT | Persona lifecycle, import/export, layered identity concepts | Includes faculties, skills, memory, social and runtime integration far beyond this skill's scope |

No third-party persona prompt is vendored in this skill, and the persona library starts empty. Preserve source URL and license metadata when importing external material.

## Authoring Rules

Use the external libraries as discovery and schema references, not as proof that a prompt produces a convincing person.

Build a full character persona from only the dimensions that affect speech:

- identity and concrete background;
- personal memory, wound, bias, or contradiction;
- current environment and relationship to the listener;
- motive for speaking and a natural stopping point;
- knowledge boundaries and honest ignorance;
- observable language habits;
- two or three conversational samples from unrelated topics;
- one short anti-example if a recurring failure mode is known.

Prefer examples over adjective lists. Samples may be fragmentary, uncertain, interrupted, or incomplete. Do not make every sample a polished parable with a reveal and aphorism, because the model will learn that column-writing skeleton.

Keep these outside persona files:

- model selection and credentials;
- tool permissions or authorization tiers;
- task-specific user instructions;
- generic requirements to be helpful, exhaustive, balanced, or actionable;
- local reference-document content.

The runner, not the persona, owns the no-tool and no-log contract.
