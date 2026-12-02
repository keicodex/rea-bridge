# MockClient — captured desktop app fixture

This directory is a practice target: a fictional desktop chat client
("MockClient") that talks to a private, local inference lane instead of a
public API. The client was never meant to be bridged — your job in Mission 4
is to work out, from the captured application bundle alone, how it reaches
its lane, and to stand up a standard OpenAI-compatible bridge in front of
that lane.

## Contents

| Path | What it is |
|---|---|
| `lane_server.py` | The lane itself: a local server the client talks to. Run it; do not read it during the mission — it is the grader's ground truth, not evidence. |
| `bundle/` | The captured application: `package.json` plus the app sources under `bundle/resources/app/`. This is your evidence. Everything about how the client reaches the lane is in here, somewhere. |

## Running the lane server

Requires Python 3 (standard library only, nothing to install):

```sh
python3 lane_server.py
```

That serves the lane on its default port. To use a different port:

```sh
python3 lane_server.py --port 18771
```

Leave it running in its own terminal while you work the mission. Stop it
with `Ctrl+C`.

## Notes

- MockClient is fictional. Names, models, and endpoints in this fixture
  exist only inside this playground.
- The lane is local-only; nothing here contacts the network.
- How the client authenticates itself to the lane is deliberately not
  documented here. Discovering it from `bundle/` is the mission.
