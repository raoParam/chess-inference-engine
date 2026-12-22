"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  clearCustomAvatar,
  getAllAvatarUrls,
  getCustomAvatar,
  resizeImageFileToDataUrl,
  setCustomAvatar,
} from "@/lib/avatars";

interface AvatarPickerModalProps {
  open: boolean;
  onClose: () => void;
  accountKey?: string | null;
}

export default function AvatarPickerModal({
  open,
  onClose,
  accountKey,
}: AvatarPickerModalProps): React.JSX.Element | null {
  const allAvatars = useMemo(() => getAllAvatarUrls(), []);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const raf = requestAnimationFrame(() => {
      setSelected(getCustomAvatar(accountKey));
      setError(null);
    });
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      cancelAnimationFrame(raf);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, accountKey, onClose]);

  if (!open) return null;

  const handleChoose = (url: string) => {
    setError(null);
    if (setCustomAvatar(accountKey, url)) {
      setSelected(url);
      onClose();
    } else {
      setError("Could not save avatar to local storage (storage may be full).");
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const dataUrl = await resizeImageFileToDataUrl(file, 160);
      if (setCustomAvatar(accountKey, dataUrl)) {
        setSelected(dataUrl);
        onClose();
      } else {
        setError("Could not save uploaded avatar (browser storage quota exceeded).");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload avatar.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleReset = () => {
    clearCustomAvatar(accountKey);
    setSelected(null);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-black/75 p-3 sm:p-4 [padding-top:calc(0.75rem+env(safe-area-inset-top))] [padding-bottom:calc(0.75rem+env(safe-area-inset-bottom))]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="avatar-picker-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] flex flex-col rounded-2xl border border-[#363430] bg-[#1e1d1a] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-[#363430] shrink-0">
          <div>
            <h2 id="avatar-picker-title" className="text-base font-bold text-white">Choose Avatar</h2>
            <p className="text-xs text-[#a8a6a2]">Pick from {allAvatars.length} avatars or upload your own image.</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close avatar picker"
            className="size-10 flex items-center justify-center rounded-xl text-[#a8a6a2] hover:text-white hover:bg-[#2c2a26] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
          >
            ✕
          </button>
        </div>

        <div className="px-4 py-3 border-b border-[#363430] flex flex-wrap items-center gap-2 shrink-0 bg-[#262522]/60">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={(e) => void handleUpload(e)}
            className="hidden"
            aria-label="Upload custom avatar image"
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="min-h-[40px] inline-flex items-center gap-2 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-4 py-2 text-xs font-extrabold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
          >
            <svg className="size-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            {uploading ? "Processing…" : "Upload from device"}
          </button>

          {selected && (
            <button
              type="button"
              onClick={handleReset}
              className="min-h-[40px] rounded-xl border border-[#484541] bg-[#1b1a17] hover:bg-[#2f2d28] px-3.5 py-2 text-xs font-semibold text-[#d1cec7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              Reset default
            </button>
          )}

          {error && (
            <p role="alert" className="w-full text-xs text-red-300 font-medium mt-1">
              {error}
            </p>
          )}
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto p-3 sm:p-4 [scrollbar-width:thin]">
          <div className="grid grid-cols-5 sm:grid-cols-6 md:grid-cols-8 gap-2" role="listbox" aria-label="Available avatars">
            {allAvatars.map((url, idx) => {
              const isSelected = selected === url;
              return (
                <button
                  key={url}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  aria-label={`Avatar ${idx + 1}`}
                  onClick={() => handleChoose(url)}
                  className={`aspect-square rounded-xl p-1 border transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                    isSelected
                      ? "border-[#81b64c] bg-[#2c3b23] ring-1 ring-[#81b64c]"
                      : "border-[#363430] bg-[#262522] hover:border-[#81b64c]/70 hover:scale-105"
                  }`}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={url}
                    alt=""
                    loading="lazy"
                    decoding="async"
                    className="size-full rounded-lg object-cover"
                  />
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
