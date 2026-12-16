import { LitElement, css, html, nothing, type PropertyValues } from "lit";

import "./access";
import type { AccessView, McpGuardAccess } from "./access";
import { errorMessage, humanize, profileName, type HomeAssistant } from "./shared";

type TabId = "connections" | "activity" | AccessView;
const TABS: { id: TabId; label: string }[] = [
  { id: "connections", label: "Connections" },
  { id: "activity", label: "Activity" },
  { id: "profiles", label: "Profiles" },
  { id: "entities", label: "Entities" },
  { id: "config", label: "Config" },
];
const ACCESS_VIEWS: readonly string[] = ["profiles", "entities", "config"];

interface ProfileInfo {
  name: string;
  ask_tier: boolean;
  tools: string[];
}

interface ClientInfo {
  client_id: string;
  name: string;
  profile: string;
}

interface ProfilesResponse {
  profiles: ProfileInfo[];
  clients: ClientInfo[];
}

interface ConnectionInfo {
  id: string;
  client_id: string;
  client_name: string;
  profile: string;
  kind: "oauth" | "static";
  created_at: number;
  approved_by: string | null;
  last_used_at: number | null;
  last_ip: string | null;
  revoked: boolean;
  locked: boolean;
  unlocked_until: number | null;
}

interface ConnectionRequest {
  id: string;
  client: string;
  client_id: string;
  profile: string;
  words: string;
  status: string;
  prompt_id: string | null;
}

interface AuditRecord {
  id: string;
  ts: string;
  event: string;
  connection_id: string | null;
  client: string | null;
  profile: string | null;
  tool: string | null;
  args: unknown;
  resolved_entities: string[];
  decision: string | null;
  rule: string | null;
  proposal_id: string | null;
  approver: string | null;
  outcome: string | null;
  ha_result: unknown;
  idempotency_key: string | null;
  duration_ms: number | null;
  source_ip: string | null;
  detail: Record<string, unknown>;
}

interface StatusInfo {
  connector_url: string | null;
  kill_switch: string | null;
  enabled: boolean;
  mode: AccessMode;
  mode_entity: string | null;
  quiet_hours: { start: string; end: string } | null;
  unlock_hours: number | null;
  policy_valid: boolean;
  issues: string[];
}

type AccessMode = "open" | "locked" | "quiet";

// §10.8: one control for the access mode; the kill switch is the "Off" beside it.
const MODES: { value: AccessMode; label: string; icon: string; help: string }[] = [
  {
    value: "quiet",
    label: "Quiet",
    icon: "mdi:weather-night",
    help: "Only AI anytime entities work, and nothing is sent to your phone.",
  },
  {
    value: "locked",
    label: "Locked",
    icon: "mdi:lock-outline",
    help: "Clients reach only AI anytime entities until you unlock them from the prompt on your phone.",
  },
  {
    value: "open",
    label: "Open",
    icon: "mdi:lock-open-variant-outline",
    help: "Clients can use everything their profile allows.",
  },
];

interface Choice {
  value: string;
  label: string;
}

interface Facets {
  clients: string[];
  tools: string[];
  areas?: Choice[];
  floors?: Choice[];
  integrations?: Choice[];
}

interface AuditResponse {
  records: AuditRecord[];
  facets: Facets;
}

interface SelectOption {
  value: string;
  label: string;
  secondary?: string;
  disabled?: boolean;
}

type SelectEvent = CustomEvent<{ value?: string | number }>;

const DECISION_LABEL: Record<string, string> = { allow: "Allowed", deny: "Denied", ask: "Asked" };

/** Entity IDs an agent named in a tool call's arguments (get_state, get_history, control). */
function namedEntities(args: unknown): string[] {
  if (!args || typeof args !== "object") return [];
  const a = args as Record<string, unknown>;
  const target = (a.target && typeof a.target === "object" ? a.target : {}) as Record<string, unknown>;
  const ids = [a.entity_ids, a.entity_id, target.entity_id].flatMap((v) => (Array.isArray(v) ? v : v ? [v] : []));
  const clean = ids
    .filter((v): v is string => typeof v === "string")
    .flatMap((v) => v.split(","))
    .map((v) => v.trim().toLowerCase())
    .filter((v) => /^[a-z_]+\.[a-z0-9_]+$/.test(v));
  return [...new Set(clean)].slice(0, 20);
}

