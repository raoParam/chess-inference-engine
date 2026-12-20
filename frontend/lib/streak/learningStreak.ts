"use client";

export type StreakActivityType = "bot_game" | "game_review" | "daily_puzzle";

export interface StreakActivityRecord {
  id: string;
  identity: string;
  activityType: StreakActivityType;
  eventKey: string;
  dateKey: string;
  timestamp: number;
}

export interface StreakDaySummary {
  dateKey: string;
  label: string;
  count: number;
  active: boolean;
}

export interface LearningStreakSummary {
  identity: string;
  currentStreak: number;
  longestStreak: number;
  activeToday: boolean;
  totalActivities: number;
  last7Days: StreakDaySummary[];
  last35Days: StreakDaySummary[];
}

const DB_NAME = "chesslysis-learning";
const STORE_NAME = "activities";
const listeners = new Set<(identity: string) => void>();

export function getLearningIdentity(username?: string | null): string {
  const clean = username?.trim().toLowerCase();
  return clean ? `chesscom:${clean}` : "guest";
}

export function getCurrentLearningIdentity(): string {
  if (typeof window === "undefined") return "guest";
  try {
    return getLearningIdentity(localStorage.getItem("chesslysis_chesscom_username"));
  } catch {
    return "guest";
  }
}

export function toLocalDateKey(date: Date = new Date()): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function addDaysToDateKey(dateKey: string, delta: number): string {
  const [y, m, d] = dateKey.split("-").map(Number);
  const dt = new Date(y, m - 1, d + delta);
  return toLocalDateKey(dt);
}

function openStreakDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof window === "undefined" || !("indexedDB" in window)) {
      reject(new Error("IndexedDB unavailable"));
      return;
    }
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: "id" });
        store.createIndex("identity", "identity", { unique: false });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error || new Error("Could not open learning DB"));
  });
}

export function subscribeStreakUpdates(fn: (identity: string) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export async function recordLearningActivity(
  activityType: StreakActivityType,
  eventKey: string,
  username?: string | null
): Promise<boolean> {
  if (typeof window === "undefined" || !eventKey) return false;
  const identity = username !== undefined ? getLearningIdentity(username) : getCurrentLearningIdentity();
  const id = `${identity}|${activityType}|${eventKey}`;
  const record: StreakActivityRecord = {
    id,
    identity,
    activityType,
    eventKey,
    dateKey: toLocalDateKey(),
    timestamp: Date.now(),
  };

  try {
    const db = await openStreakDb();
    const inserted = await new Promise<boolean>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const getReq = store.get(id);
      getReq.onsuccess = () => {
        if (getReq.result) {
          resolve(false);
          return;
        }
        const putReq = store.add(record);
        putReq.onsuccess = () => resolve(true);
        putReq.onerror = () => resolve(false);
      };
      getReq.onerror = () => reject(getReq.error);
      tx.oncomplete = () => db.close();
    });
    if (inserted) {
      for (const listener of listeners) listener(identity);
    }
    return inserted;
  } catch {
    return false;
  }
}

export async function getLearningStreakSummary(username?: string | null): Promise<LearningStreakSummary> {
  const identity = username !== undefined ? getLearningIdentity(username) : getCurrentLearningIdentity();
  const empty = buildSummary(identity, []);
  if (typeof window === "undefined") return empty;

  try {
    const db = await openStreakDb();
    const records = await new Promise<StreakActivityRecord[]>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const index = tx.objectStore(STORE_NAME).index("identity");
      const req = index.getAll(IDBKeyRange.only(identity));
      req.onsuccess = () => resolve((req.result as StreakActivityRecord[]) || []);
      req.onerror = () => reject(req.error);
      tx.oncomplete = () => db.close();
    });
    return buildSummary(identity, records);
  } catch {
    return empty;
  }
}

function buildSummary(identity: string, records: StreakActivityRecord[]): LearningStreakSummary {
  const countsByDay = new Map<string, number>();
  for (const r of records) {
    if (!r.dateKey) continue;
    countsByDay.set(r.dateKey, (countsByDay.get(r.dateKey) || 0) + 1);
  }

  const todayKey = toLocalDateKey();
  const yesterdayKey = addDaysToDateKey(todayKey, -1);
  const activeToday = (countsByDay.get(todayKey) || 0) > 0;

  let currentStreak = 0;
  let cursor = activeToday ? todayKey : (countsByDay.get(yesterdayKey) || 0) > 0 ? yesterdayKey : "";
  while (cursor && (countsByDay.get(cursor) || 0) > 0) {
    currentStreak++;
    cursor = addDaysToDateKey(cursor, -1);
  }

  const sortedDays = Array.from(countsByDay.keys()).sort();
  let longestStreak = 0;
  let run = 0;
  let prevDay = "";
  for (const day of sortedDays) {
    if (prevDay && addDaysToDateKey(prevDay, 1) === day) {
      run++;
    } else {
      run = 1;
    }
    if (run > longestStreak) longestStreak = run;
    prevDay = day;
  }

  const last7Days: StreakDaySummary[] = [];
  for (let i = -6; i <= 0; i++) {
    const dateKey = addDaysToDateKey(todayKey, i);
    const [y, m, d] = dateKey.split("-").map(Number);
    const label = new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "narrow" });
    const count = countsByDay.get(dateKey) || 0;
    last7Days.push({ dateKey, label, count, active: count > 0 });
  }

  const last35Days: StreakDaySummary[] = [];
  for (let i = -34; i <= 0; i++) {
    const dateKey = addDaysToDateKey(todayKey, i);
    const [y, m, d] = dateKey.split("-").map(Number);
    const label = new Date(y, m - 1, d).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    const count = countsByDay.get(dateKey) || 0;
    last35Days.push({ dateKey, label, count, active: count > 0 });
  }

  return {
    identity,
    currentStreak,
    longestStreak,
    activeToday,
    totalActivities: records.length,
    last7Days,
    last35Days,
  };
}
