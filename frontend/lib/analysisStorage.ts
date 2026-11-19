"use client";

import type { GameAnalysisResponse } from "@/lib/api";
import type { AnalysisEvidence } from "@/lib/types/evidence";

export const ANALYSIS_SCHEMA_VERSION = "1.1";
export const ANALYSIS_DB_NAME = "chesslysis-analysis";

export type StoredAnalysisStatus = "analyzing" | "completed" | "failed";

export interface StoredChessAnalysis {
  id: string;
  gameUuid: string;
  pgnFingerprint: string;
  schemaVersion: string;
  config: {
    preset: "fast";
    multipv: number;
    movetimeMs: number;
    useLlm: boolean;
  };
  status: StoredAnalysisStatus;
  analysis?: GameAnalysisResponse;
  evidence?: AnalysisEvidence;
  startedAt: number;
  completedAt?: number;
  error?: string;
}

const STORE_NAME = "analyses";
const activeRuns = new Set<string>();
const listeners = new Set<(gameUuid: string, status: StoredAnalysisStatus) => void>();

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (!("indexedDB" in window)) {
      reject(new Error("IndexedDB is unavailable"));
      return;
    }
    const request = indexedDB.open(ANALYSIS_DB_NAME, 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: "id" });
        store.createIndex("gameUuid", "gameUuid", { unique: false });
        store.createIndex("gameUuidFingerprint", ["gameUuid", "pgnFingerprint"], { unique: true });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Could not open analysis storage"));
  });
}

async function runDb<T>(mode: IDBTransactionMode, operation: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, mode);
    const request = operation(transaction.objectStore(STORE_NAME));
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Analysis storage operation failed"));
    transaction.oncomplete = () => db.close();
  });
}

export async function fingerprintPgn(pgn: string): Promise<string> {
  const normalized = pgn.trim();
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const bytes = new TextEncoder().encode(normalized);
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
  }
  let hash = 2166136261;
  for (let i = 0; i < normalized.length; i++) {
    hash ^= normalized.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0).toString(16);
}

export function analysisRecordId(gameUuid: string, fingerprint: string): string {
  return `${gameUuid}:${fingerprint}`;
}

export async function getAnalysis(
  gameUuid: string,
  pgnFingerprint: string
): Promise<StoredChessAnalysis | null> {
  try {
    const db = await openDb();
    return await new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE_NAME, "readonly");
      const request = transaction.objectStore(STORE_NAME).get(analysisRecordId(gameUuid, pgnFingerprint));
      request.onsuccess = () => resolve((request.result as StoredChessAnalysis) || null);
      request.onerror = () => reject(request.error || new Error("Could not read analysis"));
      transaction.oncomplete = () => db.close();
    });
  } catch {
    return null;
  }
}

export async function putAnalysis(record: StoredChessAnalysis): Promise<boolean> {
  try {
    await runDb("readwrite", (store) => store.put(record));
    notifyStatus(record.gameUuid, record.status);
    return true;
  } catch {
    return false;
  }
}

export async function cacheMoveExplanation(
  gameUuid: string,
  pgnFingerprint: string,
  moveIndex: number,
  moveAnalysis: import("@/lib/api").MoveAnalysis
): Promise<boolean> {
  const existing = await getAnalysis(gameUuid, pgnFingerprint);
  if (!existing?.analysis) return false;
  const moves = [...existing.analysis.moves];
  if (!moves[moveIndex]) return false;
  moves[moveIndex] = {
    ...moves[moveIndex],
    ...moveAnalysis,
  };
  return putAnalysis({
    ...existing,
    analysis: {
      ...existing.analysis,
      moves,
    },
  });
}

export async function getLatestAnalysis(gameUuid: string): Promise<StoredChessAnalysis | null> {
  try {
    const db = await openDb();
    return await new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE_NAME, "readonly");
      const index = transaction.objectStore(STORE_NAME).index("gameUuid");
      const request = index.getAll(gameUuid);
      request.onsuccess = () => {
        const records = (request.result as StoredChessAnalysis[]).sort(
          (a, b) => (b.completedAt || b.startedAt) - (a.completedAt || a.startedAt)
        );
        resolve(records.find((record) =>
          record.status === "completed" || record.status === "analyzing"
        ) || records[0] || null);
      };
      request.onerror = () => reject(request.error || new Error("Could not read game analyses"));
      transaction.oncomplete = () => db.close();
    });
  } catch {
    return null;
  }
}

export function beginActiveRun(gameUuid: string, fingerprint: string): boolean {
  const key = analysisRecordId(gameUuid, fingerprint);
  if (activeRuns.has(key)) return false;
  activeRuns.add(key);
  return true;
}

export function endActiveRun(gameUuid: string, fingerprint: string): void {
  activeRuns.delete(analysisRecordId(gameUuid, fingerprint));
}

export function subscribeAnalysisStatus(
  listener: (gameUuid: string, status: StoredAnalysisStatus) => void
): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function notifyStatus(gameUuid: string, status: StoredAnalysisStatus): void {
  listeners.forEach((listener) => listener(gameUuid, status));
}
