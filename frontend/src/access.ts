import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { baseStyles, domainIcon, errorMessage, humanize, profileName, type HomeAssistant } from "./shared";

/*
 * The access editor: one element behind the Profiles, Entities and Config tabs, so an unsaved draft
 * survives moving between them. The builder and the YAML editor edit the same draft; nothing applies
 * until Save, because saving reloads the integration.
 */

export type AccessView = "profiles" | "entities" | "config";

type Kind = "labels" | "areas" | "floors" | "integrations" | "domains" | "entity_ids";
type TierName = "allow" | "ask" | "deny";
type Verb = "read" | "control";
type Selector = Partial<Record<Kind, string[]>>;

interface ProfileConfig {
  inherit?: string;
  read?: Partial<Record<TierName, Selector>>;
  control?: Partial<Record<TierName, Selector>>;
  scripts?: unknown[];
  tools?: string[];
  ask_tier?: boolean;
}

interface PolicyDoc {
  profiles: Record<string, ProfileConfig>;
  limits?: Record<string, number>;
  approvals?: {
    expiry_seconds?: number;
    quiet_hours?: { start: string; end: string } | null;
    batch_max_actions?: number;
    unlock_hours?: number;
  };
}

interface Impact {
  read: number;
  allow: number;
  ask: number;
}

interface ChoiceRow {
  value: string;
  label: string;
  count: number;
}

interface ProfileUsage {
  kind: string;
  name: string;
}

interface PolicyGet {
  policy: PolicyDoc;
  yaml: string;
  valid: boolean;
  error: string | null;
  labels: Record<string, string>;
  tools: { name: string; available: boolean }[];
  usage: Record<string, ProfileUsage[]>;
  impact: Record<string, Impact>;
  choices: Record<string, ChoiceRow[]>;
}

interface CheckResult {
  valid: boolean;
  errors?: string[];
  policy?: PolicyDoc;
  yaml?: string;
  impact?: Record<string, Impact>;
  saved?: boolean;
}

interface EntitiesResult {
  profile: string;
  columns: string[];
  rows: unknown[][];
  hidden: Record<string, number>;
  areas: Record<string, [string, string | null]>;
  floors: Record<string, string>;
  integrations: Record<string, string>;
}

interface EntityRow {
  entity_id: string;
  name: string;
  domain: string;
  area: string;
  floor: string;
  integration: string;
  area_id: string | null;
  floor_id: string | null;
  platform: string | null;
  read: string;
  read_rule: string | null;
  control: string;
  control_rule: string | null;
  ai: string[];
  anytime: boolean;
}

type SelectEvent = CustomEvent<{ value?: string | number }>;

