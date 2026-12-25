"use client";

import React, { useEffect, useState } from "react";

const STORAGE_KEY = "chesslysis_feedback_state";
const DISMISS_COOLDOWN_MS = 7 * 24 * 60 * 60 * 1000; // 7 days
const SUBMIT_COOLDOWN_MS = 30 * 24 * 60 * 60 * 1000; // 30 days

interface FeedbackState {
  lastDismissedAt?: number;
  lastSubmittedAt?: number;
}

function readState(): FeedbackState {
  if (typeof window === "undefined") return {};
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as FeedbackState) : {};
  } catch {
    return {};
  }
}

function writeState(next: FeedbackState): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage errors.
  }
}

interface FeedbackModalProps {
  /** Trigger condition, e.g., when a game review finishes analyzing all moves. */
  trigger: boolean;
  context?: string;
}

export default function FeedbackModal({ trigger, context = "game_review" }: FeedbackModalProps): React.JSX.Element | null {
  const [open, setOpen] = useState(false);
  const [stars, setStars] = useState<number>(0);
  const [hovered, setHovered] = useState<number>(0);
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!trigger || typeof window === "undefined") return;
    const st = readState();
    const now = Date.now();
    if (st.lastSubmittedAt && now - st.lastSubmittedAt < SUBMIT_COOLDOWN_MS) return;
    if (st.lastDismissedAt && now - st.lastDismissedAt < DISMISS_COOLDOWN_MS) return;

    const timer = window.setTimeout(() => setOpen(true), 2200);
    return () => window.clearTimeout(timer);
  }, [trigger]);

  const dismiss = () => {
    const st = readState();
    if (!submitted) {
      writeState({ ...st, lastDismissedAt: Date.now() });
    }
    setOpen(false);
  };

  const submit = async (selectedStars: number, feedbackText: string) => {
    setSubmitting(true);
    setError("");
    try {
      const res = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stars: selectedStars, message: feedbackText, context }),
      });
      if (!res.ok) {
        const data = (await res.json().catch(() => ({}))) as { error?: string };
        throw new Error(data.error || "Could not submit feedback.");
      }
      writeState({ lastSubmittedAt: Date.now() });
      setSubmitted(true);
      window.setTimeout(() => setOpen(false), 1400);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit feedback.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleStarClick = (value: number) => {
    setStars(value);
    setError("");
    // High rating (4-5 stars): submit immediately without extra friction.
    if (value >= 4) {
      void submit(value, "");
    }
  };

  const handleLowRatingSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (stars < 1) return;
    if (message.trim().length < 3) {
      setError("Please share a quick note on what we can improve.");
      return;
    }
    void submit(stars, message.trim());
  };

  if (!open) return null;

  const active = hovered || stars;

  return (
    <div
      className="fixed inset-0 z-[75] flex items-center justify-center bg-black/70 p-4"
      onClick={dismiss}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Rate Chesslysis"
        className="w-full max-w-sm rounded-2xl border border-[#363430] bg-[#1e1d19] p-5 shadow-2xl flex flex-col gap-3.5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-white">
              {submitted ? "Thanks for your feedback!" : "How was your game review?"}
            </h2>
            {!submitted && (
              <p className="text-xs text-[#a8a6a2] mt-0.5">
                Tap a star to help us improve Chesslysis.
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={dismiss}
            aria-label="Close feedback"
            className="size-8 -mt-1 -mr-1 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#2a2824]"
          >
            ✕
          </button>
        </div>

        {submitted ? (
          <p className="text-sm text-[#a5ce76] font-semibold">
            Your rating ({stars} {stars === 1 ? "star" : "stars"}) has been saved.
          </p>
        ) : (
          <>
            <div className="flex items-center justify-center gap-2 py-1" role="group" aria-label="Star rating">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  disabled={submitting}
                  onMouseEnter={() => setHovered(value)}
                  onMouseLeave={() => setHovered(0)}
                  onClick={() => handleStarClick(value)}
                  aria-label={`Rate ${value} out of 5 stars`}
                  className="p-1 text-3xl leading-none transition-transform hover:scale-110 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] rounded"
                >
                  <span className={value <= active ? "text-[#f5c451]" : "text-[#4a4842]"}>★</span>
                </button>
              ))}
            </div>

            {stars >= 1 && stars <= 3 && (
              <form onSubmit={handleLowRatingSubmit} className="flex flex-col gap-2.5">
                <label className="flex flex-col gap-1.5 text-xs text-[#c9c6be]">
                  What went wrong or what can we improve?
                  <textarea
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    rows={3}
                    maxLength={1000}
                    placeholder="e.g., an explanation felt unclear, slow analysis, missing feature..."
                    className="w-full rounded-xl border border-[#484541] bg-[#161512] px-3 py-2 text-xs text-white placeholder:text-[#7f7c75] outline-none focus:border-[#81b64c]"
                  />
                </label>
                {error && <p role="alert" className="text-xs text-red-300">{error}</p>}
                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full min-h-[40px] rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-xs font-extrabold text-[#16200f] transition-colors"
                >
                  {submitting ? "Sending…" : "Send Feedback"}
                </button>
              </form>
            )}

            {stars >= 4 && error && (
              <p role="alert" className="text-xs text-red-300 text-center">{error}</p>
            )}
          </>
        )}
      </div>
    </div>
  );
}
