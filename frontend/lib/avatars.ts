const AVATAR_PRELOAD_CACHE = new Map<string, HTMLImageElement>();

export function getFallbackAvatarUrl(seed: string): string {
  const clean = (seed || "player").trim().toLowerCase() || "player";
  return `https://api.dicebear.com/9.x/adventurer/svg?seed=${encodeURIComponent(clean)}&backgroundColor=262522,343434,484039`;
}

export function warmAvatarUrl(url: string): void {
  if (typeof window === "undefined" || !url || AVATAR_PRELOAD_CACHE.has(url)) return;
  const img = new Image();
  img.src = url;
  AVATAR_PRELOAD_CACHE.set(url, img);
}
