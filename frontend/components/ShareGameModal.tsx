"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import type { MoveAnalysis } from "@/lib/api";
import type { AnalysisPlayer } from "@/components/AnalysisWorkspace";
import {
  buildExportPgn,
  createSharePayload,
  pickFeaturedPosition,
} from "@/lib/shareGame";
import { useChessTheme } from "@/lib/ChessThemeContext";
import { getCustomAvatar } from "@/lib/avatars";
import { Capacitor } from "@capacitor/core";
import { Share } from "@capacitor/share";
import { Directory, Filesystem } from "@capacitor/filesystem";

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read image data."));
    reader.onload = () => {
      const result = String(reader.result || "");
      const idx = result.indexOf(",");
      resolve(idx >= 0 ? result.slice(idx + 1) : result);
    };
    reader.readAsDataURL(blob);
  });
}

async function normalizeAvatarForOg(avatar?: string | null): Promise<string | null> {
  if (!avatar) return null;
  if (!avatar.startsWith("data:image/webp")) return avatar;
  // Convert legacy WebP avatars saved in localStorage to JPEG for Satori/OG compatibility.
  return new Promise((resolve) => {
    const img = new Image();
    img.onerror = () => resolve(null);
    img.onload = () => {
      try {
        const size = Math.min(160, Math.max(img.width, img.height) || 160);
        const canvas = document.createElement("canvas");
        canvas.width = size;
        canvas.height = size;
        const ctx = canvas.getContext("2d");
        if (!ctx) return resolve(null);
        ctx.drawImage(img, 0, 0, size, size);
        resolve(canvas.toDataURL("image/jpeg", 0.85));
      } catch {
        resolve(null);
      }
    };
    img.src = avatar;
  });
}

interface ShareGameModalProps {
  open: boolean;
  onClose: () => void;
  pgn: string;
  moves: MoveAnalysis[];
  fens: string[];
  white?: AnalysisPlayer;
  black?: AnalysisPlayer;
  openingName?: string;
  openingEco?: string;
  result?: string;
  precomputedShareId?: string;
}

