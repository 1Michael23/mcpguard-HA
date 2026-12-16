# Demo instance

A scratch Home Assistant with a realistic house and two days of agent activity. Use it to check
UI changes by hand and to retake the README screenshots. It runs only on `127.0.0.1`, keeps its
state in `.demo/` (git-ignored), and never touches a real instance.

What it sets up:

- Home Assistant's `demo:` integration plus template sensors for a basement sump pump, areas,
  friendly names and a `Goodnight` scene that switches MCP Guard to Quiet;
- an owner called Sam with a fake iPhone, whose notifications go to a local capture server so the
  scripts can "tap" Approve;
- MCP Guard set up through its real config flow, with four OAuth agents (Phone assistant, Laptop
  coding agent, Kitchen tablet, Garden planner) and two static tokens (Sump pump watch, Weather
  statistics).

The agents use neutral names and `*.example` client IDs. `prepare` makes that work by patching a
**copy** of the integration in `.demo/config/custom_components/` (default clients and client
metadata). Never patch the real integration for the demo. If the patch stops applying after a code
change, `prepare` says so; update the strings in `demo.py`.

## Run it

From the repository root, in two terminals. Chromium for screenshots is provided by the dev shell.

```sh
# terminal 1: Home Assistant (start it again whenever a step below says so)
nix-shell --run 'python tools/demo/demo.py prepare'
nix-shell --run 'hass --skip-pip -c .demo/config'

# terminal 2
nix-shell --run 'python tools/demo/demo.py setup'    # owner, phone, MCP Guard
nix-shell --run 'python tools/demo/demo.py story'    # the house and two days of activity
nix-shell --run 'python tools/demo/demo.py stop'
nix-shell --run 'python tools/demo/demo.py retime'   # put the activity on the story's clock
#   ... start Home Assistant again in terminal 1 ...
nix-shell --run 'python tools/demo/demo.py pending'  # one unlocked agent, one waiting request
nix-shell --run 'python tools/demo/demo.py shots'    # writes docs/screenshots/*.png
```

Then open <http://127.0.0.1:18123> and sign in as `owner` with the password in `demo.py`.

Notes:

- `story` runs in seconds; `retime` rewrites the stored audit log and connection times so the
  Activity tab reads "Today" and "Yesterday" at believable clock times. Home Assistant must be
  stopped while it runs, or it would overwrite the files.
- Connection requests and unlocks live in memory, so run `pending` after the last restart and only
  once (a second run adds a second request).
- Start Home Assistant from the dev shell as above. A plain `hass` from nixpkgs lacks the frontend
  and integration dependencies, and the panel answers 404.
- To start over, stop Home Assistant and delete `.demo/`.
