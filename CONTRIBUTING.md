# Contributing

Thanks for helping. MCP Guard stands between AI agents and a home, so changes are judged first on
whether they keep it safe, then on whether they keep it small and simple.

- **Security problems:** do not open an issue; see [SECURITY.md](SECURITY.md).
- **Bugs and ideas:** open an issue. For bigger changes, please describe the idea in an issue
  before writing the code.

## Where things are

- [README.md](README.md): what it does, for users.
- [mcpguard-ha-plan.md](mcpguard-ha-plan.md): the specification, including the threat model (§4)
  and the security properties that must hold (§4.4). If code and plan disagree, fix one of them in
  the same change.
- [STATUS.md](STATUS.md): progress, roadmap and known issues.
- [AGENTS.md](AGENTS.md): the working notes for anyone changing the code, human or AI. Read its
  invariants before touching policy, OAuth, MCP or approvals code.
- [CHANGELOG.md](CHANGELOG.md): add a line under `[Unreleased]` for any change users would notice.

## Set up

You need [Nix](https://nixos.org/download/). It provides Home Assistant, Python, the linters and
Node.js at the exact versions the project uses.

```sh
nix-shell
```

Use `nix-shell`, not `nix develop`. The repository uses SHA-256 object IDs, which Nix cannot read
through git yet; `shell.nix` builds the same environment as `flake.nix` from the pinned
`flake.lock` without git. Some other git tools are not ready for SHA-256 repositories either; plain
`git` works (tested with 2.56).

## Check your change

```sh
nix-shell --run 'ruff check custom_components tests tools && ruff format --check custom_components tests tools && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'
```

If you changed the panel (`frontend/src/`), rebuild it and commit the rebuilt
`custom_components/mcpguard/panel/mcpguard-panel.js` too:

```sh
nix-shell --run 'cd frontend && npm ci && npm run check && npm run build'
```

Panel packages are pinned to exact versions in `frontend/package.json` and
`frontend/package-lock.json`, and `frontend/.npmrc` sets `ignore-scripts=true` so installing them
runs no package scripts. Always use `npm ci`, not `npm install`.

Before a release, run the full gate (checks plus a reproducible rebuild of the panel bundle):

```sh
nix-shell --run 'tools/release-check.sh'
```

Rules of thumb:

- A change to what agents can see or do comes with a test. Attacks go in
  `tests/bypass/test_bypass.py`, written so they fail before the fix.
- Never write invisible characters (zero-width, bidi controls) into source; use escapes such as
  `\u200b`. `tests/unit/test_source_hygiene.py` enforces this.
- Keep the panel minimal and use Home Assistant's own components and theme variables. It loads
  nothing from the network.
- For UI changes, check them on the [demo instance](tools/demo/README.md), and retake the README
  screenshots there if they change.

## Home Assistant updates

The dev shell takes Home Assistant from the nixpkgs pinned in `flake.lock`; nothing upgrades
until you update that lock. Once a monthly release has settled (wait for `X.Y.1` or so):

1. `nix flake update nixpkgs`, review `git diff flake.lock`, and confirm the version with
   `nix-shell --run 'hass --version'`.
2. Read the release notes' breaking-changes section and check the code for any API it mentions.
3. Run `nix-shell --run 'tools/release-check.sh'`; fix failures and look for new Home Assistant
   deprecation warnings.
4. Smoke the panel and config flow on the demo instance (`tools/demo/README.md`). Tests cover
   the Python side; they do not catch changes to Home Assistant's frontend components.
5. Commit the lock bump on its own (signed). Real-instance checks for auth, phone prompts and
   Nabu Casa stay at milestone bursts, as `STATUS.md` describes.

Raise the supported minimum (`hacs.json` and `MIN_HA_VERSION` in `const.py`) only when adopting
a newer API or dropping a workaround; update `CHANGELOG.md` and the plan when you do.
`tests/unit/test_versions.py` keeps the version declarations and the minimum in sync.

## Pull requests

Keep them focused. Say what changed and why, how you tested it, and which plan sections or
security properties it touches. Commits on `main` are signed; please sign yours if you can.

## Releasing (maintainers)

1. Bump the version in all five places: `custom_components/mcpguard/manifest.json`,
   `custom_components/mcpguard/const.py` (`VERSION`), `pyproject.toml`, `frontend/package.json`
   and `frontend/package-lock.json` (the top-level `version` twice).
2. In `CHANGELOG.md`, move `[Unreleased]` into a dated `[x.y.z]` section and leave an empty
   `[Unreleased]` above it.
3. Run `nix-shell --run 'tools/release-check.sh'`, commit ("Release x.y.z"), and create a signed
   tag `vx.y.z`. The tag must match the manifest version, or the Home Assistant Marketplace rejects
   the release.
4. Push the branch and tag, then run the `Validate` workflow on the tag
   (`gh workflow run Validate --ref vx.y.z`). Pushes do not start GitHub Actions on this repository
   yet, because GitHub's SHA-256 support is still a preview. `tools/release-check.sh vx.y.z`
   verifies the signed tag locally.
5. Publish a GitHub release for the tag, as a pre-release while the version is 0.x, with the
   changelog section as its notes. Include the tag's commit ID and the SHA-256 of the source
   archive in the notes so users can verify what they download.

`main` requires signed commits and blocks force pushes and deletion, and `v*` tags cannot be
updated or deleted (repository rulesets). Workflow actions must be pinned to a full-length commit
SHA; adding a new action also needs its pattern added to the repository's allowed actions list in
GitHub settings.

Marketplace requirements that `Validate` checks (hassfest and the HACS action): translations only
in `translations/en.json` (no `strings.json`), the icon in `custom_components/mcpguard/brand/`,
`categories` from [Home Assistant's list](https://contributors.home-assistant.io/core/integrations/categories/),
and a repository description and topics on GitHub.

Install from releases, not commits: the Marketplace treats a 64-character (SHA-256) commit ID as
a branch name and cannot download it. Installing a release tag works.

## Logo

The logo combines `shield` and `hub` from [Material Design Icons](https://pictogrammers.com/library/mdi/)
(Apache-2.0). `tools/brand/make_logo.py` regenerates the brand PNGs and the panel's `mcpguard:logo`
icon; see the instructions at the top of that file.

## Licence

By contributing you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE), like the rest of the project.
