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
- **Locked unless you say otherwise.** Agents start locked: they reach only entities labelled
  `AI anytime`, and an agent that needs more sends one prompt to your phone to unlock that client
  for 2 hours. In Quiet mode nothing prompts at all.
- **Everything is audited, and one switch stops it all.** Every call is logged before it runs,
  and turning off `switch.mcpguard_enabled` denies every agent call.

## Modes and routines

`select.mcpguard_mode` is an ordinary Home Assistant select with three options:

| Mode | What agents can do | Your phone |
|---|---|---|
| **Open** | Everything their profile allows | Only for actions that need approval |
| **Locked** (default) | Only `AI anytime` entities, until you unlock that client | One "Unlock 2h / Not now" prompt when the lock got in the way, at most every 30 minutes |
| **Quiet** | Only `AI anytime` entities | Silent |

Use it anywhere Home Assistant can set a select. The built-in quiet hours (Profiles → Limits
and approvals) switch to Quiet and back to Locked; for anything smarter, use a scene or
automation:

```yaml
# A Goodnight scene: include MCP Guard alongside your lights.
scene:
  - name: Goodnight
    entities:
      light.living_room: "off"
      select.mcpguard_mode: quiet
```

```yaml
# Follow your phone's Focus (iOS) or Do Not Disturb sensor. Replace the sensor with your own.
automation:
  - alias: MCP Guard follows my Focus
    triggers:
      - trigger: state
        entity_id: binary_sensor.my_phone_focus
    actions:
      - action: select.select_option
        target:
          entity_id: select.mcpguard_mode
        data:
          option: "{{ 'quiet' if trigger.to_state.state == 'on' else 'locked' }}"
```

Only an admin (or an automation) can choose **Open**; anyone may make it stricter. No agent can
change the mode or unlock itself.

**Routines that run on their own** (a pump check at 4:45 am, say): label just the entities the
routine needs `AI anytime` and give it its own static token. It can then read, and if its profile
allows, switch those entities in any mode, sees nothing else even when it lists everything, and
never prompts you. Calls the lock blocked show a **Locked** badge in Activity with a one-click
**Allow anytime**. A `claude.ai` routine shares its connection with your chats, so a separate
static token keeps the two apart.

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