const KINDS: { kind: Kind; title: string; icon: string }[] = [
  { kind: "labels", title: "Labels", icon: "mdi:label-outline" },
  { kind: "areas", title: "Areas", icon: "mdi:texture-box" },
  { kind: "floors", title: "Floors", icon: "mdi:home-floor-1" },
  { kind: "integrations", title: "Integrations", icon: "mdi:puzzle-outline" },
  { kind: "domains", title: "Domains", icon: "mdi:shape-outline" },
  { kind: "entity_ids", title: "Entities", icon: "mdi:format-list-bulleted" },
];
const KIND_SINGULAR: Record<Kind, string> = {
  labels: "Label",
  areas: "Area",
  floors: "Floor",
  integrations: "Integration",
  domains: "Domain",
  entity_ids: "Entity",
};
const VERB_TIERS: Record<Verb, TierName[]> = { read: ["allow", "deny"], control: ["allow", "ask", "deny"] };
const TIER_TEXT: Record<TierName, string> = { allow: "Allow", ask: "Ask first", deny: "Deny" };
const TIER_HELP: Record<Verb, Record<TierName, string>> = {
  read: {
    allow: "Agents can see these entities, their state and history.",
    ask: "",
    deny: "Hidden even if an allow rule matches.",
  },
  control: {
    allow: "Agents can switch these directly.",
    ask: "Agents must get your approval on your phone first.",
    deny: "Never switched, even if an allow or ask rule matches.",
  },
};
const ROLE_TEXT: Record<string, string> = {
  ai_read: "AI read",
  ai_control: "AI control",
  ai_ask: "AI ask",
  ai_never: "AI never",
};
const ROLE_ICON: Record<string, string> = {
  ai_read: "mdi:eye-outline",
  ai_control: "mdi:gesture-tap",
  ai_ask: "mdi:cellphone-check",
  ai_never: "mdi:cancel",
};
const ACCESS_RANK: Record<string, number> = { allow: 0, ask: 1, read: 2, hidden: 3 };
const ACCESS_TEXT: Record<string, string> = { allow: "Switch", ask: "Ask to switch", read: "See only", hidden: "Hidden" };
const HIDDEN_TEXT: Record<string, string> = {
  unlabelled: "Not labelled",
  denied_domain: "Always denied domain",
  never_label: "Labelled AI never",
  profile_rule: "Denied by a rule",
  mcpguard: "MCP Guard itself",
  ha_hidden: "Hidden or disabled in Home Assistant",
};
const DEFAULT_TOOLS_EXCLUDED = new Set(["get_logs"]);
const PROFILE_NAME = /^[a-z][a-z0-9_]{0,31}$/;
const PICKER_LIMIT = 150;

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function same(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function slug(text: string): string {
  const out = text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return /^[a-z]/.test(out) ? out.slice(0, 32) : `p_${out}`.slice(0, 32);
}

/** The profile as the policy engine sees it: inheritance merged per verb and tier (plan §10.3). */
function resolveProfile(policy: PolicyDoc, name: string, seen: string[] = []): ProfileConfig {
  const own = policy.profiles[name];
  if (!own || seen.includes(name)) return {};
  if (!own.inherit) return own;
  const parent = resolveProfile(policy, own.inherit, [...seen, name]);
  const merged: ProfileConfig = { ...parent };
  for (const [key, value] of Object.entries(own) as [keyof ProfileConfig, unknown][]) {
    if (key === "inherit") continue;
    if (key === "read" || key === "control") {
      merged[key] = { ...(parent[key] ?? {}), ...(value as ProfileConfig["read"]) };
    } else {
      (merged as Record<string, unknown>)[key] = value;
    }
  }
  return merged;
}

export class McpGuardAccess extends LitElement {
  static override properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    view: { type: String },
    _data: { state: true },
    _draft: { state: true },
    _check: { state: true },
    _checking: { state: true },
    _saving: { state: true },
    _unlocked: { state: true },
    _message: { state: true },
    _error: { state: true },
    _profile: { state: true },
    _entities: { state: true },
    _entitiesLoading: { state: true },
    _yaml: { state: true },
    _yamlDirty: { state: true },
    _picker: { state: true },
    _pickerKind: { state: true },
    _pickerSearch: { state: true },
    _pickerSelected: { state: true },
    _newProfile: { state: true },
    _filters: { state: true },
    _selected: { state: true },
    _showFilters: { state: true },
    _bulkBusy: { state: true },
  };

  declare hass: HomeAssistant | undefined;
  declare narrow: boolean;
  declare view: AccessView;
  declare _data: PolicyGet | undefined;
  declare _draft: PolicyDoc | undefined;
  declare _check: CheckResult | undefined;
  declare _checking: boolean;
  declare _saving: boolean;
  /** Unlocked connections, shown in the save bar because a save keeps them unlocked (§10.8). */
  declare _unlocked: { id: string; name: string; until: number }[];
  declare _message: string;
  declare _error: string;
  declare _profile: string;
  declare _entities: { key: string; rows: EntityRow[]; hidden: Record<string, number> } | undefined;
  declare _entitiesLoading: boolean;
  declare _yaml: string;
  declare _yamlDirty: boolean;
  declare _picker: { verb: Verb; tier: TierName } | undefined;
  declare _pickerKind: Kind;
  declare _pickerSearch: string;
  declare _pickerSelected: Set<string>;
  declare _newProfile: { name: string; start: string } | undefined;
  declare _filters: Record<string, string>;
  declare _selected: string[];
  declare _showFilters: boolean;
  declare _bulkBusy: boolean;

  private _checkTimer: number | undefined;
  private _checkSeq = 0;
  private _entitiesSeq = 0;

  constructor() {
    super();
    this.narrow = false;
    this.view = "profiles";
    this._checking = false;
    this._saving = false;
    this._unlocked = [];
    this._message = "";
    this._error = "";
    this._profile = "";
    this._entitiesLoading = false;
    this._yaml = "";
    this._yamlDirty = false;
    this._pickerKind = "labels";
    this._pickerSearch = "";
    this._pickerSelected = new Set();
    this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "", anytime: "" };
    this._selected = [];
    this._bulkBusy = false;
    this._showFilters = false;
  }

  /** Called by the panel when the integration reloads or the user refreshes. */
  public async reload(): Promise<void> {
    if (!this.hass) return;
    try {
      const data = await this.hass.callWS<PolicyGet>({ type: "mcpguard/policy/get" });
      const keepDraft = this._draft !== undefined && this._dirty;
      this._data = data;
      if (!keepDraft) {
        this._draft = clone(data.policy);
        this._check = undefined;
        if (!this._yamlDirty) this._yaml = data.yaml;
      }
      if (!this._profile || !this._draft?.profiles[this._profile]) {
        const names = Object.keys(this._draft?.profiles ?? {});
        this._profile = names.includes("claude_chat") ? "claude_chat" : (names[0] ?? "");
      }
      this._entities = undefined;
      if (this.view === "entities") void this._loadEntities();
    } catch (error) {
      this._error = errorMessage(error);
    }
    await this._loadUnlocked();
  }

  private async _loadUnlocked(): Promise<void> {
    if (!this.hass) return;
    try {
      const result = await this.hass.callWS<{
        connections: { id: string; client_name: string; unlocked_until: number | null }[];
      }>({ type: "mcpguard/connections/list" });
      this._unlocked = result.connections
        .filter((c) => c.unlocked_until !== null)
        .map((c) => ({ id: c.id, name: c.client_name, until: c.unlocked_until! }));
    } catch {
      this._unlocked = [];
    }
  }

  private async _lockAll(): Promise<void> {
    if (!this.hass) return;
    try {
      await this.hass.callWS({ type: "mcpguard/connections/lock" });
    } catch (error) {
      this._error = errorMessage(error);
    }
    await this._loadUnlocked();
  }

  // Set once the first load has started. The panel's own first load can run before this element
  // exists (a deep link or refresh straight onto Profiles, Entities or Config), so load ourselves.
  private _started = false;

  protected override updated(changed: PropertyValues): void {
    if (!this._started && this.hass && this._data === undefined) {
      this._started = true;
      void this.reload();
    }
    if (changed.has("view")) {
      const previous = changed.get("view") as AccessView | undefined;
      if (previous === "config" && this.view !== "config" && this._yamlDirty) void this._applyYaml();
      if (this.view === "config" && !this._yamlDirty) void this._syncYaml();
      if (this.view === "entities") void this._loadEntities();
    }
  }

  private get _dirty(): boolean {
    return this._data !== undefined && this._draft !== undefined && !same(this._draft, this._data.policy);
  }

  // ---- draft editing ---------------------------------------------------------------------

  private _edit(change: (draft: PolicyDoc) => void): void {
    if (!this._draft) return;
    if (!this._dirty && !this._yamlDirty) void this._loadUnlocked(); // the save bar is about to appear
    const next = clone(this._draft);
    change(next);
    this._draft = next;
    // Builder edits replace unsaved YAML edits; the YAML view regenerates from the draft.
    this._yamlDirty = false;
    this._message = "";
    this._scheduleCheck();
  }

  private _editProfile(change: (profile: ProfileConfig) => void): void {
    this._edit((draft) => {
      const profile = draft.profiles[this._profile];
      if (profile) change(profile);
    });
  }

  private _scheduleCheck(): void {
    if (this._checkTimer !== undefined) window.clearTimeout(this._checkTimer);
    this._checkTimer = window.setTimeout(() => {
      this._checkTimer = undefined;
      void this._runCheck();
      if (this.view === "entities") void this._loadEntities();
    }, 450);
  }

  private async _runCheck(): Promise<void> {
    if (!this.hass || !this._draft) return;
    const seq = ++this._checkSeq;
    this._checking = true;
    try {
      const result = await this.hass.callWS<CheckResult>({
        type: "mcpguard/policy/save",
        policy: this._draft,
        validate_only: true,
      });
      if (seq === this._checkSeq) this._check = result;
    } catch (error) {
      if (seq === this._checkSeq) this._check = { valid: false, errors: [errorMessage(error)] };
    } finally {
      if (seq === this._checkSeq) this._checking = false;
    }
  }

  private _setRule(verb: Verb, tier: TierName, selector: Selector | null): void {
    this._editProfile((profile) => {
      const rules = { ...(profile[verb] ?? {}) };
      if (selector === null) delete rules[tier];
      else {
        const clean: Selector = {};
        for (const { kind } of KINDS) {
          const values = [...new Set(selector[kind] ?? [])].sort();
          if (values.length) clean[kind] = values;
        }
        rules[tier] = clean;
      }
      if (Object.keys(rules).length) profile[verb] = rules;
      else delete profile[verb];
    });
  }

  private _effectiveRule(verb: Verb, tier: TierName): Selector {
    if (!this._draft) return {};
    return resolveProfile(this._draft, this._profile)[verb]?.[tier] ?? {};
  }

  private _ownsRule(verb: Verb, tier: TierName): boolean {
    return this._draft?.profiles[this._profile]?.[verb]?.[tier] !== undefined;
  }

  private _removeFromRule(verb: Verb, tier: TierName, kind: Kind, value: string): void {
    const current = clone(this._effectiveRule(verb, tier));
    current[kind] = (current[kind] ?? []).filter((item) => item !== value);
    this._setRule(verb, tier, current);
  }

  // ---- saving ------------------------------------------------------------------------------

  private async _save(): Promise<void> {
    if (!this.hass || this._saving) return;
    this._saving = true;
    this._error = "";
    const fromYaml = this._yamlDirty;
    try {
      const result = await this.hass.callWS<CheckResult>(
        fromYaml ? { type: "mcpguard/policy/save", yaml: this._yaml } : { type: "mcpguard/policy/save", policy: this._draft },
      );
      this._check = result;
      if (!result.valid) {
        this._error = "Not saved. Fix the problems listed below.";
        return;
      }
      this._yamlDirty = false;
      if (result.policy) this._draft = clone(result.policy);
      if (this._data && result.policy) this._data = { ...this._data, policy: clone(result.policy), yaml: result.yaml ?? "" };
      this._yaml = result.yaml ?? this._yaml;
      this._message = "Saved. MCP Guard reloaded with the new policy.";
      // The integration reloads; fetch fresh counts once it is back.
      window.setTimeout(() => void this.reload(), 1200);
    } catch (error) {
      this._error = errorMessage(error);
    } finally {
      this._saving = false;
    }
  }

  private _discard(): void {
    if (!this._data) return;
    this._draft = clone(this._data.policy);
    this._yaml = this._data.yaml;
    this._yamlDirty = false;
    this._check = undefined;
    this._error = "";
    if (!this._draft.profiles[this._profile]) this._profile = Object.keys(this._draft.profiles)[0] ?? "";
    if (this.view === "entities") void this._loadEntities();
  }

  // ---- YAML ------------------------------------------------------------------------------

  private async _syncYaml(): Promise<void> {
    if (!this.hass || !this._data) return;
    if (!this._dirty) {
      this._yaml = this._data.yaml;
      return;
    }
    const result = await this.hass.callWS<CheckResult>({
      type: "mcpguard/policy/save",
      policy: this._draft,
      validate_only: true,
    });
    if (result.yaml && !this._yamlDirty) this._yaml = result.yaml;
    this._check = result;
  }

  /** Validate the YAML; if it is valid, it becomes the draft (so the builder shows it too). */
  private async _applyYaml(): Promise<boolean> {
    if (!this.hass) return false;
    this._checking = true;
    try {
      const result = await this.hass.callWS<CheckResult>({
        type: "mcpguard/policy/save",
        yaml: this._yaml,
        validate_only: true,
      });
      this._check = result;
      if (result.valid && result.policy) {
        this._draft = clone(result.policy);
        this._yamlDirty = false;
        if (!this._draft.profiles[this._profile]) this._profile = Object.keys(this._draft.profiles)[0] ?? "";
        return true;
      }
      return false;
    } catch (error) {
      this._check = { valid: false, errors: [errorMessage(error)] };
      return false;
    } finally {
      this._checking = false;
    }
  }

  private _downloadYaml(): void {
    const url = URL.createObjectURL(new Blob([this._yaml], { type: "application/yaml" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "mcpguard-policy.yaml";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // ---- entities ------------------------------------------------------------------------------

  private async _loadEntities(): Promise<void> {
    if (!this.hass || !this._profile || !this._draft) return;
    const key = `${this._profile}|${JSON.stringify(this._draft)}`;
    if (this._entities?.key === key) return;
    const seq = ++this._entitiesSeq;
    this._entitiesLoading = true;
    try {
      const message: Record<string, unknown> = { type: "mcpguard/policy/entities", profile: this._profile };
      if (this._dirty) message.policy = this._draft;
      const result = await this.hass.callWS<EntitiesResult>(message);
      if (seq !== this._entitiesSeq) return;
      const col = (name: string) => result.columns.indexOf(name);
      const [iId, iName, iArea, iInt, iRead, iReadRule, iCtl, iCtlRule, iAi, iAnytime] = [
        "entity_id",
        "name",
        "area",
        "integration",
        "read",
        "read_rule",
        "control",
        "control_rule",
        "ai",
        "anytime",
      ].map(col) as number[];
      const rows = result.rows.map((row): EntityRow => {
        const entityId = String(row[iId!]);
        const areaId = (row[iArea!] as string | null) ?? null;
        const area = areaId ? result.areas[areaId] : undefined;
        const floorId = area?.[1] ?? null;
        const platform = (row[iInt!] as string | null) ?? null;
        return {
          entity_id: entityId,
          name: String(row[iName!] ?? entityId),
          domain: entityId.split(".")[0] ?? "",
          area_id: areaId,
          area: area?.[0] ?? "",
          floor_id: floorId,
          floor: floorId ? (result.floors[floorId] ?? floorId) : "",
          platform,
          integration: platform ? (result.integrations[platform] ?? platform) : "",
          read: String(row[iRead!]),
          read_rule: (row[iReadRule!] as string | null) ?? null,
          control: String(row[iCtl!]),
          control_rule: (row[iCtlRule!] as string | null) ?? null,
          ai: (row[iAi!] as string[]) ?? [],
          anytime: iAnytime! >= 0 && row[iAnytime!] === true,
        };
      });
      this._entities = { key, rows, hidden: result.hidden };
    } catch (error) {
      if (seq === this._entitiesSeq) this._error = errorMessage(error);
    } finally {
      if (seq === this._entitiesSeq) this._entitiesLoading = false;
    }
  }

  private _filteredRows(): EntityRow[] {
    const rows = this._entities?.rows ?? [];
    const f = this._filters;
    const query = (f.search ?? "").trim().toLowerCase();
    return rows.filter((row) => {
      if (query && !row.entity_id.includes(query) && !row.name.toLowerCase().includes(query)) return false;
      if (f.domain && row.domain !== f.domain) return false;
      if (f.area && row.area_id !== f.area) return false;
      if (f.floor && row.floor_id !== f.floor) return false;
      if (f.integration && row.platform !== f.integration) return false;
      if (f.access === "read" && row.read === "deny") return false;
      if (f.access === "hidden" && row.read !== "deny") return false;
      if (f.access === "allow" && row.control !== "allow") return false;
      if (f.access === "ask" && row.control !== "ask") return false;
      if (f.anytime === "yes" && !row.anytime) return false;
      if (f.anytime === "no" && row.anytime) return false;
      if (f.ai === "none" && row.ai.length) return false;
      if (f.ai && f.ai !== "none" && !row.ai.includes(f.ai)) return false;
      return true;
    });
  }

  private async _applyLabel(role: string | null, anytime?: boolean): Promise<void> {
    if (!this.hass || !this._selected.length) return;
    this._bulkBusy = true;
    this._error = "";
    try {
      const result = await this.hass.callWS<{ changed: number; skipped: number }>({
        type: "mcpguard/labels/apply",
        entity_ids: this._selected,
        ...(anytime === undefined ? { role } : { anytime }),
      });
      const what =
        anytime === undefined
          ? `${role ? "labelled " : "have "}${role ? ROLE_TEXT[role] : "no AI label"}`
          : anytime
            ? "usable while locked (AI anytime)"
            : "no longer AI anytime";
      this._message =
        `${result.changed} ${result.changed === 1 ? "entity" : "entities"} now ${what}.` +
        (result.skipped ? ` ${result.skipped} skipped (no registry entry).` : "") +
        " Labels apply to every profile.";
      this._selected = [];
      (this.shadowRoot?.querySelector("ha-data-table") as { clearSelection?: () => void } | null)?.clearSelection?.();
      this._entities = undefined;
      await this.reload();
    } catch (error) {
      this._error = errorMessage(error);
    } finally {
      this._bulkBusy = false;
    }
  }

  // ---- naming helpers --------------------------------------------------------------------------

  private _choiceLabel(kind: Kind, value: string): string {
    if (kind === "entity_ids") {
      const row = this._entities?.rows.find((r) => r.entity_id === value);
      const state = this.hass?.states?.[value];
      return row?.name ?? (state?.attributes.friendly_name as string | undefined) ?? value;
    }
    if (kind === "domains") return humanize(value);
    return this._data?.choices[kind]?.find((c) => c.value === value)?.label ?? value;
  }

  private _choiceCount(kind: Kind, value: string): number | undefined {
    if (kind === "entity_ids") return undefined;
    return this._data?.choices[kind]?.find((c) => c.value === value)?.count;
  }

  private _ruleText(rule: string | null): string {
    if (!rule) return "";
    if (HIDDEN_TEXT[rule]) return HIDDEN_TEXT[rule];
    if (rule === "read_denied") return "Not visible (read is denied)";
    if (rule === "no_ask_tier") return "Ask, but this profile has no approval prompts";
    if (rule === "default") return "Not labelled";
    if (rule === "invariant") return "Always denied";
    const [kindKey, ...rest] = rule.split(":");
    const value = rest.join(":");
    const kind = ({ label: "labels", area: "areas", floor: "floors", integration: "integrations", domain: "domains", entity: "entity_ids" } as Record<string, Kind>)[kindKey ?? ""];
    return kind ? `${KIND_SINGULAR[kind]}: ${this._choiceLabel(kind, value)}` : humanize(rule);
  }

  // ---- render: shared -----------------------------------------------------------------------

  private _renderNotices() {
    const errors = this._check && !this._check.valid ? (this._check.errors ?? []) : [];
    return html`
      ${this._error ? html`<ha-alert alert-type="error" class="notice">${this._error}</ha-alert>` : nothing}
      ${errors.length
        ? html`<ha-alert alert-type="warning" class="notice" title="This policy cannot be saved yet">
            <ul class="errors">
              ${errors.map((e) => html`<li>${e}</li>`)}
            </ul>
          </ha-alert>`
        : nothing}
      ${this._message ? html`<ha-alert alert-type="success" class="notice">${this._message}</ha-alert>` : nothing}
      ${this._data && !this._data.valid
        ? html`<ha-alert alert-type="error" class="notice" title="The saved policy is invalid, so every agent call is denied">
            ${this._data.error ?? ""}
          </ha-alert>`
        : nothing}
    `;
  }

  private _renderSaveBar() {
    const dirty = this._dirty || this._yamlDirty;
    if (!dirty) return nothing;
    const invalid = this._check !== undefined && !this._check.valid;
    const now = Date.now() / 1000;
    const unlocked = this._unlocked.filter((c) => c.until > now);
    const time = (seconds: number) => new Date(seconds * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return html`
      <div class="save-bar" role="region" aria-label="Unsaved changes">
        <ha-icon icon="mdi:pencil-circle-outline"></ha-icon>
        <div class="save-text">
          <strong>Unsaved changes</strong>
          <span class="secondary">
            ${this._checking
              ? "Checking…"
              : invalid
                ? "Fix the problems above before saving."
                : this._yamlDirty
                  ? "Edited as YAML."
                  : "Agents keep the old policy until you save. Saving reloads MCP Guard; pending connection requests are cleared."}
          </span>
          ${unlocked.length
            ? html`<span class="secondary">
                ${unlocked.map((c) => `${c.name} until ${time(c.until)}`).join(", ")}
                ${unlocked.length === 1 ? "stays" : "stay"} unlocked under the new policy.
                <a
                  href="#"
                  @click=${(event: Event) => {
                    event.preventDefault();
                    void this._lockAll();
                  }}
                  >Lock all</a
                >
              </span>`
            : nothing}
        </div>
        <ha-button appearance="plain" ?disabled=${this._saving} @click=${this._discard}>Discard</ha-button>
        <ha-button appearance="accent" ?disabled=${this._saving || invalid || this._checking} @click=${() => void this._save()}>
          ${this._saving ? "Saving…" : "Save"}
        </ha-button>
      </div>
    `;
  }

  private _renderProfileSelect(label = "Profile") {
    const names = Object.keys(this._draft?.profiles ?? {});
    return html`<ha-select
      class="profile-select"
      .label=${label}
      .options=${names.map((name) => ({ value: name, label: profileName(name) }))}
      .value=${this._profile}
      @selected=${(event: SelectEvent) => {
        event.stopPropagation();
        const value = event.detail.value;
        if (typeof value === "string" && value !== this._profile) {
          this._profile = value;
          this._selected = [];
          if (this.view === "entities") void this._loadEntities();
        }
      }}
    ></ha-select>`;
  }

  // ---- render: profile builder --------------------------------------------------------------

  private _impactFor(name: string): { now?: Impact; saved?: Impact } {
    return { now: this._check?.valid ? this._check.impact?.[name] : undefined, saved: this._data?.impact[name] };
  }

  private _renderStat(label: string, key: keyof Impact, name: string, tone: string) {
    const { now, saved } = this._impactFor(name);
    const value = now?.[key] ?? saved?.[key];
    const delta = now && saved ? now[key] - saved[key] : 0;
    return html`
      <div class="stat ${tone}">
        <div class="stat-value">
          ${value ?? "–"}
          ${delta ? html`<span class="delta ${delta > 0 ? "up" : "down"}">${delta > 0 ? "+" : ""}${delta}</span>` : nothing}
        </div>
        <div class="stat-label">${label}</div>
      </div>
    `;
  }

  private _renderProfileList() {
    const profiles = Object.keys(this._draft?.profiles ?? {});
    return html`
      <ha-card class="profile-list">
        <div class="card-head">
          <div>
            <h2 class="card-title">Profiles</h2>
          </div>
          <ha-button appearance="plain" size="s" @click=${() => (this._newProfile = { name: "", start: "empty" })}>
            <ha-icon slot="start" icon="mdi:plus"></ha-icon>
            New
          </ha-button>
        </div>
        <div class="list" role="listbox" aria-label="Profiles">
          ${profiles.map((name) => {
            const p = this._draft?.profiles[name] ?? {};
            const effective = this._draft ? resolveProfile(this._draft, name) : {};
            const impact = this._impactFor(name).now ?? this._impactFor(name).saved;
            const changed = !same(p, this._data?.policy.profiles[name]);
            return html`
              <button
                class="list-item ${name === this._profile ? "selected" : ""}"
                role="option"
                aria-selected=${name === this._profile}
                @click=${() => {
                  this._profile = name;
                }}
              >
                <span class="list-title">
                  ${profileName(name)}
                  ${changed ? html`<span class="dot" title="Unsaved changes"></span>` : nothing}
                </span>
                <span class="secondary">
                  ${p.inherit ? `Inherits ${profileName(p.inherit)} · ` : ""}${effective.ask_tier === false ? "No approvals" : "Approvals"}
                  ${impact ? html` · ${impact.read} read · ${impact.allow + impact.ask} control` : nothing}
                </span>
              </button>
            `;
          })}
        </div>
      </ha-card>
    `;
  }

  private _renderGeneral(name: string) {
    const draft = this._draft!;
    const own = draft.profiles[name] ?? {};
    const effective = resolveProfile(draft, name);
    const usage = this._data?.usage[name] ?? [];
    const usedByStatic = usage.some((u) => u.kind === "static");
    // Connections only: the client defaults are setup detail, not use.
    const connected = [...new Set(usage.filter((u) => u.kind !== "client").map((u) => u.name))];
    const inheritedBy = Object.entries(draft.profiles).filter(([, p]) => p.inherit === name).map(([n]) => n);
    const parents = Object.keys(draft.profiles).filter((n) => n !== name);
    const tools = this._data?.tools ?? [];
    const toolSet = new Set(effective.tools ?? tools.map((t) => t.name).filter((t) => !DEFAULT_TOOLS_EXCLUDED.has(t)));
    const askTier = effective.ask_tier ?? true;
    const canDelete = usage.length === 0 && inheritedBy.length === 0;
    return html`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${profileName(name)}</h2>
            <p class="card-subtitle">${connected.length ? `Used by ${connected.join(", ")}` : "Not used by any connection"}</p>
          </div>
          ${canDelete
            ? html`<ha-button
            appearance="plain"
            variant="danger"
            size="s"
            @click=${() => {
              this._edit((d) => {
                delete d.profiles[name];
              });
              this._profile = Object.keys(this._draft?.profiles ?? {})[0] ?? "";
            }}
          >
            <ha-icon slot="start" icon="mdi:delete-outline"></ha-icon>
            Delete
          </ha-button>`
            : nothing}
        </div>
        <div class="stats">
          ${this._renderStat("Can read", "read", name, "")} ${this._renderStat("Control directly", "allow", name, "allow")}
          ${this._renderStat("Control after approval", "ask", name, "ask")}
          <ha-button appearance="plain" size="s" class="stats-link" @click=${() => this._go("entities")}>
            See entities
            <ha-icon slot="end" icon="mdi:arrow-right"></ha-icon>
          </ha-button>
        </div>
        <div class="card-body">
          <ha-settings-row .narrow=${this.narrow}>
            <span slot="heading">Inherits from</span>
            <span slot="description">Rules this profile does not set come from the parent.</span>
            <ha-select
              .label=${"Parent"}
              .options=${[{ value: "_none", label: "Nothing" }, ...parents.map((p) => ({ value: p, label: profileName(p) }))]}
              .value=${own.inherit ?? "_none"}
              @selected=${(event: SelectEvent) => {
                event.stopPropagation();
                const value = event.detail.value;
                if (typeof value !== "string" || value === (own.inherit ?? "_none")) return;
                this._editProfile((p) => {
                  if (value !== "_none") p.inherit = value;
                  else delete p.inherit;
                });
              }}
            ></ha-select>
          </ha-settings-row>
          <ha-settings-row .narrow=${this.narrow}>
            <span slot="heading">Approval prompts</span>
            <span slot="description">
              ${usedByStatic
                ? "A static token uses this profile, so it cannot ask for approval."
                : "Off: actions that would need approval are denied instead."}
              ${own.ask_tier === undefined && own.inherit ? html` Inherited from ${profileName(own.inherit)}.` : nothing}
            </span>
            <ha-switch
              .checked=${askTier}
              .disabled=${usedByStatic && !askTier}
              @change=${(event: Event) => {
                const checked = (event.target as HTMLInputElement).checked;
                this._editProfile((p) => {
                  p.ask_tier = checked;
                });
              }}
            ></ha-switch>
          </ha-settings-row>
          <ha-settings-row .narrow=${this.narrow} class="tools-row">
            <span slot="heading">Tools</span>
            <span slot="description">
              ${own.tools === undefined ? (own.inherit ? `Inherited from ${profileName(own.inherit)}.` : "Default set.") : "Custom set."}
            </span>
            <div class="tool-chips">
              ${tools
                .filter((tool) => tool.available)
                .map(
                (tool) => html`
                  <ha-filter-chip
                    .label=${tool.name}
                    .selected=${toolSet.has(tool.name)}
                    @click=${() => {
                      const next = new Set(toolSet);
                      if (next.has(tool.name)) next.delete(tool.name);
                      else next.add(tool.name);
                      this._editProfile((p) => {
                        p.tools = [...next].sort();
                      });
                    }}
                  ></ha-filter-chip>
                `,
              )}
            </div>
          </ha-settings-row>
        </div>
      </ha-card>
    `;
  }

  private _renderRuleRow(verb: Verb, tier: TierName) {
    const draft = this._draft!;
    const own = this._ownsRule(verb, tier);
    const parent = draft.profiles[this._profile]?.inherit;
    const selector = this._effectiveRule(verb, tier);
    const askOff = verb === "control" && tier === "ask" && resolveProfile(draft, this._profile).ask_tier === false;
    const items = KINDS.flatMap(({ kind }) => (selector[kind] ?? []).map((value) => ({ kind, value })));
    return html`
      <div class="rule ${askOff ? "muted" : ""}">
        <div class="rule-head">
          <span class="badge ${tier}">${TIER_TEXT[tier]}</span>
          <span class="secondary">
            ${askOff ? "Approval prompts are off, so these are denied." : TIER_HELP[verb][tier]}
          </span>
        </div>
        <div class="chips">
          ${items.length === 0 ? html`<span class="secondary none">Nothing</span>` : nothing}
          ${items.map(({ kind, value }) => {
            const count = this._choiceCount(kind, value);
            return html`
              <span class="chip ${own ? "" : "inherited"}" title=${`${KIND_SINGULAR[kind]} ${value}`}>
                <ha-icon icon=${KINDS.find((k) => k.kind === kind)!.icon}></ha-icon>
                <span>${this._choiceLabel(kind, value)}</span>
                ${count !== undefined ? html`<span class="chip-count">${count}</span>` : nothing}
                <button
                  class="chip-x"
                  aria-label=${`Remove ${KIND_SINGULAR[kind]} ${this._choiceLabel(kind, value)}`}
                  @click=${() => this._removeFromRule(verb, tier, kind, value)}
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </span>
            `;
          })}
        </div>
        <div class="rule-actions">
          ${!own && parent
            ? html`<span class="secondary">From ${profileName(parent)}</span>`
            : nothing}
          ${own && parent
            ? html`<ha-button appearance="plain" size="s" @click=${() => this._setRule(verb, tier, null)}
                >Use ${profileName(parent)}'s</ha-button
              >`
            : nothing}
          <ha-button
            appearance="plain"
            size="s"
            @click=${() => {
              this._picker = { verb, tier };
              this._pickerSearch = "";
              this._pickerSelected = new Set();
              if (!this._entities) void this._loadEntities();
            }}
          >
            <ha-icon slot="start" icon="mdi:plus"></ha-icon>
            Add
          </ha-button>
        </div>
      </div>
    `;
  }

  private _renderRules(verb: Verb) {
    return html`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${verb === "read" ? "What agents can see" : "What agents can switch"}</h2>
            <p class="card-subtitle">
              ${verb === "read" ? "Anything unmatched stays hidden." : "Locks, alarms, cameras and AI never are always denied."}
            </p>
          </div>
        </div>
        <div class="card-body">${VERB_TIERS[verb].map((tier) => this._renderRuleRow(verb, tier))}</div>
      </ha-card>
    `;
  }

  private _renderGlobal() {
    const draft = this._draft!;
    const limits = draft.limits ?? {};
    const approvals = draft.approvals ?? {};
    const quiet = approvals.quiet_hours ?? null;
    const num = (value: string) => (value === "" ? undefined : Number(value));
    const field = (label: string, key: string, value: number | undefined, fallback: number, min: number, max: number, onChange: (v: number | undefined) => void) => html`
      <ha-input
        type="number"
        .label=${label}
        .min=${String(min)}
        .max=${String(max)}
        .placeholder=${String(fallback)}
        .value=${value === undefined ? "" : String(value)}
        @change=${(event: Event) => onChange(num((event.target as HTMLInputElement).value ?? ""))}
        data-key=${key}
      ></ha-input>
    `;
    const setLimit = (key: string) => (v: number | undefined) =>
      this._edit((d) => {
        const next = { ...(d.limits ?? {}) };
        if (v === undefined || Number.isNaN(v)) delete next[key];
        else next[key] = v;
        d.limits = next;
      });
    const setApproval = (key: "expiry_seconds" | "unlock_hours") => (v: number | undefined) =>
      this._edit((d) => {
        const next = { ...(d.approvals ?? {}) };
        if (v === undefined || Number.isNaN(v)) delete next[key];
        else next[key] = v;
        d.approvals = next;
      });
    return html`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Limits and approvals</h2>
          </div>
        </div>
        <div class="card-body padded grid">
          ${field("Entities per call", "entities_per_call", limits.entities_per_call, 10, 1, 50, setLimit("entities_per_call"))}
          ${field("Control calls per hour", "control_calls_per_hour", limits.control_calls_per_hour, 30, 1, 1000, setLimit("control_calls_per_hour"))}
          ${field("Read calls per minute", "read_calls_per_minute", limits.read_calls_per_minute, 60, 1, 600, setLimit("read_calls_per_minute"))}
          ${field("Approval expiry (seconds)", "expiry_seconds", approvals.expiry_seconds, 300, 60, 900, setApproval("expiry_seconds"))}
          ${field("Unlock for (hours)", "unlock_hours", approvals.unlock_hours, 2, 1, 24, setApproval("unlock_hours"))}
        </div>
        <div class="card-body">
          <ha-settings-row narrow>
            <span slot="heading">Quiet hours</span>
            <span slot="description"
              >Switches MCP Guard to Quiet at the start and back to Locked at the end. For anything smarter, set
              <code>select.mcpguard_mode</code> from a scene or automation.</span
            >
            <div class="quiet">
              ${quiet
                ? html`
                    <ha-input
                      type="time"
                      .label=${"From"}
                      .value=${quiet.start}
                      @change=${(event: Event) => {
                        const value = (event.target as HTMLInputElement).value;
                        this._edit((d) => {
                          d.approvals = { ...(d.approvals ?? {}), quiet_hours: { ...quiet, start: value.slice(0, 5) } };
                        });
                      }}
                    ></ha-input>
                    <ha-input
                      type="time"
                      .label=${"To"}
                      .value=${quiet.end}
                      @change=${(event: Event) => {
                        const value = (event.target as HTMLInputElement).value;
                        this._edit((d) => {
                          d.approvals = { ...(d.approvals ?? {}), quiet_hours: { ...quiet, end: value.slice(0, 5) } };
                        });
                      }}
                    ></ha-input>
                  `
                : nothing}
              <ha-switch
                .checked=${quiet !== null}
                @change=${(event: Event) => {
                  const on = (event.target as HTMLInputElement).checked;
                  this._edit((d) => {
                    d.approvals = { ...(d.approvals ?? {}), quiet_hours: on ? { start: "22:30", end: "07:00" } : null };
                  });
                }}
              ></ha-switch>
            </div>
          </ha-settings-row>
        </div>
      </ha-card>
    `;
  }

  private _renderProfiles() {
    if (!this._draft) return this._renderLoading();
    const name = this._profile;
    return html`
      <div class="builder ${this.narrow ? "narrow" : ""}">
        <div class="side">${this._renderProfileList()} ${this.narrow ? nothing : this._renderGlobal()}</div>
        <div class="stack main">
          ${name && this._draft.profiles[name]
            ? html`${this._renderGeneral(name)} ${this._renderRules("read")} ${this._renderRules("control")}`
            : html`<ha-card><div class="empty"><div class="empty-title">No profile selected</div></div></ha-card>`}
          ${this.narrow ? this._renderGlobal() : nothing}
        </div>
      </div>
    `;
  }

  // ---- render: picker dialog -----------------------------------------------------------------

  private _pickerOptions(): { value: string; label: string; secondary: string; count?: number }[] {
    const kind = this._pickerKind;
    const query = this._pickerSearch.trim().toLowerCase();
    const current = this._picker ? new Set(this._effectiveRule(this._picker.verb, this._picker.tier)[kind] ?? []) : new Set<string>();
    let options: { value: string; label: string; secondary: string; count?: number }[];
    if (kind === "entity_ids") {
      options = (this._entities?.rows ?? []).map((row) => ({
        value: row.entity_id,
        label: row.name,
        secondary: [row.entity_id, row.area, row.integration].filter(Boolean).join(" · "),
      }));
    } else if (kind === "domains") {
      options = (this._data?.choices.domains ?? []).map((c) => ({ value: c.value, label: humanize(c.value), secondary: c.value, count: c.count }));
    } else {
      options = (this._data?.choices[kind] ?? []).map((c) => ({ value: c.value, label: c.label, secondary: c.value, count: c.count }));
    }
    return options.filter(
      (o) => !current.has(o.value) && (!query || o.label.toLowerCase().includes(query) || o.secondary.toLowerCase().includes(query)),
    );
  }

  private _confirmPicker(): void {
    if (!this._picker) return;
    const { verb, tier } = this._picker;
    const next = clone(this._effectiveRule(verb, tier));
    next[this._pickerKind] = [...(next[this._pickerKind] ?? []), ...this._pickerSelected];
    this._setRule(verb, tier, next);
    this._picker = undefined;
  }

  private _renderPicker() {
    if (!this._picker) return nothing;
    const { verb, tier } = this._picker;
    const options = this._pickerOptions();
    const shown = options.slice(0, PICKER_LIMIT);
    const selected = this._pickerSelected;
    return html`
      <ha-dialog
        open
        width="large"
        header-title=${`Add to ${verb === "read" ? "read" : "control"}: ${TIER_TEXT[tier]}`}
        @closed=${() => (this._picker = undefined)}
      >
        <div class="picker">
          <div class="kind-tabs" role="tablist">
            ${KINDS.map(
              ({ kind, title, icon }) => html`
                <button
                  class="kind ${kind === this._pickerKind ? "active" : ""}"
                  role="tab"
                  aria-selected=${kind === this._pickerKind}
                  @click=${() => {
                    this._pickerKind = kind;
                    this._pickerSelected = new Set();
                  }}
                >
                  <ha-icon icon=${icon}></ha-icon>${title}
                </button>
              `,
            )}
          </div>
          ${this._pickerKind === "labels"
            ? html`<p class="secondary hint">Prefer labels: they follow devices around and are visible in Home Assistant.</p>`
            : this._pickerKind === "entity_ids"
              ? html`<p class="secondary hint">Single entities are hard to keep track of. Consider a label instead.</p>`
              : nothing}
          <ha-input
            class="picker-search"
            .label=${"Search"}
            autofocus
            .value=${this._pickerSearch}
            @input=${(event: Event) => {
              this._pickerSearch = (event.target as HTMLInputElement).value ?? "";
            }}
          ></ha-input>
          <div class="picker-list" role="listbox" aria-multiselectable="true">
            ${shown.length === 0
              ? html`<div class="empty"><div class="empty-text">Nothing to add${this._pickerSearch ? " matches your search" : ""}.</div></div>`
              : shown.map(
                  (option) => html`
                    <label class="picker-row">
                      <ha-checkbox
                        .checked=${selected.has(option.value)}
                        @change=${(event: Event) => {
                          const next = new Set(selected);
                          if ((event.target as HTMLInputElement).checked) next.add(option.value);
                          else next.delete(option.value);
                          this._pickerSelected = next;
                        }}
                      ></ha-checkbox>
                      <span class="picker-main">
                        <span>${option.label}</span>
                        <span class="secondary">${option.secondary}</span>
                      </span>
                      ${option.count !== undefined
                        ? html`<span class="secondary">${option.count} ${option.count === 1 ? "entity" : "entities"}</span>`
                        : nothing}
                    </label>
                  `,
                )}
          </div>
          ${options.length > shown.length
            ? html`<p class="secondary hint">Showing ${shown.length} of ${options.length}. Search to narrow down.</p>`
            : nothing}
        </div>
        <ha-dialog-footer slot="footer">
          <ha-button slot="secondaryAction" appearance="plain" @click=${() => (this._picker = undefined)}>Cancel</ha-button>
          <ha-button slot="primaryAction" ?disabled=${selected.size === 0} @click=${this._confirmPicker}>
            Add ${selected.size || ""}
          </ha-button>
        </ha-dialog-footer>
      </ha-dialog>
    `;
  }

  private _renderNewProfile() {
    if (!this._newProfile) return nothing;
    const draft = this._draft!;
    const id = slug(this._newProfile.name);
    const exists = Boolean(draft.profiles[id]);
    const valid = PROFILE_NAME.test(id) && !exists && this._newProfile.name.trim() !== "";
    const start = this._newProfile.start;
    const create = () => {
      if (!valid) return;
      this._edit((d) => {
        const [mode, from] = start.split(":");
        if (mode === "inherit" && from) {
          d.profiles[id] = { inherit: from };
        } else if (mode === "copy" && from) {
          const copy = clone(d.profiles[from] ?? {});
          delete copy.inherit;
          d.profiles[id] = copy;
        } else {
          d.profiles[id] = { ask_tier: true };
        }
      });
      this._profile = id;
      this._newProfile = undefined;
    };
    const names = Object.keys(draft.profiles);
    return html`
      <ha-dialog open header-title="New profile" width="medium" @closed=${() => (this._newProfile = undefined)}>
        <div class="stack">
          <ha-input
            .label=${"Name"}
            autofocus
            .value=${this._newProfile.name}
            .hint=${this._newProfile.name ? `ID: ${id}${exists ? " (already exists)" : ""}` : "For example: Kitchen assistant"}
            @input=${(event: Event) => {
              this._newProfile = { ...this._newProfile!, name: (event.target as HTMLInputElement).value ?? "" };
            }}
            @keydown=${(event: KeyboardEvent) => {
              if (event.key === "Enter") create();
            }}
          ></ha-input>
          <ha-select
            .label=${"Start from"}
            .options=${[
              { value: "empty", label: "Nothing (sees and controls nothing)" },
              ...names.map((n) => ({ value: `inherit:${n}`, label: `Inherit ${profileName(n)}`, secondary: "Follows its changes" })),
              ...names.map((n) => ({ value: `copy:${n}`, label: `Copy of ${profileName(n)}`, secondary: "Independent copy" })),
            ]}
            .value=${start}
            @selected=${(event: SelectEvent) => {
              event.stopPropagation();
              this._newProfile = { ...this._newProfile!, start: String(event.detail.value ?? "") };
            }}
          ></ha-select>
        </div>
        <ha-dialog-footer slot="footer">
          <ha-button slot="secondaryAction" appearance="plain" @click=${() => (this._newProfile = undefined)}>Cancel</ha-button>
          <ha-button slot="primaryAction" ?disabled=${!valid} @click=${create}>Create</ha-button>
        </ha-dialog-footer>
      </ha-dialog>
    `;
  }

  // ---- render: entity explorer -------------------------------------------------------------

  private _columns() {
    // Cells render inside ha-data-table's shadow root, where this element's classes do not apply.
    const colour: Record<string, string> = {
      allow: "var(--success-color, #43a047)",
      ask: "var(--warning-color, #ff9800)",
      read: "var(--primary-text-color)",
      deny: "var(--secondary-text-color)",
    };
    const secondary = "color:var(--secondary-text-color);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap";
    return {
      icon: {
        title: "",
        type: "icon",
        template: (row: EntityRow) =>
          html`<ha-icon style="color:var(--secondary-text-color)" icon=${domainIcon(row.domain)}></ha-icon>`,
      },
      name: {
        title: "Entity",
        main: true,
        sortable: true,
        direction: "asc",
        flex: 3,
        template: (row: EntityRow) => html`<div style="display:flex;flex-direction:column;min-width:0;overflow:hidden">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${row.name}</span>
          <span style=${secondary}>${row.entity_id}</span>
        </div>`,
      },
      entity_id: { title: "Entity ID", hidden: true },
      area: { title: "Area", sortable: true, groupable: true, flex: 1, hidden: this.narrow },
      floor: { title: "Floor", sortable: true, groupable: true, flex: 1, hidden: true },
      integration: { title: "Integration", sortable: true, groupable: true, flex: 1, hidden: true },
      access_rank: {
        title: "Access",
        sortable: true,
        showNarrow: true,
        minWidth: "96px",
        maxWidth: "120px",
        template: (row: EntityRow & { access: string }) =>
          html`<span
            style="color:${colour[row.access] ?? colour.deny};font-weight:${row.access === "allow" || row.access === "ask" ? 500 : 400}"
            >${ACCESS_TEXT[row.access]}</span
          >`,
      },
      why: {
        title: "Why",
        flex: 2,
        hidden: this.narrow,
        template: (row: EntityRow) =>
          html`<span style=${secondary}>${this._ruleText(row.control !== "deny" ? row.control_rule : row.read_rule)}</span>`,
      },
      labels: {
        title: "Labels",
        minWidth: "72px",
        maxWidth: "88px",
        hidden: this.narrow,
        template: (row: EntityRow) =>
          html`${row.ai.map(
              (role) =>
                html`<ha-icon
                  title=${ROLE_TEXT[role] ?? role}
                  style="color:var(--secondary-text-color);--mdc-icon-size:18px;margin-right:4px"
                  icon=${ROLE_ICON[role] ?? "mdi:label-outline"}
                ></ha-icon>`,
            )}${row.anytime
              ? html`<ha-icon
                  title="AI anytime: usable while MCP Guard is locked"
                  style="color:var(--primary-color);--mdc-icon-size:18px"
                  icon="mdi:clock-check-outline"
                ></ha-icon>`
              : nothing}`,
      },
    };
  }

  private _filterSelect(key: string, label: string, options: { value: string; label: string }[]) {
    return html`<ha-select
      class="filter"
      .label=${label}
      .options=${[{ value: "", label: "All" }, ...options]}
      .value=${this._filters[key] ?? ""}
      @selected=${(event: SelectEvent) => {
        event.stopPropagation();
        this._filters = { ...this._filters, [key]: String(event.detail.value ?? "") };
      }}
    ></ha-select>`;
  }

  /** Active entity filters (other than search) as removable chips. */
  private _renderFilterChips() {
    const names: Record<string, Record<string, string>> = {
      access: { read: "Visible", allow: "Switch", ask: "Ask to switch", hidden: "Hidden" },
      ai: { ...ROLE_TEXT, none: "No AI label" },
      anytime: { yes: "Usable while locked", no: "Only when unlocked" },
    };
    const choices = this._data?.choices ?? {};
    const lists: Record<string, { value: string; label?: string }[] | undefined> = {
      area: choices.areas,
      floor: choices.floors,
      integration: choices.integrations,
    };
    return Object.entries(this._filters)
      .filter(([key, value]) => key !== "search" && value)
      .map(([key, value]) => {
        const label =
          names[key]?.[value] ?? lists[key]?.find((c) => c.value === value)?.label ?? (key === "domain" ? humanize(value) : value);
        return html`<button class="chip" title="Remove filter" @click=${() => (this._filters = { ...this._filters, [key]: "" })}>
          ${label}<ha-icon icon="mdi:close"></ha-icon>
        </button>`;
      });
  }

  private _renderEntities() {
    const data = this._entities;
    const rows = this._filteredRows();
    const all = data?.rows ?? [];
    const choices = this._data?.choices ?? {};
    const counts = { read: 0, allow: 0, ask: 0 };
    for (const row of all) {
      if (row.read !== "deny") counts.read += 1;
      if (row.control === "allow") counts.allow += 1;
      if (row.control === "ask") counts.ask += 1;
    }
    const tableData = rows.map((row) => {
      const access = row.read === "deny" ? "hidden" : row.control === "deny" ? "read" : row.control;
      return { ...row, access, access_rank: ACCESS_RANK[access] ?? 3 };
    });
    const filtered = Object.values(this._filters).some(Boolean);
    return html`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Entities</h2>
              ${this._dirty ? html`<p class="card-subtitle"><strong>Showing unsaved changes.</strong></p>` : nothing}
            </div>
            ${this._renderProfileSelect()}
          </div>
          <p class="summary secondary">
            ${counts.read} of ${all.length} visible · ${counts.allow} switch directly · ${counts.ask} after approval${Object.entries(
              data?.hidden ?? {},
            )
              .filter(([key]) => key === "ha_hidden")
              .map(([, n]) => ` · ${n} hidden in Home Assistant`)}
          </p>
          <div class="filters">
            <ha-input
              class="search"
              .label=${"Search"}
              .placeholder=${"Name or entity ID"}
              .value=${this._filters.search ?? ""}
              @input=${(event: Event) => {
                this._filters = { ...this._filters, search: (event.target as HTMLInputElement).value ?? "" };
              }}
            ></ha-input>
            <ha-button appearance="plain" size="s" @click=${() => (this._showFilters = !this._showFilters)}>
              <ha-icon slot="start" icon="mdi:filter-variant"></ha-icon>${this._showFilters ? "Hide filters" : "Filters"}
            </ha-button>
            ${this._showFilters ? nothing : this._renderFilterChips()}
            ${filtered
              ? html`<ha-button
                  appearance="plain"
                  size="s"
                  @click=${() => {
                    this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "", anytime: "" };
                  }}
                  >Clear</ha-button
                >`
              : nothing}
          </div>
          ${this._showFilters ? html`<div class="filters">
            ${this._filterSelect("access", "Access", [
              { value: "read", label: "Visible" },
              { value: "allow", label: "Switch" },
              { value: "ask", label: "Ask to switch" },
              { value: "hidden", label: "Hidden" },
            ])}
            ${this._filterSelect("area", "Area", (choices.areas ?? []).filter((c) => c.count).map((c) => ({ value: c.value, label: c.label })))}
            ${this._filterSelect("floor", "Floor", (choices.floors ?? []).filter((c) => c.count).map((c) => ({ value: c.value, label: c.label })))}
            ${this._filterSelect("integration", "Integration", (choices.integrations ?? []).map((c) => ({ value: c.value, label: c.label })))}
            ${this._filterSelect("domain", "Domain", (choices.domains ?? []).map((c) => ({ value: c.value, label: humanize(c.value) })))}
            ${this._filterSelect("ai", "AI label", [
              ...Object.entries(ROLE_TEXT).map(([value, label]) => ({ value, label })),
              { value: "none", label: "No AI label" },
            ])}
            ${this._filterSelect("anytime", "Anytime", [
              { value: "yes", label: "Usable while locked" },
              { value: "no", label: "Only when unlocked" },
            ])}
          </div>` : nothing}
          ${this._selected.length
            ? html`<div class="bulk" role="region" aria-label="Bulk label">
                <strong>${this._selected.length} selected</strong>
                <span class="secondary">Set the AI label (applies to every profile):</span>
                ${Object.entries(ROLE_TEXT).map(
                  ([role, label]) =>
                    html`<ha-button size="s" appearance="filled" ?disabled=${this._bulkBusy} @click=${() => void this._applyLabel(role)}
                      >${label}</ha-button
                    >`,
                )}
                <ha-button size="s" appearance="plain" ?disabled=${this._bulkBusy} @click=${() => void this._applyLabel(null)}
                  >Remove AI labels</ha-button
                >
                <span class="secondary">While locked:</span>
                <ha-button size="s" appearance="outlined" ?disabled=${this._bulkBusy} @click=${() => void this._applyLabel(null, true)}
                  >Allow anytime</ha-button
                >
                <ha-button size="s" appearance="plain" ?disabled=${this._bulkBusy} @click=${() => void this._applyLabel(null, false)}
                  >Remove anytime</ha-button
                >
              </div>`
            : nothing}
          <div class="table-wrap">
            ${!data
              ? this._renderLoading()
              : html`<ha-data-table
                  .hass=${this.hass}
                  .narrow=${this.narrow}
                  .columns=${this._columns()}
                  .data=${tableData}
                  .id=${"entity_id"}
                  selectable
                  clickable
                  .noDataText=${filtered ? "No entities match these filters." : "No entities."}
                  @selection-changed=${(event: CustomEvent<{ value: string[] }>) => {
                    this._selected = event.detail.value;
                  }}
                  @row-click=${(event: CustomEvent<{ id: string }>) => {
                    this.dispatchEvent(
                      new CustomEvent("hass-more-info", { detail: { entityId: event.detail.id }, bubbles: true, composed: true }),
                    );
                  }}
                ></ha-data-table>`}
            ${this._entitiesLoading && data ? html`<div class="table-busy"><ha-spinner size="small"></ha-spinner></div>` : nothing}
          </div>
        </ha-card>
      </div>
    `;
  }

  // ---- render: YAML -----------------------------------------------------------------------------

  private _renderConfig() {
    const check = this._check;
    const editor = customElements.get("ha-code-editor")
      ? html`<ha-code-editor
          mode="yaml"
          .hass=${this.hass}
          .value=${this._yaml}
          autocomplete-entities
          @value-changed=${(event: CustomEvent<{ value: string }>) => {
            this._yaml = event.detail.value;
            this._yamlDirty = true;
            this._check = undefined;
            this._message = "";
          }}
        ></ha-code-editor>`
      : html`<textarea
          class="fallback-editor"
          spellcheck="false"
          .value=${this._yaml}
          @input=${(event: Event) => {
            this._yaml = (event.target as HTMLTextAreaElement).value;
            this._yamlDirty = true;
            this._check = undefined;
          }}
        ></textarea>`;
    const names = Object.keys({ ...(this._data?.impact ?? {}), ...(check?.impact ?? {}) });
    return html`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Policy as YAML</h2>
              <p class="card-subtitle">Nothing changes for agents until you save.</p>
            </div>
            <div class="head-actions">
              <ha-button appearance="plain" size="s" @click=${() => void navigator.clipboard?.writeText(this._yaml)}>
                <ha-icon slot="start" icon="mdi:content-copy"></ha-icon>Copy
              </ha-button>
              <ha-button appearance="plain" size="s" @click=${this._downloadYaml}>
                <ha-icon slot="start" icon="mdi:download"></ha-icon>Download
              </ha-button>
              <ha-button size="s" ?disabled=${this._checking} @click=${() => void this._applyYaml()}>
                <ha-icon slot="start" icon="mdi:check-decagram-outline"></ha-icon>Check
              </ha-button>
            </div>
          </div>
          <div class="editor">${editor}</div>
        </ha-card>
        ${check?.valid && names.length
          ? html`<ha-card>
              <div class="card-head">
                <div>
                  <h2 class="card-title">Impact</h2>
                </div>
              </div>
              <div class="card-body">
                <table class="impact">
                  <thead>
                    <tr>
                      <th>Profile</th>
                      <th>Can read</th>
                      <th>Control directly</th>
                      <th>After approval</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${names.map((name) => {
                      const now = check.impact?.[name];
                      const was = this._data?.impact[name];
                      const cell = (key: keyof Impact) => {
                        const n = now?.[key];
                        const delta = now && was ? now[key] - was[key] : 0;
                        return html`<td>
                          ${n ?? "removed"}
                          ${delta ? html`<span class="delta ${delta > 0 ? "up" : "down"}">${delta > 0 ? "+" : ""}${delta}</span>` : nothing}
                          ${now && !was ? html`<span class="delta up">new</span>` : nothing}
                        </td>`;
                      };
                      return html`<tr>
                        <td>${profileName(name)}</td>
                        ${cell("read")} ${cell("allow")} ${cell("ask")}
                      </tr>`;
                    })}
                  </tbody>
                </table>
              </div>
            </ha-card>`
          : nothing}
      </div>
    `;
  }

  // ---- render -------------------------------------------------------------------------------

  private _go(view: AccessView): void {
    this.dispatchEvent(new CustomEvent("mcpguard-navigate", { detail: { view }, bubbles: true, composed: true }));
  }

  private _renderLoading(): TemplateResult {
    return html`<div class="empty"><ha-spinner></ha-spinner></div>`;
  }

  protected override render() {
    if (!this._data || !this._draft) return html`${this._renderNotices()}${this._renderLoading()}`;
    return html`
      ${this._renderNotices()}
      ${this.view === "profiles" ? this._renderProfiles() : this.view === "entities" ? this._renderEntities() : this._renderConfig()}
      ${this._renderSaveBar()} ${this._renderPicker()} ${this._renderNewProfile()}
    `;
  }

  static override styles = [
    baseStyles,
    css`
      :host {
        display: block;
      }
      :host([hidden]) {
        display: none;
      }
      .notice {
        display: block;
        margin-bottom: 16px;
      }
      .errors {
        margin: 4px 0 0;
        padding-left: 18px;
      }
      .mono {
        font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
        font-size: 12px;
      }
      .builder {
        align-items: start;
        display: grid;
        gap: 16px;
        grid-template-columns: minmax(240px, 300px) 1fr;
      }
      .builder.narrow {
        grid-template-columns: 1fr;
      }
      .side {
        display: flex;
        flex-direction: column;
        gap: 16px;
        position: sticky;
        top: 16px;
      }
      .builder.narrow .side {
        position: static;
      }
      .main {
        min-width: 0;
      }
      .list {
        display: flex;
        flex-direction: column;
        padding: 6px;
      }
      .list-item {
        background: none;
        border: none;
        border-radius: 10px;
        color: inherit;
        cursor: pointer;
        display: flex;
        flex-direction: column;
        font: inherit;
        gap: 2px;
        padding: 10px 12px;
        text-align: left;
      }
      .list-item:hover {
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
      }
      .list-item.selected {
        background: color-mix(in srgb, var(--primary-color) 12%, transparent);
      }
      .list-item:focus-visible {
        outline: 2px solid var(--primary-color);
      }
      .list-title {
        align-items: center;
        display: flex;
        font-weight: 500;
        gap: 6px;
      }
      .dot {
        background: var(--warning-color, #ff9800);
        border-radius: 50%;
        height: 8px;
        width: 8px;
      }
      .stats {
        align-items: stretch;
        border-bottom: 1px solid var(--divider-color);
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        padding: 14px 20px;
      }
      .stat {
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
        border-radius: 12px;
        flex: 1 1 120px;
        padding: 10px 14px;
      }
      .stat.allow {
        background: color-mix(in srgb, var(--success-color, #43a047) 10%, transparent);
      }
      .stat.ask {
        background: color-mix(in srgb, var(--warning-color, #ff9800) 12%, transparent);
      }
      .stat-value {
        font-size: 22px;
        font-weight: 500;
      }
      .stat-label {
        color: var(--secondary-text-color);
        font-size: 12.5px;
      }
      .stats-link {
        align-self: center;
      }
      .delta {
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 500;
        margin-left: 4px;
        padding: 0 6px;
        vertical-align: middle;
      }
      .delta.up {
        background: color-mix(in srgb, var(--success-color, #43a047) 15%, transparent);
        color: var(--success-color, #43a047);
      }
      .delta.down {
        background: color-mix(in srgb, var(--error-color, #db4437) 15%, transparent);
        color: var(--error-color, #db4437);
      }
      ha-settings-row {
        padding: 0;
      }
      ha-settings-row + ha-settings-row {
        border-top: 1px solid var(--divider-color);
      }
      .tools-row {
        align-items: flex-start;
      }
      .tool-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        justify-content: flex-end;
        max-width: 420px;
      }
      .rule {
        display: grid;
        gap: 8px;
        grid-template-columns: 1fr auto;
        padding: 14px 0;
      }
      .rule + .rule {
        border-top: 1px solid var(--divider-color);
      }
      .rule.muted .chips {
        opacity: 0.55;
      }
      .rule-head {
        align-items: center;
        display: flex;
        gap: 10px;
        grid-column: 1 / -1;
      }
      .chips {
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        min-width: 0;
      }
      .none {
        padding: 4px 0;
      }
      .chip {
        align-items: center;
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.1));
        border: 1px solid transparent;
        border-radius: 8px;
        display: inline-flex;
        font-size: 13px;
        gap: 6px;
        max-width: 100%;
        padding: 3px 4px 3px 8px;
      }
      .chip.inherited {
        background: none;
        border: 1px dashed var(--divider-color);
        color: var(--secondary-text-color);
      }
      .chip ha-icon {
        --mdc-icon-size: 16px;
        color: var(--secondary-text-color);
      }
      .chip > span:first-of-type {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .chip-count {
        color: var(--secondary-text-color);
        font-size: 11.5px;
      }
      .chip-x {
        align-items: center;
        background: none;
        border: none;
        border-radius: 50%;
        cursor: pointer;
        display: inline-flex;
        height: 22px;
        justify-content: center;
        padding: 0;
        width: 22px;
      }
      .chip-x:hover {
        background: var(--divider-color);
      }
      .rule-actions {
        align-items: center;
        display: flex;
        gap: 6px;
        justify-content: flex-end;
      }
      .grid {
        display: grid;
        gap: 12px;
        grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
      }
      .quiet {
        align-items: center;
        display: flex;
        gap: 8px;
      }
      .quiet ha-input {
        width: 120px;
      }
      .save-bar {
        align-items: center;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color);
        border-radius: 14px;
        bottom: 16px;
        box-shadow: 0 6px 24px rgba(0, 0, 0, 0.16);
        display: flex;
        gap: 12px;
        margin: 16px auto 0;
        max-width: 640px;
        padding: 10px 12px 10px 16px;
        position: sticky;
        z-index: 5;
      }
      .save-bar ha-icon {
        color: var(--warning-color, #ff9800);
      }
      .save-text {
        display: flex;
        flex: 1;
        flex-direction: column;
        min-width: 0;
      }
      .picker {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .kind-tabs {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .kind {
        align-items: center;
        background: none;
        border: 1px solid var(--divider-color);
        border-radius: 999px;
        color: inherit;
        cursor: pointer;
        display: inline-flex;
        font: inherit;
        font-size: 13px;
        gap: 6px;
        padding: 4px 12px 4px 8px;
      }
      .kind ha-icon {
        --mdc-icon-size: 16px;
      }
      .kind.active {
        background: color-mix(in srgb, var(--primary-color) 14%, transparent);
        border-color: transparent;
        color: var(--primary-color);
      }
      .hint {
        margin: 0;
      }
      .picker-list {
        border: 1px solid var(--divider-color);
        border-radius: 10px;
        max-height: 46vh;
        overflow: auto;
      }
      .picker-row {
        align-items: center;
        cursor: pointer;
        display: flex;
        gap: 8px;
        padding: 2px 12px 2px 4px;
      }
      .picker-row + .picker-row {
        border-top: 1px solid var(--divider-color);
      }
      .picker-main {
        display: flex;
        flex: 1;
        flex-direction: column;
        min-width: 0;
        padding: 6px 0;
      }
      .picker-main .secondary {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .summary {
        font-size: 13px;
        margin: 0;
        padding: 12px 20px 0;
      }
      .chip {
        align-items: center;
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
        border: 0;
        border-radius: 999px;
        color: var(--primary-text-color);
        cursor: pointer;
        display: inline-flex;
        font: inherit;
        font-size: 12.5px;
        gap: 4px;
        padding: 3px 6px 3px 10px;
      }
      .chip ha-icon {
        --mdc-icon-size: 14px;
      }
      .filters {
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 8px 10px;
        padding: 12px 20px;
      }
      .filters .search {
        flex: 1 1 220px;
      }
      .filters .filter {
        min-width: 140px;
      }
      .profile-select {
        min-width: 200px;
      }
      .bulk {
        align-items: center;
        background: color-mix(in srgb, var(--primary-color) 8%, transparent);
        display: flex;
        flex-wrap: wrap;
        gap: 8px 10px;
        padding: 10px 20px;
      }
      .table-wrap {
        border-top: 1px solid var(--divider-color);
        height: max(420px, calc(100vh - 420px));
        position: relative;
      }
      ha-data-table {
        height: 100%;
        --data-table-border-width: 0;
      }
      .table-busy {
        position: absolute;
        right: 16px;
        top: 12px;
      }
      .cell-name {
        display: flex;
        flex-direction: column;
        min-width: 0;
      }
      .cell-name .secondary {
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .row-icon {
        color: var(--secondary-text-color);
      }
      .head-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .editor {
        padding: 0 0 4px;
      }
      ha-code-editor {
        --code-mirror-max-height: 65vh;
        display: block;
      }
      .fallback-editor {
        border: none;
        font-family: var(--code-font-family, ui-monospace, monospace);
        font-size: 13px;
        min-height: 60vh;
        padding: 16px 20px;
        resize: vertical;
        width: 100%;
      }
      .impact {
        border-collapse: collapse;
        width: 100%;
      }
      .impact th,
      .impact td {
        border-bottom: 1px solid var(--divider-color);
        font-size: 13.5px;
        padding: 10px 8px;
        text-align: left;
      }
      .impact th {
        color: var(--secondary-text-color);
        font-weight: 500;
      }
      .impact tr:last-child td {
        border-bottom: none;
      }
    `,
  ];
}

if (!customElements.get("mcpguard-access")) customElements.define("mcpguard-access", McpGuardAccess);

declare global {
  interface HTMLElementTagNameMap {
    "mcpguard-access": McpGuardAccess;
  }
}
