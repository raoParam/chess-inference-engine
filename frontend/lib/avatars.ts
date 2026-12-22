const AVATAR_PRELOAD_CACHE = new Map<string, HTMLImageElement>();
const AVATAR_COUNT = 256;

export function getFallbackAvatarUrl(seed: string): string {
  const clean = (seed || "player").trim().toLowerCase() || "player";
  // Stable FNV-1a hash into the bundled Multiavatar SVG collection.
  let hash = 2166136261;
  for (let i = 0; i < clean.length; i++) {
    hash = Math.imul(hash ^ clean.charCodeAt(i), 16777619);
  }
  const index = String((hash >>> 0) % AVATAR_COUNT).padStart(3, "0");
  return `/avatars/avatar-${index}.svg`;
}

export function warmAvatarUrl(url: string): void {
  if (typeof window === "undefined" || !url || AVATAR_PRELOAD_CACHE.has(url)) return;
  const img = new Image();
  img.src = url;
  AVATAR_PRELOAD_CACHE.set(url, img);
}
