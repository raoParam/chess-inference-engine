"use client";

import { useEffect, useState } from "react";

const AVATAR_PRELOAD_CACHE = new Map<string, HTMLImageElement>();
export const AVATAR_COUNT = 256;
const CUSTOM_AVATAR_STORAGE_PREFIX = "chesslysis_custom_avatar_v1:";
const AVATAR_UPDATE_EVENT = "chesslysis:avatar-updated";

export function getAllAvatarUrls(): string[] {
  return Array.from({ length: AVATAR_COUNT }, (_, i) => `/avatars/avatar-${String(i).padStart(3, "0")}.svg`);
}

function getStorageKey(seed?: string | null): string {
  const clean = (seed || "guest").trim().toLowerCase() || "guest";
  return `${CUSTOM_AVATAR_STORAGE_PREFIX}${clean}`;
}

export function getCustomAvatar(seed?: string | null): string | null {
  if (typeof window === "undefined") return null;
  try {
    const val = localStorage.getItem(getStorageKey(seed));
    if (!val) return null;
    if (val.startsWith("/avatars/") || val.startsWith("data:image/")) return val;
    return null;
  } catch {
    return null;
  }
}

export function setCustomAvatar(seed: string | null | undefined, avatarUrl: string): boolean {
  if (typeof window === "undefined") return false;
  try {
    localStorage.setItem(getStorageKey(seed), avatarUrl);
    window.dispatchEvent(new CustomEvent(AVATAR_UPDATE_EVENT, { detail: { seed: seed || "guest", avatarUrl } }));
    return true;
  } catch {
    return false;
  }
}

export function clearCustomAvatar(seed?: string | null): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.removeItem(getStorageKey(seed));
    window.dispatchEvent(new CustomEvent(AVATAR_UPDATE_EVENT, { detail: { seed: seed || "guest", avatarUrl: null } }));
  } catch {}
}

export function subscribeAvatarUpdates(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const handler = () => callback();
  window.addEventListener(AVATAR_UPDATE_EVENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener(AVATAR_UPDATE_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

export function getFallbackAvatarUrl(seed: string): string {
  const custom = getCustomAvatar(seed);
  if (custom) return custom;
  const clean = (seed || "player").trim().toLowerCase() || "player";
  // Stable FNV-1a hash into the bundled Multiavatar SVG collection.
  let hash = 2166136261;
  for (let i = 0; i < clean.length; i++) {
    hash = Math.imul(hash ^ clean.charCodeAt(i), 16777619);
  }
  const index = String((hash >>> 0) % AVATAR_COUNT).padStart(3, "0");
  return `/avatars/avatar-${index}.svg`;
}

export function useUserAvatar(seed?: string | null): string | null {
  const [custom, setCustom] = useState<string | null>(null);

  useEffect(() => {
    const sync = () => setCustom(getCustomAvatar(seed));
    const raf = requestAnimationFrame(sync);
    const unsub = subscribeAvatarUpdates(sync);
    return () => {
      cancelAnimationFrame(raf);
      unsub();
    };
  }, [seed]);

  if (custom) return custom;
  if (!seed) return null;
  const clean = seed.trim().toLowerCase() || "player";
  let hash = 2166136261;
  for (let i = 0; i < clean.length; i++) {
    hash = Math.imul(hash ^ clean.charCodeAt(i), 16777619);
  }
  const index = String((hash >>> 0) % AVATAR_COUNT).padStart(3, "0");
  return `/avatars/avatar-${index}.svg`;
}

export function warmAvatarUrl(url: string): void {
  if (typeof window === "undefined" || !url || AVATAR_PRELOAD_CACHE.has(url)) return;
  if (url.startsWith("data:")) return;
  const img = new Image();
  img.src = url;
  AVATAR_PRELOAD_CACHE.set(url, img);
}

export async function resizeImageFileToDataUrl(file: File, maxSize = 160): Promise<string> {
  if (!file.type.startsWith("image/")) {
    throw new Error("Please select an image file (PNG, JPG, WebP, or GIF).");
  }
  if (file.size > 10 * 1024 * 1024) {
    throw new Error("Image is too large (max 10 MB).");
  }

  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read image file."));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("Could not decode image file."));
      img.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = maxSize;
        canvas.height = maxSize;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          reject(new Error("Image processing is unavailable in this browser."));
          return;
        }
        // Center-crop to square so avatars never stretch
        const side = Math.min(img.width, img.height);
        const sx = (img.width - side) / 2;
        const sy = (img.height - side) / 2;
        ctx.drawImage(img, sx, sy, side, side, 0, 0, maxSize, maxSize);
        const webp = canvas.toDataURL("image/webp", 0.85);
        resolve(webp.startsWith("data:image/webp") ? webp : canvas.toDataURL("image/jpeg", 0.85));
      };
      img.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  });
}