export default function ShareGameModal({
  open,
  onClose,
  pgn,
  moves,
  fens,
  white,
  black,
  openingName,
  openingEco,
  result,
  precomputedShareId,
}: ShareGameModalProps) {
  const { boardTheme, pieceTheme } = useChessTheme();
  const [shareId, setShareId] = useState<string>(precomputedShareId || "");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [imageLoaded, setImageLoaded] = useState(false);
  const [imageError, setImageError] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const requestedRef = useRef(false);
  const cachedImageFileRef = useRef<File | null>(null);

  // Keep latest props in a ref so object reference churn in parent never re-triggers POST /api/share
  const latestDataRef = useRef({ pgn, moves, white, black, openingName, result, boardTheme, pieceTheme });
  useEffect(() => {
    latestDataRef.current = { pgn, moves, white, black, openingName, result, boardTheme, pieceTheme };
  });

  const featured = useMemo(() => pickFeaturedPosition(fens, moves), [fens, moves]);
  const exportPgn = useMemo(
    () => buildExportPgn({ pgn, white, black, openingName, openingEco, result }),
    [pgn, white, black, openingName, openingEco, result]
  );

  useEffect(() => {
    if (!open) {
      requestedRef.current = false;
      return;
    }
    if (requestedRef.current) return;
    requestedRef.current = true;

    let cancelled = false;
    setFeedback(null);
    setCreateError(null);
    setImageLoaded(false);
    setImageError(false);

    if (precomputedShareId) {
      setShareId(precomputedShareId);
      setCreating(false);
      return;
    }

    setShareId("");
    setCreating(true);
    const snap = latestDataRef.current;

    void (async () => {
      try {
        const [resolvedWhiteAvatar, resolvedBlackAvatar] = await Promise.all([
          normalizeAvatarForOg(snap.white?.avatar || getCustomAvatar(snap.white?.name)),
          normalizeAvatarForOg(snap.black?.avatar || getCustomAvatar(snap.black?.name)),
        ]);
        if (cancelled) return;

        const payload = createSharePayload({
          pgn: snap.pgn,
          moves: snap.moves,
          white: snap.white ? { ...snap.white, avatar: resolvedWhiteAvatar } : undefined,
          black: snap.black ? { ...snap.black, avatar: resolvedBlackAvatar } : undefined,
          openingName: snap.openingName,
          result: snap.result,
          boardTheme: snap.boardTheme,
          pieceTheme: snap.pieceTheme,
        });

        const res = await fetch("/api/share", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data?.id) {
          throw new Error(
            typeof data?.detail === "string"
              ? data.detail
              : "Unable to create share link right now. Please try again."
          );
        }
        if (!cancelled) setShareId(String(data.id));
      } catch (err) {
        if (!cancelled) {
          setCreateError(
            err instanceof Error ? err.message : "Unable to create share link right now."
          );
        }
      } finally {
        if (!cancelled) setCreating(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [open, precomputedShareId]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open || !shareId || !imageLoaded) {
      cachedImageFileRef.current = null;
      return;
    }
    let cancelled = false;
    const url = `/api/og/game?id=${encodeURIComponent(shareId)}`;
    const fileSlug = `${(white?.name || "white").toLowerCase().replace(/[^a-z0-9]+/g, "-")}-vs-${(black?.name || "black").toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
    fetch(url)
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (!cancelled && blob) {
          cachedImageFileRef.current = new File([blob], `chesslysis-${fileSlug}.png`, {
            type: "image/png",
          });
        }
      })
      .catch(() => {
        // Non-fatal: share falls back to link + promo text
      });
    return () => {
      cancelled = true;
    };
  }, [open, shareId, imageLoaded, white?.name, black?.name]);

  if (!open) return null;

  const sharePath = shareId ? `/share/${encodeURIComponent(shareId)}` : "";
  const shareUrl =
    typeof window !== "undefined" && sharePath
      ? `${window.location.origin}${sharePath}`
      : sharePath;
  const ogImageUrl = shareId ? `/api/og/game?id=${encodeURIComponent(shareId)}` : "";
  const promoText = featured?.isBrilliant
    ? `I found a brilliant move (${featured.san}!!) — review my game on Chesslysis!`
    : "Review my game on Chesslysis!";
  const fullShareMessage = shareUrl ? `${promoText}\n${shareUrl}` : promoText;

  const slug = `${(white?.name || "white").toLowerCase().replace(/[^a-z0-9]+/g, "-")}-vs-${(black?.name || "black").toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

  const flash = (kind: "ok" | "err", text: string) => {
    setFeedback({ kind, text });
  };

  const handleCopyLink = async () => {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(fullShareMessage);
      flash("ok", "Share message & link copied!");
    } catch {
      flash("err", "Could not copy link.");
    }
  };

  const handleCopyPgn = async () => {
    try {
      await navigator.clipboard.writeText(exportPgn);
      flash("ok", "PGN copied to clipboard!");
    } catch {
      flash("err", "Could not copy PGN.");
    }
  };

  const handleDownloadPgn = () => {
    const blob = new Blob([exportPgn], { type: "application/x-chess-pgn;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${slug}.pgn`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    flash("ok", "PGN downloaded!");
  };

  const handleDownloadImage = async () => {
    if (!ogImageUrl) return;
    setBusy("download-img");
    try {
      const res = await fetch(ogImageUrl);
      if (!res.ok) throw new Error("Failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `chesslysis-${slug}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      flash("ok", "Image downloaded!");
    } catch {
      flash("err", "Could not download image.");
    } finally {
      setBusy(null);
    }
  };

  const handleNativeShare = async () => {
    if (!shareUrl) return;
    setBusy("share");
    try {
      // Native Android APK path: use Capacitor Share + Filesystem so WhatsApp/LinkedIn/X
      // receive BOTH the PNG preview image and the promotional message + link.
      if (Capacitor.isNativePlatform()) {
        const cachedFile = cachedImageFileRef.current;
        if (cachedFile) {
          try {
            const base64Data = await blobToBase64(cachedFile);
            const saved = await Filesystem.writeFile({
              path: cachedFile.name,
              data: base64Data,
              directory: Directory.Cache,
            });
            await Share.share({
              title: "Chesslysis Game Review",
              text: fullShareMessage,
              files: [saved.uri],
              dialogTitle: "Share game review",
            });
            flash("ok", "Shared!");
            return;
          } catch (err) {
            const msg = err instanceof Error ? err.message : "";
            if (/cancel/i.test(msg)) return;
            // Fall through to link+text native share
          }
        }

        await Share.share({
          title: "Chesslysis Game Review",
          text: promoText,
          url: shareUrl,
          dialogTitle: "Share game review",
        });
        flash("ok", "Shared!");
        return;
      }

      if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
        // Use the preloaded File synchronously inside the tap gesture so mobile browsers
        // preserve transient user activation and open the native share sheet.
        const file = cachedImageFileRef.current;
        if (file && typeof navigator.canShare === "function" && navigator.canShare({ files: [file] })) {
          try {
            await navigator.share({
              files: [file],
              title: "Chesslysis Game Review",
              text: fullShareMessage,
            });
            flash("ok", "Shared!");
            return;
          } catch (err) {
            if (err instanceof DOMException && err.name === "AbortError") return;
            // Fall through to link + text share
          }
        }

        await navigator.share({
          title: "Chesslysis Game Review",
          text: promoText,
          url: shareUrl,
        });
        flash("ok", "Shared!");
        return;
      }

      // Desktop fallback: copy promo message + link
      await navigator.clipboard.writeText(fullShareMessage);
      flash("ok", "Share message & link copied!");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      const msg = err instanceof Error ? err.message : "";
      if (/cancel/i.test(msg)) return;
      try {
        await navigator.clipboard.writeText(fullShareMessage);
        flash("ok", "Share message & link copied!");
      } catch {
        flash("err", "Could not share right now.");
      }
    } finally {
      setBusy(null);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-black/75 p-3 sm:p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="dialog"
      aria-modal="true"
      aria-labelledby="share-modal-title"
    >
      <div className="w-full max-w-2xl rounded-2xl border border-[#3c3a35] bg-[#1e1d1a] p-4 sm:p-5 shadow-2xl space-y-4 max-h-[92vh] overflow-y-auto">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="share-modal-title" className="text-base sm:text-lg font-extrabold text-white">
              Share Game Review &amp; Export PGN
            </h2>
            <p className="text-xs text-[#a8a6a2] mt-0.5">
              {featured
                ? featured.isBrilliant
                  ? `Featuring brilliant move ${featured.san}!! · Link expires in 3 days`
                  : `Featuring final move ${featured.san} · Link expires in 3 days`
                : "Share links stay active for 3 days"}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close share dialog"
            className="size-9 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#2c2a26] transition-colors shrink-0"
          >
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2} aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Share card preview */}
        <div className="relative w-full aspect-[1104/624] rounded-xl overflow-hidden bg-[#262522] border border-[#383630]">
          {createError ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-4 text-center gap-2">
              <p className="text-sm font-semibold text-red-300">{createError}</p>
              <p className="text-xs text-[#a8a6a2]">You can still copy or export the PGN below.</p>
            </div>
          ) : imageError ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-4 text-center gap-2">
              <p className="text-sm font-semibold text-[#e0deda]">Preview image could not load</p>
              <p className="text-xs text-[#a8a6a2]">Your share link and PGN export still work below.</p>
            </div>
          ) : (!shareId || creating || !imageLoaded) ? (
            <div className="absolute inset-0 flex items-center justify-center text-xs text-[#a8a6a2] motion-safe:animate-pulse">
              {creating ? "Creating short share link…" : "Generating preview card…"}
            </div>
          ) : null}
          {shareId && !createError && !imageError && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={ogImageUrl}
              alt="Game review share card preview"
              onLoad={() => setImageLoaded(true)}
              onError={() => setImageError(true)}
              className={`w-full h-full object-cover transition-opacity duration-200 ${
                imageLoaded ? "opacity-100" : "opacity-0"
              }`}
            />
          )}
        </div>

        {feedback && (
          <div
            role="status"
            className={`rounded-xl px-3 py-2 text-xs font-semibold ${
              feedback.kind === "ok"
                ? "bg-[#81b64c]/15 text-[#a5ce76] border border-[#81b64c]/30"
                : "bg-red-500/15 text-red-300 border border-red-500/30"
            }`}
          >
            {feedback.text}
          </div>
        )}

        {/* Primary Share Actions */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <button
            type="button"
            disabled={!shareId || busy === "share"}
            onClick={() => void handleNativeShare()}
            className="min-h-[44px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-4 text-sm font-extrabold text-[#1d2817] transition-colors"
          >
            <svg className="size-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.4} aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
            </svg>
            {busy === "share" ? "Preparing…" : "Share Image & Link"}
          </button>

          <button
            type="button"
            disabled={!shareId}
            onClick={() => void handleCopyLink()}
            className="min-h-[44px] inline-flex items-center justify-center gap-2 rounded-xl border border-[#46433d] bg-[#2a2824] hover:bg-[#34322d] disabled:opacity-50 px-4 text-sm font-bold text-white transition-colors"
          >
            <svg className="size-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2} aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
            </svg>
            Copy Share Link
          </button>
        </div>

        {/* Download Image & Export PGN */}
        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            disabled={!shareId || busy === "download-img"}
            onClick={() => void handleDownloadImage()}
            className="min-h-[42px] rounded-xl border border-[#3c3a35] bg-[#262522] hover:bg-[#312f2a] disabled:opacity-50 px-2.5 text-xs font-bold text-[#e0deda] transition-colors"
          >
            {busy === "download-img" ? "Saving…" : "Save Image"}
          </button>
          <button
            type="button"
            onClick={() => void handleCopyPgn()}
            className="min-h-[42px] rounded-xl border border-[#3c3a35] bg-[#262522] hover:bg-[#312f2a] px-2.5 text-xs font-bold text-[#e0deda] transition-colors"
          >
            Copy PGN
          </button>
          <button
            type="button"
            onClick={handleDownloadPgn}
            className="min-h-[42px] rounded-xl border border-[#3c3a35] bg-[#262522] hover:bg-[#312f2a] px-2.5 text-xs font-bold text-[#e0deda] transition-colors"
          >
            Export .pgn
          </button>
        </div>
      </div>
    </div>
  );
}
