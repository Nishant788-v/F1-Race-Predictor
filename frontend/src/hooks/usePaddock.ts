import { useSyncExternalStore } from "react";
import { refresh, stories, type Story } from "../data/paddock";

const repo = "Nishant788-v/F1-Race-Predictor";
const origin = "https://raw.githubusercontent.com/" + repo + "/paddock-data/headlines.json";
// A snapshot-only build must work before the optional delivery branch exists.
const endpoint = import.meta.env.VITE_PADDOCK_URL || "";
const runs = "https://api.github.com/repos/" + repo + "/actions/workflows/paddock.yml/runs?event=schedule&branch=main&per_page=6";
const hour = 3600_000;
const cacheKey = "paddock-v1:" + endpoint;
const bundled = refresh.sources.formula1.lastSuccess;
const briefs = stories.filter((row) => !row.external);

type Feed = { schema: number; updated: string; headlines: Story[] };
type View = { rows: Story[]; updated: string; checked: string; unavailable: boolean };

function timestamp(value: string, now: number) {
  return typeof value === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(value)
    && Date.parse(value) <= now && new Date(value).toISOString().replace(".000Z", "Z") === value;
}

function key(row: Story) {
  return row.source === "Formula 1" ? row.url.split(".").pop() : row.url;
}

// The delivery channel can supply only direct links. Never accept a story body,
// local route, image, or association outside the expected data shape.
export function readFeed(data: Feed, now = Date.now()) {
  if (data.schema !== 1 || !timestamp(data.updated, now) || !Array.isArray(data.headlines)
      || !data.headlines.length || data.headlines.length > 6) throw Error("Invalid feed");
  const seen = new Set(briefs.map(key));
  const ids = new Set<string>();
  const rows: Story[] = [...briefs];
  for (const { id, title, date, source, url, category, drivers, teams, external } of data.headlines) {
    if (external !== true || source !== "Formula 1" || typeof url !== "string"
      || !/^https:\/\/www\.formula1\.com\/en\/latest\/article\/[\w.-]+\.[A-Za-z0-9]+$/.test(url)
      || typeof id !== "string" || !/^f1-[0-9a-f]{16}$/.test(id) || !timestamp(date, Date.parse(data.updated))
      || typeof title !== "string" || !title.trim() || title.length > 400 || /[<>\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/.test(title)
      || !["Drivers","Teams","News"].includes(category)
      || ![drivers, teams].every((a) => Array.isArray(a) && a.every((v) => typeof v === "string" && /^[a-z_]+$/.test(v)))) {
      throw Error("Invalid headline");
    }
    const item = { id, title, date, source, url, category, drivers, teams, external };
    if (seen.has(key(item)) || ids.has(id)) continue;
    seen.add(key(item));
    ids.add(id);
    rows.push(item);
  }
  return rows.sort((a,b) => b.date.localeCompare(a.date));
}

export function stale(checked: string, now = Date.now()) {
  return !timestamp(checked, now) || now - Date.parse(checked) > 3 * hour;
}

let view: View = { rows: stories, updated: bundled, checked: bundled, unavailable: !refresh.sources.formula1.available };
const listeners = new Set<() => void>();
let lastPoll = 0;
let pending = false;
let timer = 0;

function accept(feed: Feed) {
  const rows = readFeed(feed);
  if (feed.updated < view.updated) throw Error("Older snapshot");
  view = { rows, updated: feed.updated, checked: feed.updated, unavailable: false };
}

async function json(url: string) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(url, { cache: "no-store", credentials: "omit", signal: controller.signal });
    if (!response.ok) throw Error("Unavailable");
    return await response.json();
  } finally {
    window.clearTimeout(timeout);
  }
}

async function poll() {
  if (!endpoint || pending || document.hidden || Date.now() - lastPoll < 15 * 60_000) return;
  pending = true;
  lastPoll = Date.now();
  try {
    const feed = await json(endpoint);
    accept(feed);
    try { localStorage.setItem(cacheKey, JSON.stringify(feed)); } catch { /* Optional offline cache. */ }
    // An unchanged feed does not need a commit. A successful scheduled run
    // independently confirms when the publisher was last checked.
    if (endpoint === origin) {
      const { workflow_runs } = await json(runs);
      const done = workflow_runs.filter((r: { status: string }) => r.status === "completed");
      const success = done.find((r: { conclusion: string }) => r.conclusion === "success");
      if (success && timestamp(success.updated_at, Date.now()) && success.updated_at > view.checked) {
        view.checked = success.updated_at;
      }
      view.unavailable = Boolean(done.length && done[0].conclusion !== "success");
    }
  } catch {
    view = { ...view, unavailable: true };
  } finally {
    pending = false;
    listeners.forEach((listener) => listener());
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    if (endpoint && !lastPoll) {
      try { accept(JSON.parse(localStorage.getItem(cacheKey) || "null")); } catch { /* Start with bundled data. */ }
    }
    void poll();
    document.addEventListener("visibilitychange", poll);
    timer = window.setInterval(() => {
      view = { ...view };
      listeners.forEach((notify) => notify());
      void poll();
    }, 15 * 60_000);
  }
  return () => {
    listeners.delete(listener);
    if (!listeners.size) {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", poll);
    }
  };
}

export function usePaddock() {
  return useSyncExternalStore(subscribe, () => view);
}
