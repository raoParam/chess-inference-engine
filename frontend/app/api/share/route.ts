import { NextRequest, NextResponse } from "next/server";
import { randomBytes } from "node:crypto";
import {
  getSharedGamesCollection,
  isMongoConfigured,
  SHARE_TTL_SECONDS,
} from "@/lib/mongodb";
import { validateSharePayload, hydrateShareGame } from "@/lib/shareGame";

export const runtime = "nodejs";

const MAX_BODY_BYTES = 120_000;
const ID_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";

function generateShortId(length = 7): string {
  const bytes = randomBytes(length);
  let out = "";
  for (let i = 0; i < length; i++) {
    out += ID_ALPHABET[bytes[i] % ID_ALPHABET.length];
  }
  return out;
}

export async function POST(req: NextRequest) {
  if (!isMongoConfigured()) {
    return NextResponse.json(
      { detail: "Game sharing is temporarily unavailable." },
      { status: 503 }
    );
  }

  const contentLength = Number(req.headers.get("content-length") || "0");
  if (contentLength > MAX_BODY_BYTES) {
    return NextResponse.json({ detail: "Game data is too large to share." }, { status: 413 });
  }

  let body: unknown;
  try {
    const text = await req.text();
    if (text.length > MAX_BODY_BYTES) {
      return NextResponse.json({ detail: "Game data is too large to share." }, { status: 413 });
    }
    body = JSON.parse(text);
  } catch {
    return NextResponse.json({ detail: "Invalid game data." }, { status: 400 });
  }

  const payload = validateSharePayload(body);
  if (!payload || !hydrateShareGame(payload)) {
    return NextResponse.json({ detail: "Invalid chess game data." }, { status: 400 });
  }

  try {
    const collection = await getSharedGamesCollection();
    const now = new Date();
    const expiresAt = new Date(now.getTime() + SHARE_TTL_SECONDS * 1000);

    // Retry once on the astronomically rare short-ID collision
    let id = generateShortId(7);
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        await collection.insertOne({
          _id: id,
          payload,
          createdAt: now,
          expiresAt,
        });
        return NextResponse.json({
          id,
          path: `/share/${id}`,
          expiresAt: expiresAt.toISOString(),
        });
      } catch (err: unknown) {
        const code = (err as { code?: number })?.code;
        if (code === 11000 && attempt < 2) {
          id = generateShortId(7);
          continue;
        }
        throw err;
      }
    }

    return NextResponse.json({ detail: "Could not create share link." }, { status: 500 });
  } catch (err) {
    if (process.env.NODE_ENV === "development") {
      console.error("[POST /api/share]", err);
    }
    return NextResponse.json(
      { detail: "Could not create share link right now. Please try again." },
      { status: 500 }
    );
  }
}
