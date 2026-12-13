<div align="center">

<img src="assets/banner.webp" alt="rea-bridge — Reverse-engineer any service into an OpenAI-compatible API" width="100%"/>

<p>
<a href="https://github.com/keicodex/rea-bridge/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/keicodex/rea-bridge?style=flat"/></a>
<img alt="Version: 1.0.0" src="https://img.shields.io/badge/version-1.1.0-violet"/>
<img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"/>
<img alt="Python: stdlib only" src="https://img.shields.io/badge/python-3.x%20%C2%B7%20stdlib%20only-brightgreen"/>
<img alt="Agent skills: 6" src="https://img.shields.io/badge/agent%20skills-6-purple"/>
<img alt="Field datasets: 22 incidents" src="https://img.shields.io/badge/field%20datasets-31%20incidents-orange"/>
</p>

<p>
<a href="#install-the-skills">Install</a> ·
<a href="#the-skills">Skills</a> ·
<a href="#tools-prove-it-dont-believe-it">Tools</a> ·
<a href="#playground-the-agent-starter-kit">Playground</a> ·
<a href="#datasets-field-evidence-not-folklore">Datasets</a> ·
<a href="#faq">FAQ</a> ·
<a href="#roadmap">Roadmap</a>
</p>

</div>

An agent skill pack, a set of executable verification tools, and a pair of field datasets
that teach an AI agent how to turn web chats, CLI/IDE clients, and mobile apps into
OpenAI-compatible bridges — evidence-first, with proof at every step.

---

## Watch it catch a liar

Most "model verification" is theatre: a `200 OK` and a correct-looking model name prove
nothing. rea-bridge ships a practice server that deliberately lies about its model —
and a verifier built to catch exactly that.

<div align="center">
<img src="assets/demo.gif" alt="verify_bridge.py catching the masking simulator: the replay and fingerprint checks FAIL and the verdict is FAIL — masking caught" width="880"/>
</div>

Terminal 1, the liar:

```bash
python3 tools/masking_simulator.py --mode masking --port 18741 --api-key sim-test-key
```

Terminal 2 runs the verifier shown in the animation. The full text output:

<details>
<summary>Full verifier output (text)</summary>

```text
[PASS] auth-sanity: garbage key rejected with HTTP 401
[PASS] served-model: served model matches requested for sim-alpha-1, sim-beta-2
[FAIL] replay: byte-identical content across models sim-alpha-1 and sim-beta-2 (cache replay / masking)
[FAIL] fingerprint: identical system_fingerprint across models
[PASS] streaming: received delta chunks and [DONE]
[PASS] error-path: nonexistent model rejected with HTTP 404
VERDICT: FAIL (2 failing)
```

</details>

The liar even forges the `model` field correctly — it is caught by the replay and
fingerprint checks. Run the same verifier against the honest mode and every check
passes. That battery is the release gate every bridge built with this pack must survive.

## Turn a web chat into an OpenAI-compatible API

Many useful models are only reachable through a browser chat UI: a cookie or JWT session,
an internal chat endpoint, and a server-sent-event stream that no OpenAI client understands.
The [webchat-to-openai](skills/webchat-to-openai/SKILL.md) skill covers session anatomy,
browser-driven vs raw-HTTP bridge designs, internal endpoint discovery, payload shapes, and
SSE translation into `chat.completion.chunk` objects. Start with
[rea-bridge-triage](skills/rea-bridge-triage/SKILL.md) if you have not classified the target yet.

## Turn a CLI or IDE client into an API (client lanes)

Desktop code-assistant clients often talk to a private API lane with their own base URL,
custom auth headers, and a lane-version header. The
[cli-ide-to-openai](skills/cli-ide-to-openai/SKILL.md) skill covers bundle dissection
(packed archives, binary strings), finding the lane's base URL and auth scheme, telling
metered models apart from unmetered ones in the internal catalog, and re-deriving the lane
after a client update changes it. A lane derived this way is called a *client lane* — see
the glossary below.

## Bridge an app-only service (app-born accounts)

Some services only ever create accounts inside a mobile app, guarded by platform
attestation, so there is no web signup and no API key to copy out. The
[app-session-bridge](skills/app-session-bridge/SKILL.md) skill covers capturing a session
from your own app traffic, ingesting that capture into bridge credentials, and managing
refresh-token rotation without destroying the only session you have. It also gives an
honest verdict framework for when this pattern is the only route — and when to walk away.

