import { NextRequest, NextResponse } from "next/server";
import { getDb, isMongoConfigured } from "@/lib/mongodb";

interface FeedbackDocument {
  stars: number;
  message: string;
  context: string;
  createdAt: Date;
  userAgent: string;
}

export async function POST(req: NextRequest) {
  let body: { stars?: unknown; message?: unknown; context?: unknown };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  const stars = Number(body.stars);
  if (!Number.isInteger(stars) || stars < 1 || stars > 5) {
    return NextResponse.json({ error: "Rating must be an integer between 1 and 5." }, { status: 400 });
  }

  const message = typeof body.message === "string" ? body.message.trim().slice(0, 1000) : "";
  if (stars <= 3 && message.length < 3) {
    return NextResponse.json({ error: "Please tell us briefly what we can improve." }, { status: 400 });
  }

  const context = typeof body.context === "string" ? body.context.trim().slice(0, 64) : "game_review";

  if (!isMongoConfigured()) {
    return NextResponse.json({ error: "Feedback storage is not configured." }, { status: 503 });
  }

  try {
    const db = await getDb();
    const doc: FeedbackDocument = {
      stars,
      message,
      context,
      createdAt: new Date(),
      userAgent: (req.headers.get("user-agent") || "").slice(0, 240),
    };
    const result = await db.collection<FeedbackDocument>("feedback").insertOne(doc);
    return NextResponse.json({ ok: true, id: String(result.insertedId) }, { status: 201 });
  } catch (err) {
    if (process.env.NODE_ENV === "development") {
      console.error("[POST /api/feedback]", err);
    }
    return NextResponse.json({ error: "Could not save feedback right now." }, { status: 500 });
  }
}
