# AGENTS.md — rea-bridge

Instructions for any AI agent installing or using this repository.

## What this is

rea-bridge is a skill pack for bridge-focused reverse engineering: turning web chats,
CLI/IDE client lanes, and app-born mobile services into OpenAI-compatible API bridges,
with evidence-first method and an anti-masking verification gate. Layout:

- `skills/` — the six skills; each folder is self-contained (`SKILL.md` + `references/`).
- `tools/` — standalone Python 3 (standard library only): the verifier and the simulator.
- `data/` — field datasets (dead ends, masking cases), one JSON object per line.
- `starter-kit/` — a playground with local mock targets and graded missions.
- `templates/` — a generic bridge skeleton. `VERSION` — the pack version (see below).

## Install the skills

1. Clone this repository (or copy its `skills/` tree).
2. Copy **every folder** under `skills/` into your harness's skills directory, keeping
   each folder intact — `SKILL.md` loads files from its own `references/` per phase.
   For Claude Code that directory is `~/.claude/skills/` (global) or a project's
   `.claude/skills/`; for other harnesses, use their documented skills location.
3. No other install step: the tools run on a stock Python 3, and the datasets are
   plain JSONL you can grep.
4. Recommended first run: work the starter kit (`starter-kit/`) against its local
   mock targets before touching a real service.

## Update check — mandatory, once per task

Every `SKILL.md` carries the pack version in its frontmatter (`metadata.version`) and
embeds this as **Step 0**, before any recon:

1. Fetch `https://raw.githubusercontent.com/keicodex/rea-bridge/main/VERSION`.
2. Compare with the installed pack version.
3. If the remote version is **newer**: stop, tell the user both versions, and ask for
   approval to update (replace the installed `skills/` tree with the latest from the
   repo). Never update silently. If the user declines, proceed with the local version
   and note that in your report.
4. If it is the same, older, or the fetch fails: proceed without comment (note an
   offline skip once in your report).

Run the check once per task, not per phase — it exists to catch stale skills cheaply,
not to tax every step.

## Working rules

- Order of work: `rea-bridge-triage` first, then the pattern skill for the target
  class, `signature-and-captcha` when a target signs payloads or gates on a captcha,
  and `bridge-verification` as the release gate for anything you call done.
- Own accounts only. No credential farming, no mass account creation.
- Never publish or share a live lane you depend on.
- Claims need evidence: a 200 is not proof; the served `model` field, checked with
  unique probe prompts, is. Run `tools/verify_bridge.py` before calling a bridge done.

## Maintainers

When any file under `skills/` changes, bump `VERSION` and the `metadata.version` of
every skill in the same commit — the update check compares pack versions, so they
must move together.