## Verify a bridge isn't faking its model

A bridge can return HTTP 200, list the model you asked for, and still serve a different,
cheaper model — or replay a cached answer. That failure mode is called *masking*.

> **A 200 is not proof. The served `model` field — checked with unique probe prompts — is.**

The [bridge-verification](skills/bridge-verification/SKILL.md) skill defines the release
gate, [Tools](#tools-prove-it-dont-believe-it) below turns that gate into commands you can
run, and the field cases behind the rules live in
[data/masking-cases.jsonl](data/masking-cases.jsonl).

## Why bridges rot (and how to re-derive them)

Upstreams change weekly: catalogs shrink overnight, legacy model ids start returning 403,
a client release renames a slug so it silently serves a different model, an egress-IP class
gets classified and every key looks dead at once. A bridge is therefore not an asset; the
ability to re-derive it is. [INTEL.md](INTEL.md) is a dated log of upstream-behavior changes
that break bridges, generalized by target class, and each skill's workflow assumes you will
run it again after every upstream change — recon, capture, translate, verify.

## The workflow

```mermaid
flowchart LR
    A[Triage<br/>classify the target] --> B{Target class}
    B --> C[Web chat]
    B --> D[Client lane]
    B --> E[App-born]
    C --> F[Build the bridge]
    D --> F
    E --> F
    F --> G{Verify<br/>served-model proof}
    G -->|masking caught| B
    G -->|PASS| H[Ship it]
```

Six skills, one loop: **triage → pattern → (signing/captcha if needed) → verification.**
Signed payloads and captchas cut across all three patterns; when a target signs its chat
payloads or gates sending behind a captcha, load
[signature-and-captcha](skills/signature-and-captcha/SKILL.md) alongside the pattern skill.
Its most important content is its stop criteria: a captcha that cannot be passed cleanly is
an answer, not a challenge.

## Quick start

1. Clone this repository and point your agent at the skills in `skills/` — each `SKILL.md`
   is self-contained and loads its references per phase (see
   [Install the skills](#install-the-skills)).
2. Run triage first: [skills/rea-bridge-triage/SKILL.md](skills/rea-bridge-triage/SKILL.md)
   classifies the target and returns a go / no-go / park verdict before you spend real effort.
3. Follow the pattern skill for your target class (web chat, client lane, or app session).
4. Start from the generic skeleton in
   [templates/bridge-skeleton/bridge.py](templates/bridge-skeleton/bridge.py) when your
   upstream is already OpenAI-shaped.
5. Verify before you call it done: run `tools/verify_bridge.py` against your bridge (see
   Tools below). No exceptions — a bridge that has not passed verification is a hypothesis.
6. Prefer hands-on practice? The [starter kit](starter-kit/README.md) gives your agent a
   local mock target and a graded first mission.

## Install the skills

**Hand it to your agent.** Paste this prompt into any agent with shell access:

```text
Install the rea-bridge skills for me: clone https://github.com/keicodex/rea-bridge,
read its AGENTS.md, and copy every folder under skills/ into your skills directory,
keeping each folder intact. Then confirm the installed pack version.
```

**Or install manually:**

```bash
git clone https://github.com/keicodex/rea-bridge
cp -r rea-bridge/skills/* ~/.claude/skills/   # Claude Code; use your harness's skills directory otherwise
```

Each skill folder is self-contained (`SKILL.md` + `references/`, loaded per phase), and
the tools in `tools/` run on a stock Python 3 — nothing else to install.

**Staying current.** Every skill opens with a Step 0 update check: before any recon,
the agent fetches the pack's `VERSION` file from this repository and compares it with
the installed version. If a newer pack exists, the agent stops and asks for your
approval before updating — it never updates silently. If you are current (or offline),
recon starts immediately.

## The skills

| Skill | Purpose |
|---|---|
| [rea-bridge-triage](skills/rea-bridge-triage/SKILL.md) | Classify a new target, pick the bridging pattern, and return a go / no-go / park verdict. |
| [webchat-to-openai](skills/webchat-to-openai/SKILL.md) | Turn a browser web chat (cookie/JWT session, internal endpoint, SSE) into an OpenAI-compatible API. |
| [cli-ide-to-openai](skills/cli-ide-to-openai/SKILL.md) | Derive an API bridge from a CLI or IDE client's private lane: bundle dissection, lane auth, catalog mapping. |
| [app-session-bridge](skills/app-session-bridge/SKILL.md) | Bridge a service whose accounts are born in a mobile app, via your own captured session and token lifecycle care. |
| [signature-and-captcha](skills/signature-and-captcha/SKILL.md) | Assess signed payloads and captcha gates — how signing chains work, solver economics, and when to stop. |
| [bridge-verification](skills/bridge-verification/SKILL.md) | The anti-masking release gate: served-model proof, replay detection, streaming and error-path checks. |

## Tools: prove it, don't believe it

Both tools are standalone Python 3 — standard library only, no dependencies — in `tools/`.

| Tool | What it does |
|---|---|
| `tools/verify_bridge.py` | Runs the anti-masking battery against any OpenAI-compatible endpoint: auth sanity, unique probe prompts per model, served-model diffing, byte-identical replay detection, fingerprint comparison, streaming and error-path checks. Prints a pass/fail verdict with the minimum evidence needed to act on it. |
| `tools/masking_simulator.py` | A practice server that deliberately lies, in three modes: `honest` (serves truthfully), `masking` (one model behind every name, plus a replay cache and a forged `model` field), and `slugswap` (a listed slug silently served by another model). |

```bash
# Terminal 1 — an honest endpoint
python3 tools/masking_simulator.py --mode honest --port 18741 --api-key sim-test-key

# Terminal 2 — verify it (expect VERDICT: PASS, exit 0)
python3 tools/verify_bridge.py --base-url http://127.0.0.1:18741 --api-key sim-test-key --models sim-alpha-1,sim-beta-2
```

Then switch Terminal 1 to `--mode masking` or `--mode slugswap` and watch the verifier
fail the endpoint — each lie is caught by a different check.

The tools ship with their own test suite (standard library only) proving the verifier
passes the honest mode and catches both lying modes. The starter-kit playground
mock servers have one too, proving their gates (client headers, login, HMAC
signature) behave as the missions document, and the reference workbench bridge
has one proving its Bearer gate, error mapping, re-login retry, request
signing, and streaming reassembly:

```bash
python3 -m unittest discover -s tools -v
python3 -m unittest discover -s starter-kit/playground -v
python3 -m unittest discover -s starter-kit/workbench/bridge -v
```

## Datasets: field evidence, not folklore

| Dataset | Contents |
|---|---|
| [data/dead-ends.jsonl](data/dead-ends.jsonl) | **22 proven dead ends** — one JSON object per incident: target class, what was tried, what was observed, the date, the verdict. |
| [data/masking-cases.jsonl](data/masking-cases.jsonl) | **9 verified masking incidents** in the same shape, each with the served-model evidence that exposed it. |

One line per incident, so an agent can grep a single record instead of loading the whole
file into context:

```bash
grep '"class": "webchat"' data/dead-ends.jsonl | python3 -m json.tool
```

These datasets contain information that is not in any model's training data, and they grow
from field reports that meet the same evidence standard: no served-model proof, no entry.

## Playground: the agent starter kit

The [starter kit](starter-kit/README.md) turns this repository from reading material into
a dojo: local mock targets, a ready-made agent configuration in
[starter-kit/AGENTS.md](starter-kit/AGENTS.md), and graded missions — each one passed or
failed by the verifier, not by opinion.

| Mission | The job | The catch |
|---|---|---|
| [Mission 1 — web chat](starter-kit/missions/mission-1-webchat.md) | Bridge the honest mock web chat and pass verification. | None — learn the loop. |
| [Mission 2 — signed](starter-kit/missions/mission-2-signed.md) | Same target, now signing every chat payload. | Unsigned requests are rejected; recover the signing scheme. |
| [Mission 3 — masking](starter-kit/missions/mission-3-masking.md) | Verify a target that lies about its model. | Failing to catch the masking fails the mission. |
| [Mission 4 — client lane](starter-kit/missions/mission-4-client-lane.md) | Dissect a mock desktop client's bundle, recover its lane, bridge it. | The lane answers only to the client's own headers. |

## FAQ

### Is this a collection of ready-made bridges?

No. rea-bridge ships methodology (the skills), executable verification (the tools), field
data (the datasets), and one generic bridge skeleton. There is no target-specific bridge
code, because finished bridges rot within weeks while the method that re-derives them
does not.

### Which services does it work with?

Any service you have an account for, in principle — the skills are organized by target
class (web chat, CLI/IDE client lane, app-born mobile service), not by brand. No
target-specific code ships, and some targets will earn a no-go verdict at triage; that
verdict is a feature, not a gap.

### Is the model my bridge serves really the model I asked for?

Not necessarily — that is exactly the masking problem. A 200 response and a correct-looking
`/v1/models` list prove nothing. Send unique probe prompts per model, compare the served
`model` field on every response, and watch for byte-identical answers across different
models. `tools/verify_bridge.py` automates the battery; see
[bridge-verification](skills/bridge-verification/SKILL.md).

### Do I need the REA CLI?

No. The evidence-first methodology is adapted into the skills themselves, and both tools
are standalone Python standard-library scripts. If you already use REA for general
reverse engineering, the workflows will feel familiar; if you do not, nothing here depends
on it.

### My bridge worked last week and broke today. What now?

Treat the upstream as a new version of the target: check [INTEL.md](INTEL.md) for the class
of change you are seeing, re-run the recon and capture steps of your pattern skill, diff
the catalog, and re-run served-model probes on every slug you expose. Bridges rot; the
workflow is the durable part.

### Can I contribute a dead end or a masking case?

Yes — that is how the datasets grow. Contributions need the same evidence the skills
demand: target class (never credentials or live lane details), what was tried, what was
observed, dates, and, for masking cases, the served-model proof.

## Glossary

| Term | Meaning |
|---|---|
| **Masking** | An upstream or bridge advertising one model while actually serving a different one, often silently after a catalog or slug change. |
| **Served model** | The model identified by the `model` field of an actual completion response; the only accepted proof of what a bridge really serves. |
| **Client lane** | The private API surface a CLI or IDE client uses: its own base URL, auth headers, and version headers, distinct from any public API. |
| **App-born account** | An account that can only be created inside a mobile app, typically guarded by platform attestation, with no web signup path. |
| **Dead end** | An approach that has been tried and observably failed for a target class, recorded in [data/dead-ends.jsonl](data/dead-ends.jsonl) so nobody pays for the lesson twice. |
| **Evidence-first** | The rule that every claim about a target must point to captured evidence (a probe, a capture, bundle contents), never to documentation or vendor claims. |

## Roadmap

Near-term, in the order the field work is actually pulling:

- **The datasets keep growing.** Dead ends and masking cases are added as
  verified incidents land — from the maintainer's own bridge work and from
  community reports that meet the evidence standard (served-model proof, no
  credentials, no live lane details). [INTEL.md](INTEL.md) stays a living log
  on the same rule.
- **Skeleton variants land as patterns stabilize.** The multi-account variant
  in 1.1.0 came out of a real pool deployment; further variants are added only
  after a pattern has survived production use, not before.
- **New pattern skills are gated on adoption.** The product design calls for
  reviewing the 30-day adoption numbers before any new skill is added —
  promotion and dataset quality come first.
- **Open design questions stay open in the open.** Document language and
  additional target classes are tracked in [PRD.md](PRD.md) §12 and marked
  resolved there as they are decided.

## License & attribution

rea-bridge is released under the MIT License — see [LICENSE](LICENSE). The evidence-first
reverse-engineering methodology is adapted from REA
([morluto/rea](https://github.com/morluto/rea)), also MIT-licensed; see [NOTICE](NOTICE)
for the full attribution. The product design this repository implements is described in
[PRD.md](PRD.md).

## Disclaimer

rea-bridge is educational methodology for working with services you already use. Use it
only with accounts you own. Accessing a service outside its intended client can violate
that service's terms, and services do ban accounts for it — that risk is yours to assess
and bear, ideally at triage time, before you build anything. This repository contains no
credentials, no account material, and no target-specific bypass code.

<div align="center">
<img src="assets/logo.webp" alt="rea-bridge logo" width="72"/>
</div>
