# Security policy

MCP Guard decides what AI agents can see and do in a home, so security reports are very welcome.

## Reporting a vulnerability

Report privately through GitHub: open the repository's **Security** tab and choose
**Report a vulnerability**, or go straight to
<https://github.com/1Michael23/mcpguard-HA/security/advisories/new>.

Do not open a public issue, discussion or pull request for a vulnerability.

Please include:

- the version of MCP Guard and of Home Assistant;
- what an agent, a network client or another user can do that they should not;
- steps or a proof of concept, ideally an MCP request sequence or a failing test in the style of
  `tests/bypass/test_bypass.py`;
- whether you think it is already being exploited.

## What happens next

MCP Guard is maintained by one person in their spare time, so responses are best effort:

- an acknowledgement within 7 days;
- an assessment and, where the report is valid, a plan within 30 days;
- a fix released as a new version, then a published GitHub security advisory (with a CVE where
  it applies) that credits you unless you prefer otherwise.

Please give a fix time to ship before disclosing publicly. If a report stalls, a reminder in the
same private advisory is welcome.

## Supported versions

MCP Guard is a preview (0.x). Only the latest release gets security fixes; please update before
reporting.

## Scope

In scope is anything that breaks the security properties in the
[plan's threat model](mcpguard-ha-plan.md#4-threat-model) (§4.4), for example:

- an agent reading, counting or detecting an entity its policy hides (P5), or acting on one it
  may only see;
- an agent reaching any Home Assistant API other than MCP Guard's with its token (P1);
- an action that should need approval running without a valid approval from an approver (P3);
- an agent changing policy, the kill switch, the access mode or an unlock, or approving its own
  request (P4);
- a tool call without an audit record written before its side effects (P6);
- OAuth flaws: redirect or client ID checks, PKCE, token theft or reuse, connection phishing;
- secrets (tokens, codes, nonces) leaking into logs, diagnostics or the panel.

Out of scope (see §4.3):

- attackers who already have Home Assistant admin rights, shell access to the host or the
  Supervisor API;
- bugs in Home Assistant itself, the Companion apps or the agents; report those to their projects;
- an owner granting broad access on purpose, for example labelling an entity `AI control`;
- denial of service by flooding requests.

## Testing safely

Test only on a Home Assistant instance you own, ideally a scratch one (see
[CONTRIBUTING.md](CONTRIBUTING.md) for running one locally). Do not test against other people's
homes.