function formatDuration(seconds: number): string {
  // Compact on purpose: badges capitalise words, and "1h 59m" survives that.
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours}h ${rest}m` : `${hours}h`;
}

function releaseSubscription(unsubscribe: () => void | Promise<void>): void {
  try {
    void Promise.resolve(unsubscribe()).catch(() => undefined);
  } catch {
    // The socket may already be gone.
  }
}

// Audit `rule` codes that are not label rules, in words (§15.1).
const RULE_TEXT: Record<string, string> = {
  kill_switch: "MCP Guard was off",
  rate_limit: "rate limited",
  policy_invalid: "policy invalid",
  profile_missing: "profile missing",
  audit_unavailable: "audit storage unavailable",
  empty: "no entity matched",
  group_depth: "groups nested too deep",
  invariant: "always denied",
  locked: "locked (not AI anytime)",
  quiet: "quiet mode",
  unresolved: "entity missing or hidden",
  read_denied: "not readable",
  default: "not labelled",
  "limit:entities_per_call": "too many entities in one call",
};

function ruleText(rule: string): string {
  if (RULE_TEXT[rule]) return RULE_TEXT[rule];
  if (rule.startsWith("label:")) return `label ${rule.slice(6).replaceAll("_", " ")}`;
  return rule.replaceAll("_", " ");
}

class McpGuardPanel extends LitElement {
  static override properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    route: { attribute: false },
    panel: { attribute: false },
    _tab: { state: true },
    _loading: { state: true },
    _loadError: { state: true },
    _actionError: { state: true },
    _profiles: { state: true },
    _clients: { state: true },
    _connections: { state: true },
    _requests: { state: true },
    _records: { state: true },
    _decisionFilter: { state: true },
    _busy: { state: true },
    _revokeTarget: { state: true },
    _revokeError: { state: true },
    _createOpen: { state: true },
    _createName: { state: true },
    _createProfile: { state: true },
    _createError: { state: true },
    _creating: { state: true },
    _createdToken: { state: true },
    _copied: { state: true },
    _status: { state: true },
    _copiedConnect: { state: true },
    _toggling: { state: true },
    _clientFilter: { state: true },
    _toolFilter: { state: true },
    _entityFilter: { state: true },
    _facets: { state: true },
    _placeFilter: { state: true },
    _showConnect: { state: true },
    _expanded: { state: true },
    _showFilters: { state: true },
  };

  declare hass: HomeAssistant | undefined;
  declare narrow: boolean;
  declare route: { prefix?: string; path?: string } | undefined;
  declare panel: unknown;
  declare _tab: TabId;
  declare _loading: boolean;
  declare _loadError: string;
  declare _actionError: string;
  declare _profiles: ProfileInfo[];
  declare _clients: ClientInfo[];
  declare _connections: ConnectionInfo[];
  declare _requests: ConnectionRequest[];
  declare _records: AuditRecord[];
  declare _decisionFilter: string;
  declare _busy: string;
  declare _revokeTarget: ConnectionInfo | undefined;
  declare _revokeError: string;
  declare _createOpen: boolean;
  declare _createName: string;
  declare _createProfile: string;
  declare _createError: string;
  declare _creating: boolean;
  declare _createdToken: string;
  declare _copied: boolean;
  declare _status: StatusInfo | undefined;
  declare _copiedConnect: string;
  declare _toggling: boolean;
  declare _clientFilter: string;
  declare _toolFilter: string;
  declare _entityFilter: string;
  declare _facets: Facets;
  declare _placeFilter: { area_id: string; floor_id: string; integration: string };
  declare _showConnect: boolean;
  declare _expanded: string;
  declare _showFilters: boolean;

  private _connected = false;
  private _loadRequested = false;
  private _seq = 0;
  private _liveGeneration = 0;
  private _liveSub: Promise<() => void | Promise<void>> | undefined;
  private _liveUnsub: (() => void | Promise<void>) | undefined;
  private _liveTimer: number | undefined;
  private _liveRetryTimer: number | undefined;
  private _liveReloadPending = false;

  constructor() {
    super();
    this._tab = "connections";
    this._loading = false;
    this._loadError = "";
    this._actionError = "";
    this._profiles = [];
    this._clients = [];
    this._connections = [];
    this._requests = [];
    this._records = [];
    this._decisionFilter = "all";
    this._busy = "";
    this._revokeTarget = undefined;
    this._revokeError = "";
    this._createOpen = false;
    this._createName = "";
    this._createProfile = "";
    this._createError = "";
    this._creating = false;
    this._createdToken = "";
    this._copied = false;
    this._status = undefined;
    this._copiedConnect = "";
    this._toggling = false;
    this._clientFilter = "all";
    this._toolFilter = "all";
    this._entityFilter = "";
    this._facets = { clients: [], tools: [] };
    this._placeFilter = { area_id: "all", floor_id: "all", integration: "all" };
    this._showConnect = false;
    this._expanded = "";
    this._showFilters = false;
  }

  override connectedCallback(): void {
    super.connectedCallback();
    this._connected = true;
    window.addEventListener("popstate", this._onLocation);
    window.addEventListener("location-changed", this._onLocation);
    this._syncTabFromLocation();
    this._ensureLoaded();
    this._subscribeLive();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._connected = false;
    window.removeEventListener("popstate", this._onLocation);
    window.removeEventListener("location-changed", this._onLocation);
    this._dropLiveSubscription();
    this._liveReloadPending = false;
    this._loadRequested = false;
    this._seq++;
    this._loading = false;
  }

  protected override updated(changed: PropertyValues): void {
    if (changed.has("hass") && this.hass) {
      this._ensureLoaded();
      this._subscribeLive();
    }
    if (changed.has("route") && this._connected) {
      this._syncTabFromLocation();
    }
  }

  private _onLocation = (): void => {
    if (!this._connected) return;
    const tab = this._tabFromLocation();
    if (tab !== this._tab) {
      this._tab = tab;
      this._actionError = "";
      if (this.hass) void this._load(true);
    }
  };

  private _tabFromLocation(): TabId {
    const pathname = window.location.pathname;
    const prefix = "/mcpguard";
    let tail = pathname.startsWith(prefix) ? pathname.slice(prefix.length) : pathname;
    if (!pathname.startsWith(prefix) && this.route?.path) {
      const routePath = this.route.path;
      tail = routePath.startsWith(prefix) ? routePath.slice(prefix.length) : routePath;
    }
    const clean = tail.replace(/^\/+|\/+$/g, "").split("/")[0];
    if (clean === "permissions") return "profiles"; // the old tab
    if (clean === "activity" || clean === "connections" || ACCESS_VIEWS.includes(clean ?? "")) {
      return clean as TabId;
    }
    return "connections";
  }

  private _syncTabFromLocation(): void {
    const tab = this._tabFromLocation();
    if (tab !== this._tab) {
      this._tab = tab;
      this._actionError = "";
      if (this.hass) void this._load(true);
    }
  }

  private _navigate(tab: TabId): void {
    if (tab === this._tab) return;
    this._tab = tab;
    this._actionError = "";
    this._loadError = "";
    const path = tab === "connections" ? "/mcpguard/connections" : `/mcpguard/${tab}`;
    if (window.location.pathname !== path) {
      // Keep HA's history bookkeeping so its back navigation and dialog state
      // continue to work after our tab changes.
      const current = window.history.state;
      const state =
        current && typeof current === "object"
          ? { ...current, from: window.location.pathname }
          : { from: window.location.pathname };
      window.history.pushState(state, "", path);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    }
    if (this.hass) void this._load(true);
  }

  /** Navigate inside Home Assistant without a page reload. */
  private _goTo(event: Event, path: string): void {
    event.preventDefault();
    window.history.pushState({ from: window.location.pathname }, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  private _ensureLoaded(): void {
    if (!this._connected || !this.hass || this._loadRequested) return;
    this._loadRequested = true;
    void this._load(true);
  }

  private _clearLiveTimers(): void {
    if (this._liveTimer !== undefined) {
      window.clearTimeout(this._liveTimer);
      this._liveTimer = undefined;
    }
    if (this._liveRetryTimer !== undefined) {
      window.clearTimeout(this._liveRetryTimer);
      this._liveRetryTimer = undefined;
    }
  }

  private _dropLiveSubscription(): void {
    this._liveGeneration++;
    this._clearLiveTimers();
    const unsubscribe = this._liveUnsub;
    this._liveUnsub = undefined;
    this._liveSub = undefined;
    if (unsubscribe) releaseSubscription(unsubscribe);
  }

  private _subscribeLive(): void {
    if (!this._connected || !this.hass || this._liveSub !== undefined) return;
    if (this._liveRetryTimer !== undefined) {
      window.clearTimeout(this._liveRetryTimer);
      this._liveRetryTimer = undefined;
    }
    const generation = ++this._liveGeneration;
    let request: Promise<() => void | Promise<void>>;
    try {
      request = this.hass.connection.subscribeMessage<Record<string, unknown>>(
        (event) => this._onLiveEvent(event),
        { type: "mcpguard/subscribe" },
      );
    } catch {
      this._scheduleLiveRetry();
      return;
    }
    this._liveSub = request;
    request
      .then((unsubscribe) => {
        if (!this._connected || generation !== this._liveGeneration) {
          releaseSubscription(unsubscribe);
          return;
        }
        this._liveUnsub = unsubscribe;
        if (this._liveReloadPending) {
          this._liveReloadPending = false;
          void this._load(false);
        }
      })
      .catch(() => {
        if (generation === this._liveGeneration) {
          this._liveSub = undefined;
          this._scheduleLiveRetry();
        }
      });
  }

  private _scheduleLiveRetry(delay = 3000): void {
    if (!this._connected || this._liveRetryTimer !== undefined) return;
    this._liveRetryTimer = window.setTimeout(() => {
      this._liveRetryTimer = undefined;
      this._subscribeLive();
    }, delay);
  }

  private _onLiveEvent(event: Record<string, unknown>): void {
    if (!this._connected) return;
    if (event?.kind === "reload") {
      // The integration reloaded and dropped our server-side subscription:
      // reconnect once the new runtime has loaded.
      this._liveReloadPending = true;
      this._dropLiveSubscription();
      this._scheduleLiveRetry(500);
      return;
    }
    this._scheduleRefresh();
  }

  private _scheduleRefresh(): void {
    if (!this._connected) return;
    if (this._liveTimer !== undefined) window.clearTimeout(this._liveTimer);
    this._liveTimer = window.setTimeout(() => {
      this._liveTimer = undefined;
      if (this._connected && this.hass) void this._load(false);
    }, 200);
  }

  private _ensureCreateProfile(): void {
    const choices = this._noAskProfiles();
    if (!choices.some((profile) => profile.name === this._createProfile)) {
      this._createProfile = choices[0]?.name ?? "";
    }
  }

  private _noAskProfiles(): ProfileInfo[] {
    return this._profiles.filter((profile) => !profile.ask_tier);
  }

  private async _load(showSpinner: boolean): Promise<void> {
    if (!this.hass || !this._connected) return;
    const hass = this.hass;
    const seq = ++this._seq;
    if (showSpinner) {
      this._loading = true;
      this._loadError = "";
    }
    void this._loadStatus(seq);
    try {
      if (this._tab === "connections") {
        const [connections, requests] = await Promise.all([
          hass.callWS<{ connections: ConnectionInfo[] }>({ type: "mcpguard/connections/list" }),
          hass.callWS<{ requests: ConnectionRequest[] }>({ type: "mcpguard/connections/requests/list" }),
        ]);
        if (seq !== this._seq) return;
        this._connections = connections.connections;
        this._requests = requests.requests;
        let profilesError = "";
        try {
          const profiles = await hass.callWS<ProfilesResponse>({ type: "mcpguard/profiles/list" });
          if (seq !== this._seq) return;
          this._profiles = profiles.profiles;
          this._clients = profiles.clients;
          this._ensureCreateProfile();
        } catch (error) {
          profilesError = errorMessage(error);
        }
        if (seq !== this._seq) return;
        this._loadError = profilesError;
      } else if (this._tab === "activity") {
        const query: Record<string, unknown> = { type: "mcpguard/audit/query", limit: 100 };
        if (this._decisionFilter !== "all") query.decision = this._decisionFilter;
        if (this._clientFilter !== "all") query.client = this._clientFilter;
        if (this._toolFilter !== "all") query.tool = this._toolFilter;
        const entity = this._entityFilter.trim().toLowerCase();
        if (entity) query.entity_id = entity;
        for (const [key, value] of Object.entries(this._placeFilter)) {
          if (value !== "all") query[key] = value;
        }
        const result = await hass.callWS<AuditResponse>(query);
        if (seq !== this._seq) return;
        this._records = result.records;
        this._facets = result.facets ?? { clients: [], tools: [] };
        this._loadError = "";
      } else {
        // Profiles, Entities and Config load their own data.
        await this._access()?.reload();
        if (seq !== this._seq) return;
        this._loadError = "";
      }
    } catch (error) {
      if (seq === this._seq) this._loadError = errorMessage(error);
    } finally {
      if (seq === this._seq) this._loading = false;
    }
  }

  private async _loadStatus(seq: number): Promise<void> {
    if (!this.hass) return;
    try {
      const status = await this.hass.callWS<StatusInfo>({ type: "mcpguard/status" });
      if (seq === this._seq || this._status === undefined) this._status = status;
    } catch {
      // The tab's own load reports connection problems; the status strip just stays hidden.
    }
  }

  /** Live kill-switch state from hass.states, falling back to the last status reply. */
  private _enabled(): boolean | undefined {
    const id = this._status?.kill_switch;
    const state = id ? this.hass?.states?.[id]?.state : undefined;
    if (state === "on") return true;
    if (state === "off") return false;
    return this._status?.enabled;
  }

  /** Live mode from the select entity, so scenes and automations show up at once. */
  private _mode(): AccessMode | undefined {
    const id = this._status?.mode_entity;
    const state = id ? this.hass?.states?.[id]?.state : undefined;
    if (state === "open" || state === "locked" || state === "quiet") return state;
    return this._status?.mode;
  }

  private async _setMode(mode: AccessMode): Promise<void> {
    const id = this._status?.mode_entity;
    if (!this.hass || !id || this._toggling || mode === this._mode()) return;
    this._toggling = true;
    this._actionError = "";
    try {
      await this.hass.callService("select", "select_option", { entity_id: id, option: mode });
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._toggling = false;
      void this._loadStatus(this._seq);
      void this._load(false);
    }
  }

  private async _setUnlocked(connection: ConnectionInfo | null, unlock: boolean): Promise<void> {
    if (!this.hass || this._busy) return;
    this._busy = "unlock";
    this._actionError = "";
    try {
      if (unlock && connection) {
        await this.hass.callWS({ type: "mcpguard/connections/unlock", connection_id: connection.id });
      } else {
        await this.hass.callWS({
          type: "mcpguard/connections/lock",
          ...(connection ? { connection_id: connection.id } : {}),
        });
      }
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._busy = "";
      await this._load(false);
    }
  }

  private async _allowAnytime(entityIds: string[]): Promise<void> {
    if (!this.hass || this._busy || entityIds.length === 0) return;
    this._busy = "anytime";
    this._actionError = "";
    try {
      await this.hass.callWS({ type: "mcpguard/labels/apply", entity_ids: entityIds, anytime: true });
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._busy = "";
      await this._load(false);
    }
  }

  private async _setEnabled(on: boolean): Promise<void> {
    const id = this._status?.kill_switch;
    if (!this.hass || !id || this._toggling) return;
    this._toggling = true;
    this._actionError = "";
    try {
      await this.hass.callService("switch", on ? "turn_on" : "turn_off", { entity_id: id });
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._toggling = false;
      void this._loadStatus(this._seq);
    }
  }

  private async _copyText(key: string, text: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      this._copiedConnect = key;
      window.setTimeout(() => {
        if (this._copiedConnect === key) this._copiedConnect = "";
      }, 2000);
    } catch {
      this._actionError = "Could not copy automatically. Select the text and copy it manually.";
    }
  }

  private _exportActivity(): void {
    const blob = new Blob([JSON.stringify(this._records, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `mcpguard-activity-${new Date().toISOString().slice(0, 19).replaceAll(":", "")}.json`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  private async _decideRequest(request: ConnectionRequest, decision: "approve" | "reject"): Promise<void> {
    if (!this.hass || this._busy) return;
    this._actionError = "";
    this._busy = `${decision}:${request.id}`;
    try {
      await this.hass.callWS({
        type: "mcpguard/connections/requests/decide",
        request_id: request.id,
        decision,
      });
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._busy = "";
      await this._load(false);
    }
  }

  private async _changeProfile(connection: ConnectionInfo, event: SelectEvent): Promise<void> {
    event.stopPropagation();
    const profile = event.detail.value;
    if (!this.hass || this._busy || typeof profile !== "string" || profile === connection.profile) return;
    this._actionError = "";
    this._busy = connection.id;
    try {
      await this.hass.callWS({
        type: "mcpguard/connections/set_profile",
        connection_id: connection.id,
        profile,
      });
    } catch (error) {
      this._actionError = errorMessage(error);
    } finally {
      this._busy = "";
      await this._load(false);
    }
  }

  private _openRevoke(connection: ConnectionInfo): void {
    this._revokeTarget = connection;
    this._revokeError = "";
  }

  private _closeRevoke(): void {
    this._revokeTarget = undefined;
    this._revokeError = "";
  }

  private async _confirmRevoke(): Promise<void> {
    const target = this._revokeTarget;
    if (!this.hass || !target || this._busy) return;
    this._busy = "revoke";
    this._revokeError = "";
    try {
      await this.hass.callWS({ type: "mcpguard/connections/revoke", connection_id: target.id });
      this._closeRevoke();
    } catch (error) {
      this._revokeError = errorMessage(error);
    } finally {
      this._busy = "";
      await this._load(false);
    }
  }

  private _openCreate(): void {
    this._ensureCreateProfile();
    this._createOpen = true;
    this._createName = "";
    this._createError = "";
    this._createdToken = "";
    this._copied = false;
  }

  private _closeCreate(): void {
    this._createOpen = false;
    this._createName = "";
    this._createError = "";
    this._createdToken = "";
    this._copied = false;
  }

  private async _confirmCreate(): Promise<void> {
    if (!this.hass || this._creating) return;
    const name = this._createName.trim();
    if (!name) {
      this._createError = "Enter a name for this token.";
      return;
    }
    if (!this._createProfile) {
      this._createError = "Choose a profile.";
      return;
    }
    this._creating = true;
    this._createError = "";
    try {
      const result = await this.hass.callWS<{ token: string }>({
        type: "mcpguard/tokens/create_static",
        name,
        profile: this._createProfile,
      });
      this._createdToken = result.token;
      this._copied = false;
      await this._load(false);
    } catch (error) {
      this._createError = errorMessage(error);
    } finally {
      this._creating = false;
    }
  }

  private async _copyToken(): Promise<void> {
    if (!this._createdToken) return;
    this._createError = "";
    try {
      await navigator.clipboard.writeText(this._createdToken);
      this._copied = true;
    } catch {
      this._createError = "Could not copy automatically. Select the token and copy it manually.";
    }
  }

  private _onFacetSelected(which: "client" | "tool", event: SelectEvent): void {
    event.stopPropagation();
    const value = event.detail.value;
    if (typeof value !== "string") return;
    if (which === "client") {
      if (value === this._clientFilter) return;
      this._clientFilter = value;
    } else {
      if (value === this._toolFilter) return;
      this._toolFilter = value;
    }
    void this._load(false);
  }

  private _entityFilterTimer: number | undefined;

  private _onEntityFilterInput(event: Event): void {
    this._entityFilter = (event.target as HTMLInputElement).value ?? "";
    if (this._entityFilterTimer !== undefined) window.clearTimeout(this._entityFilterTimer);
    this._entityFilterTimer = window.setTimeout(() => {
      this._entityFilterTimer = undefined;
      void this._load(false);
    }, 400);
  }

  private _onPlaceSelected(key: "area_id" | "floor_id" | "integration", event: SelectEvent): void {
    event.stopPropagation();
    const value = event.detail.value;
    if (typeof value !== "string" || value === this._placeFilter[key]) return;
    this._placeFilter = { ...this._placeFilter, [key]: value };
    void this._load(false);
  }

  private _renderPlaceFilter(key: "area_id" | "floor_id" | "integration", label: string, choices: Choice[] = []) {
    const current = this._placeFilter[key];
    const options: SelectOption[] = [{ value: "all", label: `All ${label.toLowerCase()}s` }, ...choices];
    if (current !== "all" && !choices.some((choice) => choice.value === current)) {
      options.push({ value: current, label: current });
    }
    if (choices.length === 0 && current === "all") return nothing;
    return html`<ha-select
      class="filter-select"
      label=${label}
      .options=${options}
      .value=${current}
      @selected=${(event: SelectEvent) => this._onPlaceSelected(key, event)}
    ></ha-select>`;
  }

  private _clearActivityFilters(): void {
    this._placeFilter = { area_id: "all", floor_id: "all", integration: "all" };
    this._decisionFilter = "all";
    this._clientFilter = "all";
    this._toolFilter = "all";
    this._entityFilter = "";
    void this._load(false);
  }

  private _activityFiltered(): boolean {
    return (
      this._decisionFilter !== "all" ||
      this._clientFilter !== "all" ||
      this._toolFilter !== "all" ||
      this._entityFilter.trim() !== "" ||
      Object.values(this._placeFilter).some((value) => value !== "all")
    );
  }

  private _onDecisionFilterSelected(event: SelectEvent): void {
    event.stopPropagation();
    const value = event.detail.value;
    if (typeof value !== "string" || value === this._decisionFilter) return;
    this._decisionFilter = value;
    void this._load(false);
  }

  private _formatTime(ts: string): string {
    const date = new Date(ts);
    if (Number.isNaN(date.getTime())) return ts;
    return this._formatter({ month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(
      date,
    );
  }

  private _formatClock(ts: string): string {
    const date = new Date(ts);
    if (Number.isNaN(date.getTime())) return ts;
    return this._formatter({ hour: "2-digit", minute: "2-digit" }).format(date);
  }

  private _dayLabel(ts: string): string {
    const date = new Date(ts);
    if (Number.isNaN(date.getTime())) return "";
    const start = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const days = Math.round((start(new Date()) - start(date)) / 86_400_000);
    if (days === 0) return "Today";
    if (days === 1) return "Yesterday";
    return this._formatter({ weekday: "long", month: "short", day: "numeric" }).format(date);
  }

  private _formatDate(seconds: number): string {
    const date = new Date(seconds * 1000);
    if (Number.isNaN(date.getTime())) return "";
    return this._formatter({ month: "short", day: "numeric", year: "numeric" }).format(date);
  }

  private _formatter(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
    const locale = this.hass?.locale?.language ?? this.hass?.language;
    try {
      return new Intl.DateTimeFormat(locale || undefined, options);
    } catch {
      return new Intl.DateTimeFormat(undefined, options);
    }
  }

  private _relativeTime(seconds: number | null): string {
    if (!seconds) return "Never used";
    const date = new Date(seconds * 1000);
    if (Number.isNaN(date.getTime())) return "Never used";
    const diff = Math.max(0, Date.now() - seconds * 1000);
    if (diff < 60_000) return "Just now";
    const minutes = Math.floor(diff / 60_000);
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} h ago`;
    const days = Math.floor(hours / 24);
    if (days < 30) return `${days} d ago`;
    return this._formatDate(seconds);
  }

  private _entityName(entityId: string): string {
    const name = this.hass?.states?.[entityId]?.attributes?.friendly_name;
    return typeof name === "string" && name ? name : entityId;
  }

  private _activityTitle(record: AuditRecord): string {
    if (record.event === "tool_call") {
      return record.tool ?? "Tool call";
    }
    if (record.event === "mode_changed") {
      const to = MODES.find((m) => m.value === record.detail?.to)?.label ?? String(record.detail?.to ?? "");
      return `Mode: ${to}`;
    }
    return humanize(record.event);
  }

  private _recordTone(record: AuditRecord): string {
    if (record.decision === "allow") return "allow";
    if (record.decision === "deny") return "deny";
    if (record.decision === "ask") return "ask";
    if (record.event.includes("rejected") || record.event.includes("revoked") || record.event.includes("failed")) {
      return "deny";
    }
    if (record.event.includes("created") || record.event.includes("approved")) return "allow";
    return "neutral";
  }


  /** Labelled, non-empty fields of a record; arguments and extra detail stay compact JSON. */
  private _recordFields(record: AuditRecord): [string, string][] {
    const isEmpty = (value: unknown): boolean =>
      value === null ||
      value === undefined ||
      value === "" ||
      (Array.isArray(value) && value.length === 0) ||
      (typeof value === "object" && !Array.isArray(value) && Object.keys(value as object).length === 0);
    const fields: [string, unknown][] = [
      ["Time", this._formatTime(record.ts)],
      ["Client", record.client],
      ["Profile", record.profile ? profileName(record.profile) : null],
      ["Tool", record.tool],
      ["Decision", record.decision ? DECISION_LABEL[record.decision] ?? record.decision : null],
      ["Rule", record.rule ? ruleText(record.rule) : null],
      ["Outcome", record.outcome ? humanize(record.outcome) : null],
      ["Entities", record.resolved_entities.map((id) => this._entityName(id)).join(", ")],
      ["Arguments", isEmpty(record.args) ? null : JSON.stringify(record.args)],
      ["Detail", isEmpty(record.detail) ? null : JSON.stringify(record.detail)],
      ["Approver", this._who(record.approver) || record.approver],
      ["Proposal", record.proposal_id],
      ["Duration", record.duration_ms !== null && record.duration_ms !== undefined ? `${record.duration_ms} ms` : null],
      ["Record ID", record.id],
    ];
    return fields.filter(([, value]) => !isEmpty(value)).map(([label, value]) => [label, String(value)]);
  }

  private _onTabKeydown = (event: KeyboardEvent): void => {
    const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
    if (!keys.includes(event.key)) return;
    event.preventDefault();
    const tabs: TabId[] = TABS.map((tab) => tab.id);
    let index = tabs.indexOf(this._tab);
    if (event.key === "Home") {
      index = 0;
    } else if (event.key === "End") {
      index = tabs.length - 1;
    } else {
      index = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    }
    const next = tabs[index];
    this._navigate(next);
    void this.updateComplete.then(() => {
      this.renderRoot.querySelector<HTMLElement>(`#tab-${next}`)?.focus();
    });
  };

  private _renderTab(tab: TabId, label: string) {
    const active = this._tab === tab;
    return html`
      <button
        id="tab-${tab}"
        class="tab ${active ? "active" : ""}"
        role="tab"
        aria-selected=${active ? "true" : "false"}
        aria-controls="${tab}-panel"
        tabindex=${active ? "0" : "-1"}
        @click=${() => this._navigate(tab)}
      >
        ${label}
      </button>
    `;
  }

  private _renderEmpty(icon: string, title: string, text: string) {
    return html`
      <div class="empty">
        <ha-icon icon=${icon}></ha-icon>
        <div class="empty-title">${title}</div>
        <div class="empty-text">${text}</div>
      </div>
    `;
  }

  private _renderRequestRow(request: ConnectionRequest) {
    const approving = this._busy === `approve:${request.id}`;
    const rejecting = this._busy === `reject:${request.id}`;
    const busy = Boolean(this._busy);
    return html`
      <div class="row">
        <div class="row-main">
          <div class="row-title"><span>${request.client}</span></div>
          <div class="row-meta">
            ${profileName(request.profile)} · code <span class="code">${request.words}</span>
          </div>
        </div>
        <div class="row-actions">
          <ha-button
            appearance="outlined"
            ?loading=${rejecting}
            ?disabled=${busy}
            @click=${() => void this._decideRequest(request, "reject")}
          >
            Reject
          </ha-button>
          <ha-button
            appearance="filled"
            variant="brand"
            ?loading=${approving}
            ?disabled=${busy}
            @click=${() => void this._decideRequest(request, "approve")}
          >
            Approve
          </ha-button>
        </div>
      </div>
    `;
  }

  private _renderConnectionRow(connection: ConnectionInfo) {
    const isStatic = connection.kind === "static";
    const busy = Boolean(this._busy);
    const open = this._expanded === connection.id;
    const unlockedFor =
      connection.unlocked_until !== null ? Math.max(0, connection.unlocked_until - Date.now() / 1000) : 0;
    const state = connection.locked
      ? html`<span class="badge">Locked</span>`
      : connection.unlocked_until !== null
        ? html`<span class="badge allow">Unlocked · ${formatDuration(unlockedFor)}</span>`
        : nothing;
    const meta = [
      isStatic ? "Static token" : "Connected app",
      profileName(connection.profile),
      connection.last_used_at ? `used ${this._relativeTime(connection.last_used_at).toLowerCase()}` : "never used",
    ];
    const profileOptions: SelectOption[] = this._profiles.map((profile) => ({
      value: profile.name,
      label: profileName(profile.name),
      secondary: profile.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: isStatic && profile.ask_tier,
    }));
    return html`
      <div class="row conn-row">
        <div class="row-main">
          <div class="row-title"><span>${connection.client_name}</span>${state}</div>
          <div class="row-meta">${meta.join(" · ")}</div>
        </div>
        <div class="row-actions">
          ${connection.locked && this._mode() !== "quiet"
            ? html`<ha-button appearance="outlined" size="s" ?disabled=${busy} @click=${() => void this._setUnlocked(connection, true)}
                >Unlock</ha-button
              >`
            : connection.unlocked_until !== null
              ? html`<ha-button appearance="plain" size="s" ?disabled=${busy} @click=${() => void this._setUnlocked(connection, false)}
                  >Lock</ha-button
                >`
              : nothing}
          <ha-icon-button
            .label=${open ? "Hide details" : "More"}
            aria-expanded=${open ? "true" : "false"}
            @click=${() => {
              this._expanded = open ? "" : connection.id;
            }}
          >
            <ha-icon icon=${open ? "mdi:chevron-up" : "mdi:dots-horizontal"}></ha-icon>
          </ha-icon-button>
        </div>
      </div>
      ${open
        ? html`<div class="conn-details">
            <ha-select
              class="profile-select"
              label="Profile"
              .options=${profileOptions}
              .value=${connection.profile}
              .disabled=${busy || profileOptions.length === 0}
              @selected=${(event: SelectEvent) => void this._changeProfile(connection, event)}
            ></ha-select>
            <span class="row-meta"
              >Created ${this._formatDate(connection.created_at)}${connection.last_ip
                ? ` · last IP ${connection.last_ip}`
                : ""}${isStatic ? " · never asks for approval" : ""}</span
            >
            <ha-button appearance="plain" variant="danger" size="s" ?disabled=${busy} @click=${() => this._openRevoke(connection)}
              >Revoke</ha-button
            >
          </div>`
        : nothing}
    `;
  }

  private _renderCopyLine(key: string, label: string, text: string) {
    return html`
      <div class="copy-line">
        <div class="copy-label">${label}</div>
        <div class="token-box">
          <code>${text}</code>
          <ha-button appearance="outlined" size="s" @click=${() => void this._copyText(key, text)}>
            ${this._copiedConnect === key ? "Copied" : "Copy"}
          </ha-button>
        </div>
      </div>
    `;
  }

  private _renderConnect() {
    const status = this._status;
    if (!status) return nothing;
    const url = status.connector_url;
    return html`
      <ha-card>
        <div class="card-head"><h2 class="card-title">Connect an agent</h2></div>
        <div class="card-body padded connect">
          ${url
            ? html`
                ${this._renderCopyLine("url", "Connector URL", url)}
                <p class="hint">Add this URL to your agent as a remote MCP server. New agents need approval on your phone.</p>
              `
            : html`<ha-alert alert-type="warning">
                MCP Guard has no HTTPS external URL, so agents cannot connect. Set up remote access or an external URL,
                then reconfigure MCP Guard.
              </ha-alert>`}
        </div>
      </ha-card>
    `;
  }

  private _renderConnections() {
    const noAsk = this._noAskProfiles();
    return html`
      <div class="stack">
        ${this._connections.length === 0 || this._showConnect || !this._status?.connector_url ? this._renderConnect() : nothing}
        ${this._requests.length
          ? html`
              <ha-card>
                <div class="card-head">
                  <h2 class="card-title">Waiting for approval</h2>
                </div>
                <div class="card-body">${this._requests.map((request) => this._renderRequestRow(request))}</div>
              </ha-card>
            `
          : nothing}
        <ha-card>
          <div class="card-head">
            <h2 class="card-title">Connections</h2>
            <div class="head-actions">
              ${this._connections.some((c) => c.unlocked_until !== null)
                ? html`<ha-button
                    appearance="plain"
                    ?disabled=${Boolean(this._busy)}
                    @click=${() => void this._setUnlocked(null, false)}
                    >Lock all</ha-button
                  >`
                : nothing}
              ${this._connections.length && this._status?.connector_url
                ? html`<ha-button
                    appearance="plain"
                    @click=${() => {
                      this._showConnect = !this._showConnect;
                    }}
                    >${this._showConnect ? "Hide URL" : "Connect"}</ha-button
                  >`
                : nothing}
              <ha-button
                appearance="plain"
                ?disabled=${noAsk.length === 0 || Boolean(this._busy)}
                @click=${this._openCreate}
              >
                Static token
              </ha-button>
            </div>
          </div>
          <div class="card-body">
            ${this._connections.length === 0
              ? this._renderEmpty(
                  "mdi:link-variant",
                  "No connections yet",
                  "Add the connector URL to an agent, or create a static token for one that runs unattended.",
                )
              : this._connections.map((connection) => this._renderConnectionRow(connection))}
          </div>
        </ha-card>
      </div>
    `;
  }

  /** Facet values as options; keep the current value even if it has scrolled out of the log. */
  private _facetOptions(values: string[], current: string): SelectOption[] {
    const all = current !== "all" && !values.includes(current) ? [current, ...values] : values;
    return all.map((value) => ({ value, label: value }));
  }

  /** A user ID or name from the audit log, as a name where this browser knows it. */
  private _who(value: unknown): string {
    if (typeof value !== "string" || !value) return "";
    const user = this.hass?.user;
    if (user && value === user.id) return user.name ?? "";
    return /^[0-9a-f]{32}$/.test(value) ? "" : value;
  }

  /** "Kitchen lights", "Kitchen lights, Bedside lamp" or "Kitchen lights and 3 more". */
  private _entitySummary(ids: string[]): string {
    if (ids.length === 0) return "";
    const names = ids.map((id) => this._entityName(id));
    if (names.length <= 2) return names.join(", ");
    return `${names[0]} and ${names.length - 1} more`;
  }

  private _renderActivityRecord(record: AuditRecord) {
    const blocked = record.detail?.lock_blocked ? namedEntities(record.args) : [];
    // Colour only what needs a look: denials, failures and calls the lock cut short.
    const tone = blocked.length ? "ask" : this._recordTone(record) === "deny" ? "deny" : "";
    const client =
      record.client ?? this._connections.find((c) => c.id === record.connection_id)?.client_name ?? null;
    const parts: string[] = [];
    if (client) parts.push(client);
    if (record.event === "mode_changed") {
      if (record.detail?.source === "quiet_hours") parts.push("quiet hours");
      else if (this._who(record.detail?.user_id)) parts.push(`by ${this._who(record.detail?.user_id)}`);
    } else if (record.event === "unlocked" && record.detail?.via) {
      parts.push(record.detail.via === "phone" ? "from the phone" : `from the ${String(record.detail.via).replaceAll("_", " ")}`);
    }
    if (record.decision === "deny") parts.push(record.rule ? `denied: ${ruleText(record.rule).toLowerCase()}` : "denied");
    else if (record.decision === "ask") parts.push("needs approval");
    if (record.outcome && !["ok", "denied", "approval_unavailable", record.event].includes(record.outcome)) {
      parts.push(record.outcome.replaceAll("_", " "));
    }
    const named = namedEntities(record.args);
    const entities = this._entitySummary(blocked.length ? [] : named.length ? named : record.resolved_entities);
    if (entities) parts.push(entities);
    return html`
      <details class="log-row ${tone}">
        <summary>
          <span class="log-time">${this._formatClock(record.ts)}</span>
          <span class="log-title">${this._activityTitle(record)}</span>
          <span class="log-meta">${parts.join(" · ")}</span>
        </summary>
        <dl class="fields">
          ${this._recordFields(record).map(([label, value]) => html`<dt>${label}</dt><dd>${value}</dd>`)}
        </dl>
      </details>
      ${blocked.length
        ? html`<div class="log-note">
            Locked out of ${blocked.map((id) => this._entityName(id)).join(", ")}
            <ha-button size="s" appearance="plain" ?disabled=${Boolean(this._busy)} @click=${() => void this._allowAnytime(blocked)}
              >Allow anytime</ha-button
            >
          </div>`
        : nothing}
    `;
  }

  /** Records with a heading whenever the day changes. */
  private _renderActivityList() {
    let day = "";
    return this._records.map((record) => {
      const label = this._dayLabel(record.ts);
      const heading = label !== day ? html`<div class="log-day">${label}</div>` : nothing;
      day = label;
      return html`${heading}${this._renderActivityRecord(record)}`;
    });
  }

  /** Active Activity filters as removable chips, shown while the filter panel is closed. */
  private _renderFilterChips() {
    const chips: [string, () => void][] = [];
    if (this._decisionFilter !== "all")
      chips.push([humanize(this._decisionFilter), () => (this._decisionFilter = "all")]);
    if (this._clientFilter !== "all") chips.push([this._clientFilter, () => (this._clientFilter = "all")]);
    if (this._toolFilter !== "all") chips.push([this._toolFilter, () => (this._toolFilter = "all")]);
    for (const [key, value] of Object.entries(this._placeFilter)) {
      if (value === "all") continue;
      const choices = (key === "area_id" ? this._facets.areas : key === "floor_id" ? this._facets.floors : this._facets.integrations) ?? [];
      const label = choices.find((c) => c.value === value)?.label ?? value;
      chips.push([label, () => (this._placeFilter = { ...this._placeFilter, [key]: "all" })]);
    }
    return chips.map(
      ([label, clear]) => html`<button
        class="chip"
        title="Remove filter"
        @click=${() => {
          clear();
          void this._load(false);
        }}
      >
        ${label}<ha-icon icon="mdi:close"></ha-icon>
      </button>`,
    );
  }

  private _renderActivity() {
    const options: SelectOption[] = [
      { value: "all", label: "All decisions" },
      { value: "allow", label: "Allowed" },
      { value: "deny", label: "Denied" },
      { value: "ask", label: "Asked" },
    ];
    return html`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <h2 class="card-title">Activity</h2>
            <ha-icon-button .label=${"Export"} ?disabled=${this._records.length === 0} @click=${this._exportActivity}>
              <ha-icon icon="mdi:download"></ha-icon>
            </ha-icon-button>
          </div>
          <div class="filters">
            <ha-input
              class="filter-input"
              label="Entity"
              placeholder="light.kitchen"
              .value=${this._entityFilter}
              @input=${this._onEntityFilterInput}
            ></ha-input>
            <ha-button
              appearance="plain"
              size="s"
              @click=${() => {
                this._showFilters = !this._showFilters;
              }}
            >
              <ha-icon slot="start" icon="mdi:filter-variant"></ha-icon>${this._showFilters ? "Hide filters" : "Filters"}
            </ha-button>
            ${this._showFilters ? nothing : this._renderFilterChips()}
            ${this._activityFiltered()
              ? html`<ha-button appearance="plain" size="s" @click=${this._clearActivityFilters}>Clear</ha-button>`
              : nothing}
          </div>
          ${this._showFilters
            ? html`<div class="filters">
                <ha-select
                  class="filter-select"
                  label="Decision"
                  .options=${options}
                  .value=${this._decisionFilter}
                  @selected=${this._onDecisionFilterSelected}
                ></ha-select>
                <ha-select
                  class="filter-select"
                  label="Client"
                  .options=${[
                    { value: "all", label: "All clients" },
                    ...this._facetOptions(this._facets.clients, this._clientFilter),
                  ]}
                  .value=${this._clientFilter}
                  @selected=${(event: SelectEvent) => this._onFacetSelected("client", event)}
                ></ha-select>
                <ha-select
                  class="filter-select"
                  label="Tool"
                  .options=${[{ value: "all", label: "All tools" }, ...this._facetOptions(this._facets.tools, this._toolFilter)]}
                  .value=${this._toolFilter}
                  @selected=${(event: SelectEvent) => this._onFacetSelected("tool", event)}
                ></ha-select>
                ${this._renderPlaceFilter("area_id", "Area", this._facets.areas)}
                ${this._renderPlaceFilter("floor_id", "Floor", this._facets.floors)}
                ${this._renderPlaceFilter("integration", "Integration", this._facets.integrations)}
              </div>`
            : nothing}
          <div class="card-body log">
            ${this._records.length === 0
              ? this._activityFiltered()
                ? this._renderEmpty("mdi:filter-variant", "No matching activity", "Try other filters, or clear them.")
                : this._renderEmpty("mdi:history", "No activity yet", "Tool calls and connection events will appear here.")
              : this._renderActivityList()}
          </div>
        </ha-card>
      </div>
    `;
  }

  private _renderRevokeDialog() {
    const target = this._revokeTarget;
    if (!target) return nothing;
    const busy = this._busy === "revoke";
    return html`
      <ha-dialog open header-title="Revoke connection?" ?prevent-scrim-close=${busy} @closed=${this._closeRevoke}>
        <div class="dialog-body">
          <p class="dialog-text">
            Revoke access for <strong>${target.client_name}</strong>? Its tokens stop working immediately.
          </p>
          ${this._revokeError ? html`<ha-alert alert-type="error">${this._revokeError}</ha-alert>` : nothing}
        </div>
        <div slot="footer" class="dialog-actions">
          <ha-button appearance="plain" ?disabled=${busy} @click=${this._closeRevoke}>Cancel</ha-button>
          <ha-button
            appearance="filled"
            variant="danger"
            ?loading=${busy}
            ?disabled=${busy}
            @click=${() => void this._confirmRevoke()}
          >
            Revoke
          </ha-button>
        </div>
      </ha-dialog>
    `;
  }

  private _renderCreateDialog() {
    if (!this._createOpen) return nothing;
    const options: SelectOption[] = this._noAskProfiles().map((profile) => ({
      value: profile.name,
      label: profileName(profile.name),
      secondary: "No approval prompts",
    }));
    const created = Boolean(this._createdToken);
    return html`
      <ha-dialog
        open
        header-title=${created ? "Static token created" : "Create static token"}
        ?prevent-scrim-close=${created || this._creating}
        @closed=${this._closeCreate}
      >
        <div class="dialog-body">
          ${created
            ? html`
                <ha-alert alert-type="warning" title="Copy this token now">
                  It won't be shown again. Store it somewhere safe.
                </ha-alert>
                <div class="token-box">
                  <code>${this._createdToken}</code>
                  <ha-button appearance="outlined" size="s" @click=${() => void this._copyToken()}>
                    ${this._copied ? "Copied" : "Copy"}
                  </ha-button>
                </div>
              `
            : html`
                <div class="field">
                  <ha-input
                    label="Name"
                    placeholder="e.g. Nightly automation"
                    maxlength="64"
                    autocomplete="off"
                    autofocus
                    .value=${this._createName}
                    @input=${(event: Event) => {
                      this._createName = (event.target as HTMLInputElement).value ?? "";
                      if (this._createError) this._createError = "";
                    }}
                    @keydown=${(event: KeyboardEvent) => {
                      if (event.key === "Enter" && !this._creating) {
                        event.preventDefault();
                        void this._confirmCreate();
                      }
                    }}
                  ></ha-input>
                </div>
                <div class="field">
                  <ha-select
                    label="Profile"
                    helper="Static tokens cannot use profiles with approval prompts."
                    .options=${options}
                    .value=${this._createProfile}
                    .disabled=${this._creating || options.length === 0}
                    @selected=${(event: SelectEvent) => {
                      event.stopPropagation();
                      const value = event.detail.value;
                      if (typeof value === "string") this._createProfile = value;
                    }}
                  ></ha-select>
                </div>
              `}
          ${this._createError ? html`<ha-alert alert-type="error">${this._createError}</ha-alert>` : nothing}
        </div>
        <div slot="footer" class="dialog-actions">
          ${created
            ? html`<ha-button appearance="filled" variant="brand" @click=${this._closeCreate}>Done</ha-button>`
            : html`
                <ha-button appearance="plain" ?disabled=${this._creating} @click=${this._closeCreate}>Cancel</ha-button>
                <ha-button
                  appearance="filled"
                  variant="brand"
                  ?loading=${this._creating}
                  ?disabled=${this._creating}
                  @click=${() => void this._confirmCreate()}
                >
                  Create token
                </ha-button>
              `}
        </div>
      </ha-dialog>
    `;
  }

  private _renderContent() {
    if (this._loading && !this._isAccess()) {
      return html`
        <div class="loading">
          <ha-spinner></ha-spinner>
          <span>Loading…</span>
        </div>
      `;
    }
    if (this._tab === "connections") return this._renderConnections();
    if (this._tab === "activity") return this._renderActivity();
    return nothing;
  }

  private _renderStatus() {
    const status = this._status;
    if (!status) return nothing;
    const enabled = this._enabled();
    const issues = status.issues.length;
    return html`
      ${enabled === false
        ? html`<ha-alert alert-type="warning" class="page-alert" title="MCP Guard is off">
            Every agent call is denied until you turn it back on.
            <ha-button
              slot="action"
              class="alert-action"
              appearance="filled"
              variant="brand"
              ?loading=${this._toggling}
              ?disabled=${this._toggling || !status.kill_switch}
              @click=${() => void this._setEnabled(true)}
              >Turn on</ha-button
            >
          </ha-alert>`
        : nothing}
      ${!status.policy_valid
        ? html`<ha-alert alert-type="error" class="page-alert" title="Policy is invalid">
            MCP Guard denies every agent call until the policy is fixed. See Repairs for the error.
          </ha-alert>`
        : nothing}
      ${issues
        ? html`<ha-alert alert-type="warning" class="page-alert">
            ${issues === 1 ? "1 MCP Guard issue needs" : `${issues} MCP Guard issues need`} attention.
            <a
              slot="action"
              class="alert-link"
              href="/config/repairs"
              @click=${(event: Event) => this._goTo(event, "/config/repairs")}
              >Open Repairs</a
            >
          </ha-alert>`
        : nothing}
    `;
  }

  /** Quiet · Locked · Open (the mode select) and an On toggle (the kill switch), on the title row. */
  private _renderModeSwitch() {
    const status = this._status;
    if (!status) return nothing;
    const enabled = this._enabled();
    const mode = this._mode() ?? "locked";
    const quiet = status.quiet_hours;
    return html`
      <div class="mode-group" role="radiogroup" aria-label="Access mode">
        ${MODES.map(
          (m) => html`<button
            class="segment ${m.value === mode ? "active" : ""}"
            role="radio"
            aria-checked=${m.value === mode ? "true" : "false"}
            title=${m.value === "quiet" && quiet ? `${m.help} Quiet hours ${quiet.start}–${quiet.end}.` : m.help}
            ?disabled=${this._toggling || !status.mode_entity || enabled === false}
            @click=${() => void this._setMode(m.value)}
          >
            <ha-icon icon=${m.icon}></ha-icon><span>${m.label}</span>
          </button>`,
        )}
      </div>
      <label class="power" title="Agent access. Off denies every agent call.">
        <ha-switch
          .checked=${enabled !== false}
          ?disabled=${this._toggling || !status.kill_switch}
          @change=${(event: Event) => void this._setEnabled((event.target as HTMLInputElement).checked)}
        ></ha-switch>
        <span>${enabled === false ? "Off" : "On"}</span>
      </label>
    `;
  }

  private _renderTabPanel() {
    const tab = this._tab;
    return html`
      <div id="${tab}-panel" class="tab-panel" role="tabpanel" aria-labelledby="tab-${tab}">
        ${this._renderContent()}
        <!-- One element for all three access tabs, so an unsaved draft survives switching between them. -->
        <mcpguard-access
          .hass=${this.hass}
          .narrow=${this.narrow}
          .view=${this._isAccess() ? (tab as AccessView) : "profiles"}
          ?hidden=${!this._isAccess()}
          @mcpguard-navigate=${(event: CustomEvent<{ view: TabId }>) => this._navigate(event.detail.view)}
        ></mcpguard-access>
      </div>
    `;
  }

  private _isAccess(): boolean {
    return ACCESS_VIEWS.includes(this._tab);
  }

  private _access(): McpGuardAccess | null {
    return this.shadowRoot?.querySelector("mcpguard-access") ?? null;
  }

  protected override render() {
    return html`
      <div class="page">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              ${this.narrow
                ? html`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>`
                : html`<ha-icon icon="mcpguard:logo"></ha-icon>`}
              <h1>MCP Guard</h1>
            </div>
          </div>
          <div class="header-controls">
            ${this._renderModeSwitch()}
            <ha-icon-button .label=${"Refresh"} ?disabled=${this._loading} @click=${() => void this._load(true)}>
              <ha-icon icon="mdi:refresh"></ha-icon>
            </ha-icon-button>
          </div>
        </div>
        ${this._renderStatus()}
        <nav
          class="tabs"
          role="tablist"
          aria-label="MCP Guard sections"
          aria-orientation="horizontal"
          @keydown=${this._onTabKeydown}
        >
          ${TABS.map((tab) => this._renderTab(tab.id, tab.label))}
        </nav>
        ${this._actionError
          ? html`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
                this._actionError = "";
              }}
              >${this._actionError}</ha-alert
            >`
          : nothing}
        ${this._loadError
          ? html`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
                this._loadError = "";
              }}
              >${this._loadError}</ha-alert
            >`
          : nothing}
        ${this._renderTabPanel()} ${this._renderRevokeDialog()} ${this._renderCreateDialog()}
      </div>
    `;
  }

  static override styles = css`
    :host {
      display: block;
      color: var(--primary-text-color);
      box-sizing: border-box;
    }
    *,
    *::before,
    *::after {
      box-sizing: border-box;
    }
    /* One width for every tab, so switching tabs never moves the header or tabs. */
    .page {
      max-width: 1200px;
      margin: 0 auto;
      padding: 20px 16px 48px;
    }
    .page-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 12px;
    }
    .heading {
      min-width: 0;
    }
    .title-row {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .title-row ha-icon {
      color: var(--primary-color);
      --mdc-icon-size: 28px;
    }
    .title-row ha-menu-button {
      /* HA hides the sidebar on narrow screens; panels must offer their own toggle. */
      margin: -8px 0 -8px -8px;
      color: var(--primary-text-color);
    }
    h1 {
      margin: 0;
      white-space: nowrap;
      font-size: 24px;
      font-weight: 500;
      line-height: 1.25;
      letter-spacing: 0;
    }
    .page-header ha-icon-button {
      flex-shrink: 0;
      color: var(--secondary-text-color);
    }
    .tabs {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--divider-color);
      margin-bottom: 20px;
      overflow-x: auto;
      scrollbar-width: none;
    }
    .tabs::-webkit-scrollbar {
      display: none;
    }
    .tab {
      appearance: none;
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      border-radius: 6px 6px 0 0;
      color: var(--secondary-text-color);
      cursor: pointer;
      font: inherit;
      font-size: 14px;
      font-weight: 500;
      margin-bottom: -1px;
      padding: 12px 16px;
      white-space: nowrap;
    }
    .tab:hover {
      color: var(--primary-text-color);
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
    }
    .tab.active {
      color: var(--primary-color);
      border-bottom-color: var(--primary-color);
    }
    .tab:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: -2px;
    }
    .page-alert {
      display: block;
      margin-bottom: 16px;
    }
    .stack {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    ha-card {
      overflow: hidden;
    }
    .card-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      padding: 16px 20px;
      border-bottom: 1px solid var(--divider-color);
    }
    .card-title {
      margin: 0;
      font-size: 16px;
      font-weight: 500;
      line-height: 1.35;
    }
    .card-subtitle {
      margin: 2px 0 0;
      color: var(--secondary-text-color);
      font-size: 13px;
      line-height: 1.4;
    }
    .card-body {
      padding: 4px 20px;
    }
    .card-body.padded {
      padding: 16px 20px;
    }
    .row {
      display: flex;
      align-items: center;
      gap: 14px;
      padding: 14px 0;
    }
    .row + .row {
      border-top: 1px solid var(--divider-color);
    }
    .row-main {
      display: flex;
      flex: 1;
      flex-direction: column;
      gap: 3px;
      min-width: 0;
    }
    .row-title {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      font-size: 14px;
      font-weight: 500;
      gap: 8px;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }
    .row-meta {
      color: var(--secondary-text-color);
      font-size: 12.5px;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .row-actions {
      align-items: center;
      display: flex;
      flex-shrink: 0;
      gap: 8px;
    }
    .profile-select {
      min-width: 170px;
    }
    .filter-select {
      min-width: 170px;
    }
    .badge {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border: 1px solid transparent;
      border-radius: 999px;
      color: var(--secondary-text-color);
      display: inline-flex;
      font-size: 11px;
      font-weight: 500;
      line-height: 18px;
      padding: 0 8px;
      white-space: nowrap;
    }
    .badge.allow {
      background: rgba(67, 160, 71, 0.12);
      background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
      color: var(--success-color, #43a047);
    }
    .badge.deny {
      background: rgba(219, 68, 55, 0.12);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      color: var(--error-color, #db4437);
    }
    .badge.ask {
      background: rgba(255, 152, 0, 0.14);
      background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
      color: var(--warning-color, #ff9800);
    }
    .code {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 6px;
      font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
      font-size: 12.5px;
      letter-spacing: 0.06em;
      padding: 2px 7px;
      white-space: nowrap;
    }
    .loading {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding: 48px 16px;
      font-size: 13px;
    }
    .empty {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 36px 16px;
      text-align: center;
    }
    .empty ha-icon {
      --mdc-icon-size: 34px;
      opacity: 0.7;
    }
    .empty-title {
      color: var(--primary-text-color);
      font-size: 14px;
      font-weight: 500;
    }
    .empty-text {
      font-size: 13px;
      line-height: 1.45;
      max-width: 360px;
    }
    .fields {
      display: grid;
      font-size: 12.5px;
      gap: 4px 12px;
      grid-template-columns: max-content minmax(0, 1fr);
      line-height: 1.45;
      margin: 6px 0 0;
    }
    .fields dt {
      color: var(--secondary-text-color);
    }
    .fields dd {
      margin: 0;
      overflow-wrap: anywhere;
    }
    .connect {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .connect .hint {
      margin: 0;
    }
    .copy-line {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .copy-label {
      color: var(--secondary-text-color);
      font-size: 13px;
      font-weight: 500;
    }
    .head-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
    }
    .header-controls {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px 12px;
      justify-content: flex-end;
    }
    .mode-group {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 999px;
      display: inline-flex;
      gap: 2px;
      padding: 3px;
    }
    .segment {
      align-items: center;
      background: none;
      border: 0;
      border-radius: 999px;
      color: var(--secondary-text-color);
      cursor: pointer;
      display: inline-flex;
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      gap: 4px;
      padding: 5px 12px;
    }
    .segment ha-icon {
      --mdc-icon-size: 16px;
    }
    .segment.active {
      background: var(--card-background-color, #fff);
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);
      color: var(--primary-text-color);
    }
    .segment:disabled {
      cursor: default;
      opacity: 0.5;
    }
    .segment:focus-visible {
      outline: 2px solid var(--primary-color);
    }
    .power {
      align-items: center;
      color: var(--secondary-text-color);
      display: inline-flex;
      font-size: 13px;
      gap: 6px;
    }
    .conn-details {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px 16px;
      padding: 0 0 14px;
    }
    .log-day {
      color: var(--secondary-text-color);
      font-size: 12px;
      font-weight: 500;
      letter-spacing: 0.04em;
      padding: 16px 0 6px;
      text-transform: uppercase;
    }
    .log-day:first-child {
      padding-top: 8px;
    }
    .log-row {
      border-left: 3px solid transparent;
      border-top: 1px solid var(--divider-color);
      padding: 0 0 0 10px;
    }
    .log-day + .log-row {
      border-top: 0;
    }
    .log-row.deny {
      border-left-color: var(--error-color, #db4437);
    }
    .log-row.ask {
      border-left-color: var(--warning-color, #ff9800);
    }
    .log-row summary {
      align-items: baseline;
      cursor: pointer;
      display: flex;
      flex-wrap: wrap;
      font-size: 14px;
      gap: 4px 12px;
      list-style: none;
      padding: 10px 0;
    }
    .log-row summary::-webkit-details-marker {
      display: none;
    }
    .log-time {
      color: var(--secondary-text-color);
      font-size: 12.5px;
      font-variant-numeric: tabular-nums;
      min-width: 44px;
    }
    .log-title {
      font-weight: 500;
    }
    .log-meta {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    .log-row .fields {
      margin: 0 0 12px;
    }
    .log-note {
      color: var(--secondary-text-color);
      font-size: 13px;
      margin: -6px 0 8px 13px;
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
    .badge ha-icon {
      --mdc-icon-size: 14px;
      margin-right: 2px;
    }
    .filters {
      align-items: center;
      border-bottom: 1px solid var(--divider-color);
      display: flex;
      flex-wrap: wrap;
      gap: 8px 12px;
      padding: 12px 20px;
    }
    .filters .filter-select {
      min-width: 150px;
    }
    .filter-input {
      min-width: 180px;
    }
    @media (max-width: 700px) {
      .page-header {
        flex-wrap: wrap;
      }
      .header-controls {
        flex-wrap: nowrap;
        gap: 8px;
        justify-content: space-between;
        width: 100%;
      }
      .power span {
        display: none;
      }
    }
    .alert-action {
      /* ha-alert's action column is narrow; keep "Turn on" on one line. */
      flex-shrink: 0;
      min-width: max-content;
      white-space: nowrap;
    }
    .alert-link {
      color: var(--primary-color);
      font-weight: 500;
      white-space: nowrap;
    }
    .hint {
      color: var(--secondary-text-color);
      font-size: 13px;
      line-height: 1.45;
      margin: 12px 0 0;
    }
    .entity {
      align-items: center;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      display: flex;
      gap: 10px;
      min-width: 0;
      padding: 10px 12px;
    }
    .entity ha-icon {
      --mdc-icon-size: 20px;
      color: var(--secondary-text-color);
      flex-shrink: 0;
    }
    .dialog-body {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding-bottom: 4px;
    }
    .dialog-text {
      margin: 0;
      font-size: 14px;
      line-height: 1.5;
    }
    .dialog-actions {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      width: 100%;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .field input {
      background: var(--card-background-color);
      border: 1px solid var(--divider-color);
      border-radius: 10px;
      color: var(--primary-text-color);
      font: inherit;
      font-size: 14px;
      height: 48px;
      outline: none;
      padding: 0 14px;
      width: 100%;
    }
    .field input:focus {
      border-color: var(--primary-color);
      box-shadow: 0 0 0 1px var(--primary-color);
    }
    .field input::placeholder {
      color: var(--secondary-text-color);
    }
    .token-box {
      align-items: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      display: flex;
      gap: 8px;
      padding: 10px 12px;
    }
    .token-box code {
      flex: 1;
      font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
      font-size: 12.5px;
      min-width: 0;
      user-select: all;
      word-break: break-all;
    }
    @media (max-width: 640px) {
      .page {
        padding: 16px 12px 32px;
      }
      .card-head {
        padding: 14px 16px;
      }
      .card-body {
        padding: 4px 16px;
      }
      .card-body.padded {
        padding: 14px 16px;
      }
      .row {
        align-items: flex-start;
        flex-wrap: wrap;
      }
      .conn-row {
        flex-wrap: nowrap;
      }
      .profile-select,
      .filter-select {
        flex: 1;
        min-width: 140px;
      }
      .filter-select {
        width: 100%;
      }
      .entity-grid {
        grid-template-columns: 1fr;
      }
    }
  `;
}

if (!customElements.get("mcpguard-panel")) {
  customElements.define("mcpguard-panel", McpGuardPanel);
}
