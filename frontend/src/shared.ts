import { css } from "lit";

/** The parts of Home Assistant's frontend `hass` object the panel uses. */
export interface HassEntity {
  state: string;
  attributes: Record<string, unknown>;
}

export interface HassConnection {
  subscribeMessage<T>(
    callback: (message: T) => void,
    message: Record<string, unknown>,
  ): Promise<() => void | Promise<void>>;
}

export interface HomeAssistant {
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  callService(domain: string, service: string, data?: Record<string, unknown>): Promise<unknown>;
  connection: HassConnection;
  states?: Record<string, HassEntity>;
  language?: string;
  locale?: { language?: string };
  user?: { id: string; name?: string };
}

export function humanize(value: string): string {
  const text = value.replaceAll("_", " ").trim();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : value;
}

const PROFILE_NAMES: Record<string, string> = {
  // Display names only: the stored keys stay, so existing policies need no migration.
  claude_chat: "Chat",
  claude_code: "Developer",
  log_agent: "Read only",
};

export function profileName(name: string): string {
  return PROFILE_NAMES[name] ?? humanize(name);
}

export function errorMessage(error: unknown): string {
  if (typeof error === "string") return error;
  if (error !== null && typeof error === "object") {
    const message = (error as { message?: unknown }).message;
    if (typeof message === "string" && message) return message;
    const code = (error as { code?: unknown }).code;
    if (typeof code === "string" && code) return code.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
}

export const DOMAIN_ICONS: Record<string, string> = {
  automation: "mdi:robot",
  binary_sensor: "mdi:checkbox-marked-circle-outline",
  button: "mdi:gesture-tap-button",
  camera: "mdi:cctv",
  climate: "mdi:thermostat",
  cover: "mdi:window-shutter",
  device_tracker: "mdi:map-marker",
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
  update: "mdi:package-up",
  vacuum: "mdi:robot-vacuum",
  weather: "mdi:weather-partly-cloudy",
};

export function domainIcon(domain: string): string {
  return DOMAIN_ICONS[domain] ?? "mdi:shape-outline";
}

/** Card, badge and empty-state styles shared by the panel and the access editor. */
export const baseStyles = css`
  :host {
    color: var(--primary-text-color);
  }
  *,
  *::before,
  *::after {
    box-sizing: border-box;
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
    align-items: center;
    border-bottom: 1px solid var(--divider-color);
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    justify-content: space-between;
    padding: 16px 20px;
  }
  .card-title {
    font-size: 16px;
    font-weight: 500;
    line-height: 1.35;
    margin: 0;
  }
  .card-subtitle {
    color: var(--secondary-text-color);
    font-size: 13px;
    line-height: 1.4;
    margin: 2px 0 0;
  }
  .card-body {
    padding: 4px 20px;
  }
  .card-body.padded {
    padding: 16px 20px;
  }
  .secondary {
    color: var(--secondary-text-color);
    font-size: 12.5px;
  }
  .badge {
    background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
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
    background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
    color: var(--success-color, #43a047);
  }
  .badge.deny {
    background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
    color: var(--error-color, #db4437);
  }
  .badge.ask {
    background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
    color: var(--warning-color, #ff9800);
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
    max-width: 420px;
  }
`;
