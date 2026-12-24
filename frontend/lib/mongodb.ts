import { MongoClient, type Collection, type Db } from "mongodb";
import type { CompactSharePayload } from "@/lib/shareGame";

export interface SharedGameDocument {
  /** Short URL-safe ID (7 chars), stored as MongoDB _id for O(1) lookup */
  _id: string;
  payload: CompactSharePayload;
  createdAt: Date;
  /** Native MongoDB TTL index deletes the document automatically after this timestamp */
  expiresAt: Date;
}

export const SHARE_TTL_SECONDS = 3 * 24 * 60 * 60; // 3 days

const globalForMongo = globalThis as unknown as {
  __chesslysisMongoClientPromise?: Promise<MongoClient>;
  __chesslysisShareIndexReady?: Promise<void>;
};

function getMongoUri(): string {
  const uri = process.env.MONGODB_URI?.trim();
  if (!uri) {
    throw new Error("Share storage is not configured.");
  }
  return uri;
}

function getDbName(): string {
  return process.env.MONGODB_DB?.trim() || "chesslysis";
}

async function getClient(): Promise<MongoClient> {
  if (!globalForMongo.__chesslysisMongoClientPromise) {
    const client = new MongoClient(getMongoUri(), {
      maxPoolSize: 5,
      serverSelectionTimeoutMS: 5000,
    });
    globalForMongo.__chesslysisMongoClientPromise = client.connect().catch((err) => {
      globalForMongo.__chesslysisMongoClientPromise = undefined;
      throw err;
    });
  }
  return globalForMongo.__chesslysisMongoClientPromise;
}

export async function getDb(): Promise<Db> {
  const client = await getClient();
  return client.db(getDbName());
}

export async function getSharedGamesCollection(): Promise<Collection<SharedGameDocument>> {
  const db = await getDb();
  const collection = db.collection<SharedGameDocument>("shared_games");

  // Ensure TTL index once per process so MongoDB automatically removes expired shares after 3 days.
  if (!globalForMongo.__chesslysisShareIndexReady) {
    globalForMongo.__chesslysisShareIndexReady = collection
      .createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0, name: "ttl_expiresAt" })
      .then(() => undefined)
      .catch((err) => {
        globalForMongo.__chesslysisShareIndexReady = undefined;
        if (process.env.NODE_ENV === "development") {
          console.error("[MongoDB] Failed to ensure TTL index:", err);
        }
      });
  }
  await globalForMongo.__chesslysisShareIndexReady;

  return collection;
}

export function isMongoConfigured(): boolean {
  return Boolean(process.env.MONGODB_URI?.trim());
}
