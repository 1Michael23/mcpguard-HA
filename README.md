# MCP Guard for Home Assistant

**A permission and approval gateway between AI agents and Home Assistant.**

MCP Guard is a Home Assistant custom integration that becomes the only door through which AI
agents (Claude chat, Claude Code, unattended agents) reach your home. It runs inside Home
Assistant, so its MCP endpoint is reachable at your Nabu Casa remote URL with no ports opened.

> **Status: pre-release (0.1.0, unreleased).** Agents can currently **read** only: connect, see
> what policy allows, read state, history and areas. Control, phone approvals for risky actions,
> and scripts are planned (see [`STATUS.md`](STATUS.md)). Requires Home Assistant **2026.12.2** or
> later.

## How it protects your home

- **Agents never hold a Home Assistant credential.** They authenticate to MCP Guard with OAuth
  2.1 + PKCE tokens that Home Assistant itself rejects.
- **Default deny, set with labels.** Tag entities `AI read`, `AI control`, `AI ask` or
  `AI never` on Home Assistant's own Entities page. Anything unlabelled is invisible to agents.
- **Some things can never be opened.** Locks, alarms, cameras, presence and MCP Guard's own
  entities stay denied whatever the profile says.
- **New clients need your phone.** Connecting shows a two-word code in the browser and the same
  code on your approver phones; nothing connects until you tap Approve.
- **Everything is audited, and one switch stops it all.** Every call is logged before it runs,
  and turning off `switch.mcpguard_enabled` denies every agent call.

## Install (manual, for now)

1. Copy `custom_components/mcpguard` into your Home Assistant `config/custom_components/`
   and restart.
2. **Settings → Devices & services → Add integration → MCP Guard.** Setup checks your external
   URL, picks approver phones (Companion app), sends a test prompt, and applies a starting preset.
3. The final screen shows your connector URL,
   `https://<your-instance>/api/mcpguard/mcp`.

## Connect Claude

- **Claude (web, desktop, mobile):** Settings → Connectors → Add custom connector → paste the
  connector URL → Connect, then approve the code on your phone.
- **Claude Code:**
  `claude mcp add --transport http mcpguard https://<your-instance>/api/mcpguard/mcp`
- **Unattended agents:** create a static token in the **MCP Guard** sidebar panel →
  Connections. Static tokens never get approval prompts.

The **MCP Guard** sidebar panel (admins only) shows connections and activity, and is where you
shape access: a graphical profile builder, an entity table that explains what each profile can
see and switch (with bulk AI labelling), and the whole policy as editable YAML.

## Documentation

| Document | What it is |
|---|---|
| [`mcpguard-ha-plan.md`](mcpguard-ha-plan.md) | Specification: threat model, architecture, protocol, policy, milestones |
| [`STATUS.md`](STATUS.md) | Current progress, prioritised roadmap, backlog and open decisions |
| [`CHANGELOG.md`](CHANGELOG.md) | Changes per release |
| [`AGENTS.md`](AGENTS.md) | Contributor and coding-agent guide: commands, layout, invariants |
| [`spike/README.md`](spike/README.md) | M0 spike: the assumptions we tested on a real instance |

## Development

Everything runs in the Nix dev shell:

```sh
nix develop -c sh -c 'ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'
nix develop -c sh -c 'cd frontend && npm run check && npm run build'
```

## License

MIT (license file to be added before the first release).
