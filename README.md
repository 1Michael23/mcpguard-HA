# MCP Guard for Home Assistant

A Home Assistant integration that stops AI agents from wreaking havoc. It logs every request,
checks it against label-based permissions, and asks you on your phone before anything sensitive.

<img src="docs/how-it-works.svg" alt="How MCP Guard handles agent requests" width="720">

## Why

Any Home Assistant token handed to an agent is all-or-nothing: it can view your cameras, run
shell commands, and reach your backups and `secrets.yaml`, which may include passwords or tokens
for your other accounts. MCP Guard gives agents their own tokens that only work through it,
and those things are never exposed.

## Screenshots

<img src="docs/screenshots/connections.png" alt="Connections list with locked and unlocked agents" width="720">

<img src="docs/screenshots/activity.png" alt="Activity log showing a request blocked by the lock" width="720">

<img src="docs/screenshots/entities.png" alt="Entity table showing visibility and reasons per profile" width="720">

## Status

**Pre-release.** 0.1.x is tagged and installable from a custom repository (HACS); expect breaking
changes before 1.0. Requires Home Assistant 2026.12.2 or later.

- [x] Agents connect with OAuth through your public Home Assistant URL; each new agent needs your approval
- [x] Static tokens for unattended agents
- [x] Read tools: `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas`
- [x] `control` tool: on/off, brightness, colour temperature, temperature, HVAC mode, fan speed, humidity
- [x] Permissions set by Home Assistant labels: `AI read`, `AI control`, `AI ask`, `AI never`
- [x] Open, Locked and Quiet modes, with per-agent unlock from your phone and an `AI anytime` label for entities that stay usable while locked
- [x] Audit log with export
- [x] Kill switch
- [x] Admin panel, with a profile editor and a YAML policy editor
- [ ] Phone approval of `AI ask` actions (refused for now)
- [ ] `run_script` tool for allowlisted scripts

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately as described in
[SECURITY.md](SECURITY.md).

## Credits

The icon combines `shield` and `hub` from [Material Design Icons](https://pictogrammers.com/library/mdi/)
by Pictogrammers, used under the Apache License 2.0.

## AI disclosure

This project is 100% slop: I wrote 100% of this README and 0% of the code. It is slop defending
against slop. Make of that what you will.
