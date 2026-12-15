import { LitElement, css, html, nothing, type PropertyValues } from "lit";

type TabId = "connections" | "activity" | "permissions";

interface HassEntity {
  state: string;
  attributes: Record<string, unknown>;
}

interface HassConnection {
  subscribeMessage<T>(
    callback: (message: T) => void,
    message: Record<string, unknown>,
  ): Promise<() => void | Promise<void>>;
}

interface HomeAssistant {
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  callService(domain: string, service: string, data?: Record<string, unknown>): Promise<unknown>;
  connection: HassConnection;
  states?: Record<string, HassEntity>;
  language?: string;
  locale?: { language?: string };
}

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
  policy_valid: boolean;
  issues: string[];
}

interface PreviewResponse {
  profile: string;
  read: Record<string, string[]>;
  control: Record<string, string[]>;
  scripts: { entity_id: string; tier: string }[];
  hidden: Record<string, number>;
  labels: Record<string, string>;
}

interface AuditResponse {
  records: AuditRecord[];
  facets: { clients: string[]; tools: string[] };
}

interface SelectOption {
  value: string;
  label: string;
  secondary?: string;
  disabled?: boolean;
}

type SelectEvent = CustomEvent<{ value?: string | number }>;

const DECISION_LABEL: Record<string, string> = { allow: "Allowed", deny: "Denied", ask: "Asked" };

const DOMAIN_ICONS: Record<string, string> = {
  automation: "mdi:robot",
  binary_sensor: "mdi:checkbox-marked-circle-outline",
  button: "mdi:gesture-tap-button",
  camera: "mdi:cctv",
  climate: "mdi:thermostat",
  cover: "mdi:window-shutter",
  event: "mdi:calendar-star",
  fan: "mdi:fan",
  humidifier: "mdi:air-humidifier",
  input_boolean: "mdi:toggle-switch",
  input_number: "mdi:ray-vertex",
  input_select: "mdi:format-list-bulleted",
  light: "mdi:lightbulb",
  lock: "mdi:lock",
  media_player: "mdi:cast",
  number: "mdi:ray-vertex",
  person: "mdi:account",
  scene: "mdi:palette",
  script: "mdi:script-text",
  select: "mdi:format-list-bulleted",
  sensor: "mdi:gauge",
  switch: "mdi:toggle-switch",
  vacuum: "mdi:robot-vacuum",
};

function releaseSubscription(unsubscribe: () => void | Promise<void>): void {
  try {
    void Promise.resolve(unsubscribe()).catch(() => undefined);
  } catch {
    // The socket may already be gone.
  }
}

