"use client";

import React, { useEffect, useState } from "react";
import { isCapacitorNative } from "@/lib/coachVoice";

const STORAGE_KEY = "chesslysis_get_app_dismissed";
const FALLBACK_APK_URL =
  "https://github.com/raoParam/chess-inference-engine/releases/latest/download/chesslysis.apk";
const RELEASES_API =
  "https://api.github.com/repos/raoParam/chess-inference-engine/releases/latest";

interface GetAppModalProps {
  /** Defer showing while another blocking modal (e.g., quick guide) is open. */
  blocked?: boolean;
}

export default function GetAppModal({ blocked = false }: GetAppModalProps): React.JSX.Element | null {
  const [open, setOpen] = useState(false);
  const [apkUrl, setApkUrl] = useState(FALLBACK_APK_URL);
  const [releaseLabel, setReleaseLabel] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window === "undefined" || isCapacitorNative() || blocked) return;
    try {
      if (localStorage.getItem(STORAGE_KEY) === "1") return;
    } catch {
      return;
    }

    const timer = window.setTimeout(() => setOpen(true), 700);

    // Fetch latest APK asset from GitHub Releases API when available.
    const controller = new AbortController();
    void fetch(RELEASES_API, { signal: controller.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((data: { tag_name?: string; assets?: Array<{ name?: string; browser_download_url?: string }> } | null) => {
        if (!data) return;
        const asset = data.assets?.find((a) => a.name?.toLowerCase().endsWith(".apk") && a.browser_download_url);
        if (asset?.browser_download_url) setApkUrl(asset.browser_download_url);
        if (data.tag_name) setReleaseLabel(data.tag_name);
      })
      .catch(() => {
        // Silent fallback to the stable README latest APK link.
      });

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [blocked]);

  const dismiss = () => {
    try {
      localStorage.setItem(STORAGE_KEY, "1");
    } catch {
      // Ignore storage errors.
    }
    setOpen(false);
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-black/75 p-4"
      onClick={dismiss}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Get the Chesslysis Android app"
        className="w-full max-w-sm rounded-2xl border border-[#4a5a3c] bg-[#1e1d19] p-5 sm:p-6 shadow-2xl flex flex-col items-center text-center gap-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="size-16 rounded-2xl overflow-hidden bg-[#161512] border border-[#363430] p-1.5 shadow-lg">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/icon.png" alt="Chesslysis logo" className="w-full h-full object-contain rounded-xl" />
        </div>

        <div className="space-y-1.5">
          <h2 className="text-lg font-extrabold text-white tracking-tight">Get the Chesslysis App</h2>
          <p className="text-xs sm:text-sm text-[#b9b6af] leading-relaxed">
            Faster access, full-screen analysis, instant game reviews, and native Android voice coaching — free.
          </p>
          {releaseLabel && (
            <p className="text-[11px] font-mono text-[#a5ce76]">Latest release: {releaseLabel}</p>
          )}
        </div>

        <div className="w-full flex flex-col gap-2.5 pt-1">
          <a
            href={apkUrl}
            target="_blank"
            rel="noopener noreferrer"
            onClick={dismiss}
            className="w-full min-h-[48px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#81b64c] hover:bg-[#91c45c] active:scale-[0.98] px-5 py-3 text-sm font-extrabold text-[#16200f] shadow-[0_0_24px_rgba(129,182,76,0.45)] transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b7e88e]"
          >
            <svg className="size-5 shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path d="M17.6 9.48l1.84-3.18c.16-.31.04-.69-.26-.85-.29-.15-.65-.06-.83.22l-1.88 3.24a11.463 11.463 0 0 0-8.94 0L5.65 5.67c-.19-.28-.54-.37-.83-.22-.3.16-.42.54-.26.85l1.84 3.18C4.8 10.75 3.5 12.64 3.5 15h17c0-2.36-1.3-4.25-2.9-5.52zM9 13c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1zm6 0c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1z" />
            </svg>
            Download Android APK
          </a>

          <button
            type="button"
            onClick={dismiss}
            className="w-full min-h-[40px] rounded-xl text-xs font-semibold text-[#a8a6a2] hover:text-white hover:bg-[#2a2824] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
          >
            Continue on Web
          </button>
        </div>
      </div>
    </div>
  );
}
