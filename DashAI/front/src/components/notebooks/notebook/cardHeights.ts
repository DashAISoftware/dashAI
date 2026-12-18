import { safeLocalStorage } from "../../../utils/storage";

const STORAGE_KEY = "dashai_explorer_card_heights";
const MAX_ENTRIES = 200;
const MAX_HEIGHT = 4000;

const heights = new Map<string, number>();
let loaded = false;

const isHeight = (value: unknown): value is number =>
  typeof value === "number" &&
  Number.isFinite(value) &&
  value > 0 &&
  value <= MAX_HEIGHT;

function readStored(): Record<string, number> {
  try {
    const raw = safeLocalStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
      return {};
    const result: Record<string, number> = {};
    Object.entries(parsed as Record<string, unknown>).forEach(
      ([key, value]) => {
        if (isHeight(value)) result[key] = Math.round(value);
      },
    );
    return result;
  } catch {
    return {};
  }
}

function writeStored(change: (stored: Record<string, number>) => void) {
  try {
    const stored = readStored();
    change(stored);
    const kept = Object.entries(stored).slice(-MAX_ENTRIES);
    safeLocalStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(Object.fromEntries(kept)),
    );
  } catch {
    return;
  }
}

function load() {
  if (loaded) return;
  loaded = true;
  Object.entries(readStored()).forEach(([key, value]) => {
    if (!heights.has(key)) heights.set(key, value);
  });
}

export function readCardHeight(key: string): number | undefined {
  load();
  return heights.get(key);
}

export function rememberCardHeight(key: string, height: number) {
  if (!isHeight(height)) return;
  load();
  const value = Math.round(height);
  if (heights.get(key) === value) return;
  heights.set(key, value);
  writeStored((stored) => {
    delete stored[key];
    stored[key] = value;
  });
}

export function forgetCardHeight(key: string) {
  load();
  if (!heights.has(key)) return;
  heights.delete(key);
  writeStored((stored) => {
    delete stored[key];
  });
}