function errorMessage(error: unknown): string {
  if (typeof error === "string") return error;
  if (error !== null && typeof error === "object") {
    const message = (error as { message?: unknown }).message;
    if (typeof message === "string" && message) return message;
    const code = (error as { code?: unknown }).code;
    if (typeof code === "string" && code) return code.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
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
  default: "not labelled",
  "limit:entities_per_call": "too many entities in one call",
};

function ruleText(rule: string): string {
  if (RULE_TEXT[rule]) return RULE_TEXT[rule];
  if (rule.startsWith("label:")) return `label ${rule.slice(6).replaceAll("_", " ")}`;
  return rule.replaceAll("_", " ");
}

const PROFILE_NAMES: Record<string, string> = {
  claude_chat: "Claude chat",
  claude_code: "Claude Code",
  log_agent: "Log agent",
};

function profileName(name: string): string {
  return PROFILE_NAMES[name] ?? humanize(name);
}

// Why entities are invisible to a profile (`hidden` in mcpguard/policy/preview).
const HIDDEN_REASONS: { key: string; title: string; text: string }[] = [
  { key: "unlabelled", title: "Not labelled", text: "No AI label gives this profile access. Default deny." },
  { key: "denied_domain", title: "Always denied", text: "Locks, alarms, cameras, people and trackers, scripts, automations, helpers and other sensitive domains." },
  { key: "never_label", title: "Labelled AI never", text: "Blocked for every profile, whatever else it is labelled." },
  { key: "profile_rule", title: "Denied by this profile", text: "A deny rule in the profile matches." },
  { key: "ha_hidden", title: "Hidden or disabled in Home Assistant", text: "Agents never see these." },
  { key: "mcpguard", title: "MCP Guard itself", text: "The kill switch and MCP Guard sensors." },
];

const LABEL_LINKS: { role: string; name: string }[] = [
  { role: "ai_read", name: "AI read" },
  { role: "ai_control", name: "AI control" },
  { role: "ai_ask", name: "AI ask" },
  { role: "ai_never", name: "AI never" },
];

// Above this many entities in one domain, its group starts collapsed.
const GROUP_COLLAPSE_AT = 12;

function humanize(value: string): string {
  const text = value.replaceAll("_", " ").trim();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : value;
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
    _preview: { state: true },
    _previewProfile: { state: true },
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
    _permSearch: { state: true },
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
  declare _preview: PreviewResponse | undefined;
  declare _previewProfile: string;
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
  declare _facets: { clients: string[]; tools: string[] };
  declare _permSearch: string;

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
    this._preview = undefined;
    this._previewProfile = "";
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
    this._permSearch = "";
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
      this._preview = undefined;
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
    if (clean === "activity" || clean === "permissions" || clean === "connections") {
      return clean;
    }
    return "connections";
  }

  private _syncTabFromLocation(): void {
    const tab = this._tabFromLocation();
    if (tab !== this._tab) {
      this._tab = tab;
      this._actionError = "";
      this._preview = undefined;
      if (this.hass) void this._load(true);
    }
  }

  private _navigate(tab: TabId): void {
    if (tab === this._tab) return;
    this._tab = tab;
    this._actionError = "";
    this._loadError = "";
    this._preview = undefined;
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

  private _ensurePreviewProfile(): void {
    if (!this._profiles.some((profile) => profile.name === this._previewProfile)) {
      const preferred = this._profiles.find((profile) => profile.name === "claude_chat") ?? this._profiles[0];
      this._previewProfile = preferred?.name ?? "";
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
        const result = await hass.callWS<AuditResponse>(query);
        if (seq !== this._seq) return;
        this._records = result.records;
        this._facets = result.facets ?? { clients: [], tools: [] };
        this._loadError = "";
      } else {
        const profiles = await hass.callWS<ProfilesResponse>({ type: "mcpguard/profiles/list" });
        if (seq !== this._seq) return;
        this._profiles = profiles.profiles;
        this._clients = profiles.clients;
        this._ensurePreviewProfile();
        if (!this._previewProfile) {
          this._preview = undefined;
          this._loadError = "";
          return;
        }
        const preview = await hass.callWS<PreviewResponse>({
          type: "mcpguard/policy/preview",
          profile: this._previewProfile,
        });
        if (seq !== this._seq) return;
        this._preview = preview;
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

  private _onPreviewProfileSelected(event: SelectEvent): void {
    event.stopPropagation();
    const profile = event.detail.value;
    if (typeof profile !== "string" || !profile || profile === this._previewProfile) return;
    this._previewProfile = profile;
    this._preview = undefined;
    void this._load(true);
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

  private _clearActivityFilters(): void {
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
      this._entityFilter.trim() !== ""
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

  private _domainIcon(entityId: string): string {
    const domain = entityId.split(".")[0] ?? "";
    return DOMAIN_ICONS[domain] ?? "mdi:cube-outline";
  }

  private _activityTitle(record: AuditRecord): string {
    if (record.event === "tool_call") {
      return record.tool ?? "Tool call";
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

  private _recordIcon(record: AuditRecord): string {
    if (record.decision === "deny") return "mdi:cancel";
    if (record.decision === "ask") return "mdi:hand-back-right";
    if (record.event === "tool_call") return "mdi:wrench";
    if (record.event.startsWith("connection_")) return "mdi:link-variant";
    if (record.event.startsWith("approval_")) return "mdi:cellphone";
    if (record.event.startsWith("auth_")) return "mdi:key";
    return "mdi:history";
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
      ["Approver", record.approver],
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
    const tabs: TabId[] = ["connections", "activity", "permissions"];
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
        <div class="icon-tile ask">
          <ha-icon icon="mdi:cellphone-link"></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${request.client}</span>
            <span class="badge ask">Pending</span>
          </div>
          <div class="row-meta">
            Profile ${profileName(request.profile)} · Check the phone prompt or approve here with code
            <span class="code">${request.words}</span>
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
    const meta: string[] = [
      connection.last_used_at ? `Last used ${this._relativeTime(connection.last_used_at)}` : "Never used",
      `Created ${this._formatDate(connection.created_at)}`,
    ];
    if (connection.last_ip) meta.push(`Last IP ${connection.last_ip}`);
    if (isStatic) meta.push("No approval prompts");
    const profileOptions: SelectOption[] = this._profiles.map((profile) => ({
      value: profile.name,
      label: profileName(profile.name),
      secondary: profile.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: isStatic && profile.ask_tier,
    }));
    return html`
      <div class="row">
        <div class="icon-tile ${isStatic ? "neutral" : "allow"}">
          <ha-icon icon=${isStatic ? "mdi:robot" : "mdi:account-key"}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${connection.client_name}</span>
            <span class="badge">${isStatic ? "Static token" : "OAuth"}</span>
          </div>
          <div class="row-meta">${meta.join(" · ")}</div>
        </div>
        <div class="row-actions">
          <ha-select
            class="profile-select"
            label="Profile"
            .options=${profileOptions}
            .value=${connection.profile}
            .disabled=${busy || profileOptions.length === 0}
            @selected=${(event: SelectEvent) => void this._changeProfile(connection, event)}
          ></ha-select>
          <ha-button
            appearance="plain"
            variant="danger"
            ?disabled=${busy}
            @click=${() => this._openRevoke(connection)}
          >
            Revoke
          </ha-button>
        </div>
      </div>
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
        <div class="card-head">
          <div>
            <h2 class="card-title">Connect a client</h2>
            <p class="card-subtitle">New clients need approval on an approver phone before they can connect.</p>
          </div>
        </div>
        <div class="card-body padded connect">
          ${url
            ? html`
                ${this._renderCopyLine("url", "Connector URL", url)}
                <p class="hint">
                  <strong>Claude</strong> (web, desktop, mobile): Settings → Connectors → Add custom connector, paste the
                  URL, then Connect.
                </p>
                ${this._renderCopyLine("code", "Claude Code", `claude mcp add --transport http mcpguard ${url}`)}
              `
            : html`<ha-alert alert-type="warning">
                MCP Guard has no HTTPS external URL, so Claude cannot connect. Set up Nabu Casa remote access or an
                external URL, then reconfigure MCP Guard.
              </ha-alert>`}
        </div>
      </ha-card>
    `;
  }

  private _renderConnections() {
    const noAsk = this._noAskProfiles();
    return html`
      <div class="stack">
        ${this._renderConnect()}
        ${this._requests.length
          ? html`
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Pending connection requests</h2>
                    <p class="card-subtitle">Approve or reject new AI clients before they can connect.</p>
                  </div>
                </div>
                <div class="card-body">${this._requests.map((request) => this._renderRequestRow(request))}</div>
              </ha-card>
            `
          : nothing}
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Connections</h2>
              <p class="card-subtitle">
                ${this._connections.length === 0
                  ? "No active connections"
                  : `${this._connections.length} active ${this._connections.length === 1 ? "connection" : "connections"}`}
              </p>
            </div>
            <ha-button
              appearance="outlined"
              ?disabled=${noAsk.length === 0 || Boolean(this._busy)}
              @click=${this._openCreate}
            >
              <ha-icon slot="start" icon="mdi:plus"></ha-icon>
              Create static token
            </ha-button>
          </div>
          <div class="card-body">
            ${this._connections.length === 0
              ? this._renderEmpty(
                  "mdi:link-variant",
                  "No connections yet",
                  "Connect Claude with the connector URL above, or create a static token for an unattended agent.",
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

  private _renderActivityRecord(record: AuditRecord) {
    const tone = this._recordTone(record);
    // Only decisions get a badge; for other events the title already says what happened.
    const badge = record.decision ? DECISION_LABEL[record.decision] ?? humanize(record.decision) : "";
    const meta: string[] = [this._formatTime(record.ts)];
    if (record.client) meta.push(record.client);
    if (record.outcome && record.outcome !== "ok" && record.outcome !== record.event && record.outcome !== "denied") {
      meta.push(record.outcome.replaceAll("_", " "));
    }
    if (record.rule) meta.push(ruleText(record.rule));
    if (record.duration_ms !== null && record.duration_ms !== undefined) meta.push(`${record.duration_ms} ms`);
    if (record.resolved_entities.length) {
      meta.push(`${record.resolved_entities.length} ${record.resolved_entities.length === 1 ? "entity" : "entities"}`);
    }
    return html`
      <div class="row activity-row">
        <div class="icon-tile ${tone}">
          <ha-icon icon=${this._recordIcon(record)}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${this._activityTitle(record)}</span>
            ${badge ? html`<span class="badge ${tone}">${badge}</span>` : nothing}
          </div>
          <div class="row-meta">${meta.join(" · ")}</div>
          <details class="record-details">
            <summary>Details</summary>
            <dl class="fields">
              ${this._recordFields(record).map(([label, value]) => html`<dt>${label}</dt><dd>${value}</dd>`)}
            </dl>
          </details>
        </div>
      </div>
    `;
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
            <div>
              <h2 class="card-title">Activity</h2>
              <p class="card-subtitle">Recent tool calls and access events.</p>
            </div>
            <ha-button appearance="plain" ?disabled=${this._records.length === 0} @click=${this._exportActivity}>
              <ha-icon slot="start" icon="mdi:download"></ha-icon>
              Export
            </ha-button>
          </div>
          <div class="filters">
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
              .options=${[
                { value: "all", label: "All tools" },
                ...this._facetOptions(this._facets.tools, this._toolFilter),
              ]}
              .value=${this._toolFilter}
              @selected=${(event: SelectEvent) => this._onFacetSelected("tool", event)}
            ></ha-select>
            <ha-input
              class="filter-input"
              label="Entity"
              placeholder="light.kitchen"
              .value=${this._entityFilter}
              @input=${this._onEntityFilterInput}
            ></ha-input>
            ${this._activityFiltered()
              ? html`<ha-button appearance="plain" size="s" @click=${this._clearActivityFilters}>Clear</ha-button>`
              : nothing}
          </div>
          <div class="card-body">
            ${this._records.length === 0
              ? this._activityFiltered()
                ? this._renderEmpty("mdi:filter-variant", "No matching activity", "Try other filters, or clear them.")
                : this._renderEmpty(
                    "mdi:history",
                    "No activity yet",
                    "Tool calls and connection events will appear here.",
                  )
              : this._records.map((record) => this._renderActivityRecord(record))}
          </div>
        </ha-card>
      </div>
    `;
  }

  private _renderEntity(entityId: string) {
    const name = this._entityName(entityId);
    return html`
      <div class="entity" title=${entityId}>
        <ha-icon icon=${this._domainIcon(entityId)}></ha-icon>
        <div class="entity-text">
          <div class="entity-name">${name}</div>
          <div class="entity-id">${entityId}</div>
        </div>
      </div>
    `;
  }

  private _matchesSearch(entityId: string): boolean {
    const query = this._permSearch.trim().toLowerCase();
    if (!query) return true;
    return entityId.includes(query) || this._entityName(entityId).toLowerCase().includes(query);
  }

  private _renderTierGroups(data: Record<string, string[]>, emptyText: string) {
    const tiers = ["allow", "ask"].filter((tier) => (data[tier]?.length ?? 0) > 0);
    if (tiers.length === 0) {
      return html`<div class="empty small">${emptyText}</div>`;
    }
    const searching = this._permSearch.trim() !== "";
    return html`
      ${tiers.map((tier) => {
        const all = data[tier] ?? [];
        const matches = all.filter((entityId) => this._matchesSearch(entityId)).sort();
        const byDomain = new Map<string, string[]>();
        for (const entityId of matches) {
          const domain = entityId.split(".")[0] ?? "";
          byDomain.set(domain, [...(byDomain.get(domain) ?? []), entityId]);
        }
        const groups = [...byDomain.entries()].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
        return html`
          <section class="tier-group">
            <div class="section-label">
              <span class="badge ${tier}">${tier === "allow" ? "Allowed" : "Needs approval"}</span>
              <span class="count">${searching ? `${matches.length} of ${all.length}` : all.length}</span>
            </div>
            ${groups.length === 0
              ? html`<div class="empty small">No matches.</div>`
              : groups.map(
                  ([domain, ids]) => html`
                    <ha-expansion-panel
                      outlined
                      class="domain-group"
                      .header=${`${humanize(domain)} · ${ids.length}`}
                      .expanded=${searching || ids.length <= GROUP_COLLAPSE_AT}
                    >
                      <div class="entity-grid">${ids.map((entityId) => this._renderEntity(entityId))}</div>
                    </ha-expansion-panel>
                  `,
                )}
          </section>
        `;
      })}
    `;
  }

  private _renderHidden(preview: PreviewResponse) {
    const hidden = preview.hidden ?? {};
    const rows = HIDDEN_REASONS.filter((reason) => (hidden[reason.key] ?? 0) > 0);
    if (rows.length === 0) return nothing;
    const total = rows.reduce((sum, reason) => sum + (hidden[reason.key] ?? 0), 0);
    return html`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Hidden from this profile</h2>
            <p class="card-subtitle">
              ${total} ${total === 1 ? "entity" : "entities"} this profile cannot see. Agents are not told these exist.
            </p>
          </div>
        </div>
        <div class="card-body">
          ${rows.map(
            (reason) => html`
              <div class="row">
                <div class="row-main">
                  <div class="row-title">
                    <span>${reason.title}</span>
                    <span class="count">${hidden[reason.key]}</span>
                  </div>
                  <div class="row-meta">${reason.text}</div>
                </div>
              </div>
            `,
          )}
        </div>
      </ha-card>
    `;
  }

  private _renderLabelLinks(labels: Record<string, string>) {
    const links = LABEL_LINKS.filter((link) => labels[link.role]);
    if (links.length === 0) return nothing;
    return html`
      <div class="label-links">
        <span class="hint-inline">Change access with labels in Home Assistant:</span>
        ${links.map((link) => {
          const path = `/config/entities?label=${encodeURIComponent(labels[link.role] ?? "")}`;
          return html`<a class="label-link" href=${path} @click=${(event: Event) => this._goTo(event, path)}
            >${link.name}</a
          >`;
        })}
      </div>
    `;
  }

  private _renderPermissions() {
    const profile = this._profiles.find((item) => item.name === this._previewProfile);
    const preview = this._preview;
    const profileOptions: SelectOption[] = this._profiles.map((item) => ({
      value: item.name,
      label: profileName(item.name),
      secondary: item.ask_tier ? "Approvals enabled" : "No approval prompts",
    }));
    return html`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Permissions</h2>
              <p class="card-subtitle">What this profile can read and control. Everything else is denied.</p>
            </div>
          </div>
          <div class="card-body padded">
            ${this._profiles.length === 0
              ? this._renderEmpty("mdi:shield-off-outline", "No profiles available", "Fix the integration policy to preview permissions.")
              : html`
                  <ha-select
                    label="Profile"
                    .options=${profileOptions}
                    .value=${this._previewProfile}
                    .disabled=${this._loading}
                    @selected=${this._onPreviewProfileSelected}
                  ></ha-select>
                  ${profile
                    ? html`
                        <p class="hint">
                          ${profile.ask_tier
                            ? "Actions marked Ask wait for your approval."
                            : "This profile has no ask tier, so actions that would ask are denied."}
                        </p>
                      `
                    : nothing}
                  ${preview ? this._renderLabelLinks(preview.labels ?? {}) : nothing}
                  <ha-input
                    class="perm-search"
                    label="Search entities"
                    placeholder="Name or entity ID"
                    .value=${this._permSearch}
                    @input=${(event: Event) => {
                      this._permSearch = (event.target as HTMLInputElement).value ?? "";
                    }}
                  ></ha-input>
                `}
          </div>
        </ha-card>
        ${preview
          ? html`
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Read access</h2>
                    <p class="card-subtitle">Entities this profile can inspect.</p>
                  </div>
                </div>
                <div class="card-body">${this._renderTierGroups(preview.read, "No readable entities.")}</div>
              </ha-card>
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Control access</h2>
                    <p class="card-subtitle">
                      What this profile can switch. Allowed entities change straight away. Entities that need
                      approval are refused for now: approval prompts for actions arrive in a later version.
                    </p>
                  </div>
                </div>
                <div class="card-body">${this._renderTierGroups(preview.control, "No controllable entities.")}</div>
              </ha-card>
              ${preview.scripts.length
                ? html`
                    <ha-card>
                      <div class="card-head">
                        <div>
                          <h2 class="card-title">Scripts</h2>
                          <p class="card-subtitle">Scripts this profile may run.</p>
                        </div>
                      </div>
                      <div class="card-body">
                        ${preview.scripts.map(
                          (script) => html`
                            <div class="row">
                              <div class="icon-tile neutral">
                                <ha-icon icon="mdi:script-text"></ha-icon>
                              </div>
                              <div class="row-main">
                                <div class="row-title">
                                  <span>${this._entityName(script.entity_id)}</span>
                                  <span class="badge ${script.tier}">${humanize(script.tier)}</span>
                                </div>
                                <div class="row-meta">${script.entity_id}</div>
                              </div>
                            </div>
                          `,
                        )}
                      </div>
                    </ha-card>
                  `
                : nothing}
              ${this._renderHidden(preview)}
              <div class="security-note">
                <ha-icon icon="mdi:lock-outline"></ha-icon>
                <span>
                  AI never, AI protected, MCP Guard's own entities and always-denied domains cannot be overridden by a
                  profile.
                </span>
              </div>
            `
          : nothing}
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
    if (this._loading) {
      return html`
        <div class="loading">
          <ha-spinner></ha-spinner>
          <span>Loading…</span>
        </div>
      `;
    }
    if (this._tab === "connections") return this._renderConnections();
    if (this._tab === "activity") return this._renderActivity();
    return this._renderPermissions();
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
      ${enabled === true
        ? html`<div class="status-strip">
            <span class="status-dot"></span>
            <span>Agent access is on</span>
            <ha-button
              appearance="plain"
              variant="danger"
              size="s"
              ?loading=${this._toggling}
              ?disabled=${this._toggling || !status.kill_switch}
              @click=${() => void this._setEnabled(false)}
              >Turn off</ha-button
            >
          </div>`
        : nothing}
    `;
  }

  private _renderTabPanel() {
    const tab = this._tab;
    return html`
      <div id="${tab}-panel" class="tab-panel" role="tabpanel" aria-labelledby="tab-${tab}">
        ${this._renderContent()}
      </div>
    `;
  }

  protected override render() {
    return html`
      <div class="page">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              ${this.narrow
                ? html`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>`
                : html`<ha-icon icon="mdi:shield-key"></ha-icon>`}
              <h1>MCP Guard</h1>
            </div>
            <p class="subtitle">AI access, approvals and activity for Home Assistant</p>
          </div>
          <ha-icon-button .label=${"Refresh"} ?disabled=${this._loading} @click=${() => void this._load(true)}>
            <ha-icon icon="mdi:refresh"></ha-icon>
          </ha-icon-button>
        </div>
        ${this._renderStatus()}
        <nav
          class="tabs"
          role="tablist"
          aria-label="MCP Guard sections"
          aria-orientation="horizontal"
          @keydown=${this._onTabKeydown}
        >
          ${this._renderTab("connections", "Connections")} ${this._renderTab("activity", "Activity")}
          ${this._renderTab("permissions", "Permissions")}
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
    .page {
      max-width: 960px;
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
      font-size: 24px;
      font-weight: 500;
      line-height: 1.25;
      letter-spacing: 0;
    }
    .subtitle {
      margin: 4px 0 0;
      color: var(--secondary-text-color);
      font-size: 14px;
      line-height: 1.4;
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
    .icon-tile {
      align-items: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 50%;
      color: var(--secondary-text-color);
      display: flex;
      flex-shrink: 0;
      height: 40px;
      justify-content: center;
      width: 40px;
    }
    .icon-tile ha-icon {
      --mdc-icon-size: 22px;
    }
    .icon-tile.allow {
      background: rgba(67, 160, 71, 0.12);
      background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
      color: var(--success-color, #43a047);
    }
    .icon-tile.deny {
      background: rgba(219, 68, 55, 0.12);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      color: var(--error-color, #db4437);
    }
    .icon-tile.ask {
      background: rgba(255, 152, 0, 0.12);
      background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
      color: var(--warning-color, #ff9800);
    }
    .icon-tile.neutral {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      color: var(--secondary-text-color);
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
      text-transform: capitalize;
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
    .empty.small {
      padding: 20px 8px;
      font-size: 13px;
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
    .record-details {
      margin-top: 4px;
    }
    .record-details summary {
      color: var(--primary-color);
      cursor: pointer;
      font-size: 12px;
      width: fit-content;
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
    .head-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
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
    .status-strip {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      font-size: 13px;
      gap: 8px;
      margin: -4px 0 8px;
    }
    .status-dot {
      background: var(--success-color, #43a047);
      border-radius: 50%;
      height: 8px;
      width: 8px;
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
    .perm-search {
      display: block;
      margin-top: 12px;
    }
    .label-links {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 6px 8px;
      margin-top: 12px;
    }
    .hint-inline {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    .label-link {
      border: 1px solid var(--divider-color);
      border-radius: 999px;
      color: var(--primary-color);
      font-size: 12.5px;
      padding: 2px 10px;
      text-decoration: none;
    }
    .label-link:hover {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
    }
    .domain-group {
      display: block;
      margin-bottom: 8px;
      --expansion-panel-content-padding: 0 12px 12px;
    }
    .alert-action {
      /* ha-alert's action column is narrow; keep "Turn on" on one line. */
      flex-shrink: 0;
      min-width: max-content;
      white-space: nowrap;
    }
    .activity-row {
      align-items: flex-start;
    }
    .activity-row .icon-tile {
      margin-top: 2px;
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
    .tier-group + .tier-group {
      margin-top: 18px;
    }
    .tier-group:first-child {
      margin-top: 8px;
    }
    .section-label {
      align-items: center;
      display: flex;
      gap: 8px;
      margin: 0 0 8px;
    }
    .count {
      color: var(--secondary-text-color);
      font-size: 12px;
    }
    .entity-grid {
      display: grid;
      gap: 8px;
      grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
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
    .entity-text {
      min-width: 0;
    }
    .entity-name {
      font-size: 13px;
      font-weight: 500;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .entity-id {
      color: var(--secondary-text-color);
      font-size: 11.5px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .security-note {
      align-items: flex-start;
      color: var(--secondary-text-color);
      display: flex;
      font-size: 12.5px;
      gap: 8px;
      line-height: 1.45;
      padding: 0 4px;
    }
    .security-note ha-icon {
      --mdc-icon-size: 18px;
      flex-shrink: 0;
      margin-top: 1px;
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
    .field-label {
      color: var(--secondary-text-color);
      font-size: 13px;
      font-weight: 500;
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
      .row-actions {
        padding-left: 54px;
        width: 100%;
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
