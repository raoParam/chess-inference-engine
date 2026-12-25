"use client";

export interface CoachVoiceOption {
  voiceURI: string;
  name: string;
  shortName: string;
  lang: string;
  accent: string;
  gender: "Female" | "Male" | "Neutral";
  intro: string;
}

const STORAGE_KEY = "chesslysis_coach_voice";
const CHANGE_EVENT = "chesslysis-coach-voice-change";

const FEMALE_HINTS =
  /\b(female|woman|heera|neerja|priya|aditi|kavya|ananya|swara|aria|jenny|sara|emma|ava|michelle|zira|hazel|libby|sonia|natasha|samantha|karen|moira|tessa|victoria|serena|fiona|kate|susan|linda|amy|joanna|ivy|kendra|kimberly|salli|allison|google uk english female|google us english)\b/i;

const MALE_HINTS =
  /\b(male|man|rishi|ravi|prabhat|madhur|arjun|david|mark|george|daniel|ryan|thomas|guy|andrew|brian|christopher|eric|eric|roger|steffan|james|william|oliver|harry|alex|fred|tom|google uk english male|matthew|joey|justin)\b/i;

const ACCENT_PRIORITY: Record<string, number> = {
  "en-IN": 0,
  "en-US": 1,
  "en-GB": 2,
  "en-AU": 3,
  "en-CA": 4,
  "en-IE": 5,
  "en-NZ": 6,
  "en-ZA": 7,
};

function accentFromLang(lang: string): string {
  const normalized = lang.replace("_", "-");
  if (/^en-IN/i.test(normalized)) return "Indian";
  if (/^en-US/i.test(normalized)) return "US";
  if (/^en-GB/i.test(normalized)) return "UK";
  if (/^en-AU/i.test(normalized)) return "Australian";
  if (/^en-CA/i.test(normalized)) return "Canadian";
  if (/^en-IE/i.test(normalized)) return "Irish";
  if (/^en-NZ/i.test(normalized)) return "New Zealand";
  if (/^en-ZA/i.test(normalized)) return "South African";
  return "English";
}

function guessGender(name: string): "Female" | "Male" | "Neutral" {
  if (FEMALE_HINTS.test(name)) return "Female";
  if (MALE_HINTS.test(name)) return "Male";
  return "Neutral";
}

function cleanShortName(raw: string): string {
  return raw
    .replace(/^Microsoft\s+/i, "")
    .replace(/^Google\s+/i, "")
    .replace(/\s+Online\s+\(Natural\)/i, "")
    .replace(/\s*-\s*English\s*\([^)]+\)/i, "")
    .replace(/\s*\(English[^)]*\)/i, "")
    .replace(/\s+Desktop/i, "")
    .trim();
}

function buildIntro(shortName: string, accent: string): string {
  const label = accent === "English" ? "" : `${accent} `;
  return `Hi! I'm ${shortName}, your ${label}chess coach. Let's find the strongest moves together.`;
}

export function isSpeechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
}

export function getSavedCoachVoiceURI(): string {
  if (typeof window === "undefined") return "";
  try {
    return localStorage.getItem(STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function saveCoachVoiceURI(voiceURI: string): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(STORAGE_KEY, voiceURI);
    window.dispatchEvent(new CustomEvent(CHANGE_EVENT, { detail: voiceURI }));
  } catch {
    // Ignore storage errors (private mode, quota).
  }
}

export function subscribeCoachVoice(cb: (voiceURI: string) => void): () => void {
  if (typeof window === "undefined") return () => {};
  const onLocal = (e: Event) => cb(String((e as CustomEvent).detail || ""));
  const onStorage = (e: StorageEvent) => {
    if (e.key === STORAGE_KEY) cb(e.newValue || "");
  };
  window.addEventListener(CHANGE_EVENT, onLocal);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, onLocal);
    window.removeEventListener("storage", onStorage);
  };
}

export function getCoachVoiceOptions(): CoachVoiceOption[] {
  if (!isSpeechSupported()) return [];
  const rawVoices = window.speechSynthesis.getVoices();
  const english = rawVoices.filter((v) => /^en([-_]|$)/i.test(v.lang));
  const pool = english.length > 0 ? english : rawVoices;

  const options = pool.map((v): CoachVoiceOption => {
    const lang = v.lang.replace("_", "-");
    const accent = accentFromLang(lang);
    const shortName = cleanShortName(v.name) || v.name;
    return {
      voiceURI: v.voiceURI,
      name: v.name,
      shortName,
      lang,
      accent,
      gender: guessGender(v.name),
      intro: buildIntro(shortName, accent),
    };
  });

  // Sort by diverse accent priority (Indian -> US -> UK -> Australian...), then gender, then name.
  options.sort((a, b) => {
    const pa = ACCENT_PRIORITY[a.lang] ?? 20;
    const pb = ACCENT_PRIORITY[b.lang] ?? 20;
    if (pa !== pb) return pa - pb;
    if (a.gender !== b.gender) return a.gender.localeCompare(b.gender);
    return a.shortName.localeCompare(b.shortName);
  });

  return options.slice(0, 12);
}

export function stopCoachSpeech(): void {
  if (!isSpeechSupported()) return;
  try {
    window.speechSynthesis.cancel();
  } catch {
    // Ignore browser speech errors.
  }
}

export function buildCoachSpeechText(input: {
  headline?: string;
  explanation?: string;
  lesson?: string;
}): string {
  const parts: string[] = [];
  if (
    input.headline &&
    (!input.explanation || !input.explanation.toLowerCase().includes(input.headline.toLowerCase()))
  ) {
    parts.push(input.headline);
  }
  if (input.explanation) parts.push(input.explanation);
  if (input.lesson) parts.push(`Lesson: ${input.lesson}`);

  return parts
    .join(". ")
    .replace(/#/g, " checkmate")
    .replace(/\+/g, " check")
    .replace(/!/g, "")
    .replace(/\?/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function speakCoachText(
  text: string,
  options?: {
    voiceURI?: string;
    onStart?: () => void;
    onEnd?: () => void;
  }
): boolean {
  if (!isSpeechSupported() || !text.trim()) return false;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const chosenURI = options?.voiceURI ?? getSavedCoachVoiceURI();
    const voices = window.speechSynthesis.getVoices();
    const match =
      (chosenURI && voices.find((v) => v.voiceURI === chosenURI)) ||
      voices.find((v) => /^en[-_]IN/i.test(v.lang)) ||
      voices.find((v) => /^en[-_]US/i.test(v.lang)) ||
      voices.find((v) => /^en/i.test(v.lang));
    if (match) {
      utterance.voice = match;
      utterance.lang = match.lang;
    }
    utterance.rate = 0.98;
    utterance.pitch = 1.0;
    utterance.onstart = () => options?.onStart?.();
    utterance.onend = () => options?.onEnd?.();
    utterance.onerror = () => options?.onEnd?.();
    window.speechSynthesis.speak(utterance);
    return true;
  } catch {
    options?.onEnd?.();
    return false;
  }
}
