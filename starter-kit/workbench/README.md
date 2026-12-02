# Workbench

Your scratch space for the missions. Everything you produce while
working a mission lives in one of these three directories.

- `recon/` — Recon notes and inventories: endpoint lists, model lists,
  request/response shapes, and the evidence behind each claim. If it is
  not written down here, it did not happen.
- `captures/` — Your own session captures from the local playground
  targets. Treat captures as sensitive: set them to mode 600
  (`chmod 600 <file>`), and never commit captures from real services —
  local mock captures only.
- `bridge/` — Your bridge code. The reference solution lives here as
  `bridge/bridge.py`; write your own attempt alongside it or replace it
  as the missions direct.
