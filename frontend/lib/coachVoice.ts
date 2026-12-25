"use client";

export interface CoachVoiceOption {
  voiceURI: string;
  name: string;
  shortName: string;
  coachName: string;
  tagline: string;
  lang: string;
  accent: string;
  gender: "Female" | "Male" | "Neutral";
  quality: "neural" | "standard";
  intro: string;
}

const STORAGE_KEY = "chesslysis_coach_voice";
const CHANGE_EVENT = "chesslysis-coach-voice-change";

const PIECE_WORDS: Record<string, string> = {
  K: "king",
  Q: "queen",
  R: "rook",
  B: "bishop",
  N: "knight",
};

const FEMALE_HINTS =
  /\b(female|woman|heera|neerja|priya|aditi|kavya|ananya|swara|aria|jenny|sara|emma|ava|michelle|zira|hazel|libby|sonia|natasha|samantha|karen|moira|tessa|victoria|serena|fiona|kate|susan|linda|amy|joanna|ivy|kendra|kimberly|salli|allison|google uk english female|google us english)\b/i;

const MALE_HINTS =
  /\b(male|man|rishi|ravi|prabhat|madhur|arjun|david|mark|george|daniel|ryan|thomas|guy|andrew|brian|christopher|eric|roger|steffan|james|william|oliver|harry|alex|fred|tom|google uk english male|matthew|joey|justin)\b/i;

const QUALITY_HINTS = /\b(natural|neural|online|enhanced|premium|google)\b/i;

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

interface CoachPersona {
  coachName: string;
  tagline: string;
  intro: string;
}

const PERSONAS: Record<string, CoachPersona> = {
  "Indian:Female": {
    coachName: "Coach Ananya",
    tagline: "Calm calculation & clear tactical plans",
    intro: "Welcome to the review. I'm Coach Ananya—let's break down the turning points clearly and practically.",
  },
  "Indian:Male": {
    coachName: "Coach Arjun",
    tagline: "Sharp tactical vision & forcing lines",
    intro: "Ready to review your game. I'm Coach Arjun—let's spot the critical tactics and calculate the best replies.",
  },
  "US:Female": {
    coachName: "Coach Claire",
    tagline: "Practical habits that win real games",
    intro: "I'm Coach Claire. Let's focus on simple, repeatable habits that turn tough positions into confident wins.",
  },
  "US:Male": {
    coachName: "Coach Daniel",
    tagline: "Plain-English insights, zero jargon",
    intro: "I'm Coach Daniel. Every strong engine move has a simple human idea behind it—let's uncover yours.",
  },
  "UK:Female": {
    coachName: "Coach Hannah",
    tagline: "Structured review & blunder prevention",
    intro: "Hello, I'm Coach Hannah. Together we'll turn today's mistakes into lasting instincts at the board.",
  },
  "UK:Male": {
    coachName: "Coach Oliver",
    tagline: "Classical structure & crisp technique",
    intro: "Good to have you here. I'm Coach Oliver—let's examine the structure, key squares, and endgame choices.",
  },
  "Australian:Male": {
    coachName: "Coach Liam",
    tagline: "Direct feedback on decisive moments",
    intro: "I'm Coach Liam. No fluff—let's jump straight to the moves that decided the game.",
  },
  "Australian:Female": {
    coachName: "Coach Sophie",
    tagline: "Confident attacking & defensive play",
    intro: "I'm Coach Sophie. Let's check where your initiative grew and how to defend accurately under pressure.",
  },
};

function getPersona(accent: string, gender: "Female" | "Male" | "Neutral", index: number): CoachPersona {
  const exact = PERSONAS[`${accent}:${gender}`];
  if (exact && index === 0) return exact;
  if (gender === "Female") {
    return {
      coachName: index === 0 ? "Coach Maya" : `Coach Elena`,
      tagline: "Clear, structured move-by-move coaching",
      intro: `I'm ${index === 0 ? "Coach Maya" : "Coach Elena"}. Let's walk through the key ideas and best replies in your game.`,
    };
  }
  if (gender === "Male") {
    return {
      coachName: index === 0 ? "Coach Marcus" : `Coach Victor`,
      tagline: "Engine-backed tactical & practical review",
      intro: `I'm ${index === 0 ? "Coach Marcus" : "Coach Victor"}. Let's find the hidden threats and strongest continuations.`,
    };
  }
  return {
    coachName: "Chesslysis Coach",
    tagline: "Objective, move-by-move game analysis",
    intro: "Let's review the critical moments of your game and uncover the strongest ideas.",
  };
}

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

/**
 * Convert Standard Algebraic Notation (SAN) inside coaching prose into natural
 * spoken English so TTS says "bishop to d3" instead of "B D three",
 * "knight takes h5" instead of "N X H five", "castles kingside" instead of "O dash O".
 */
export function humanizeChessNotationForSpeech(raw: string): string {
  if (!raw) return "";
  let text = raw;

  // Castling first (longest match first)
  text = text.replace(/\bO-O-O([+#])?/g, (_, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `castles queenside${end}`;
  });
  text = text.replace(/\bO-O([+#])?/g, (_, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `castles kingside${end}`;
  });

  // Promotions (e.g., a8=N, exd8=Q+)
  text = text.replace(/\b([a-h])x([a-h][18])=([QRBN])([+#])?/g, (_, from, to, promo, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `${from} takes ${to} and promotes to ${PIECE_WORDS[promo] || "queen"}${end}`;
  });
  text = text.replace(/\b([a-h][18])=([QRBN])([+#])?/g, (_, to, promo, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `${to} promotes to ${PIECE_WORDS[promo] || "queen"}${end}`;
  });

  // Piece captures (e.g., Nxh5, Qxe5+, Rxd6#, Nbd7)
  text = text.replace(/\b([KQRBN])([a-h1-8])?x([a-h][1-8])([+#])?/g, (_, piece, _dis, to, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `${PIECE_WORDS[piece]} takes ${to}${end}`;
  });

  // Pawn captures (e.g., exd4, cxd5+)
  text = text.replace(/\b([a-h])x([a-h][1-8])([+#])?/g, (_, from, to, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `${from} takes ${to}${end}`;
  });

  // Piece moves (e.g., Bd3, Qh5, Nc3, Nf6, Rad1, Rxe8+)
  text = text.replace(/\b([KQRBN])([a-h1-8])?([a-h][1-8])([+#])?/g, (_, piece, _dis, to, suffix) => {
    const end = suffix === "#" ? ", checkmate" : suffix === "+" ? ", check" : "";
    return `${PIECE_WORDS[piece]} to ${to}${end}`;
  });

  // Remaining check/mate/annotation symbols
  text = text
    .replace(/#/g, ", checkmate")
    .replace(/\+/g, ", check")
    .replace(/!!/g, ", brilliant move")
    .replace(/\?\?/g, ", blunder")
    .replace(/\?!/g, ", inaccuracy")
    .replace(/!\?/g, ", interesting move")
    .replace(/\s+/g, " ")
    .replace(/\s+([,.;:])/g, "$1")
    .trim();

  return text;
}

export function isWebSpeechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
}

function isCapacitorNative(): boolean {
  if (typeof window === "undefined") return false;
  const cap = (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor;
  return Boolean(cap?.isNativePlatform?.());
}

export function isSpeechSupported(): boolean {
  return isCapacitorNative() || isWebSpeechSupported();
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

function mapRawVoices(rawVoices: Array<{ voiceURI: string; name: string; lang: string }>): CoachVoiceOption[] {
  const english = rawVoices.filter((v) => /^en([-_]|$)/i.test(v.lang));
  const pool = english.length > 0 ? english : rawVoices;

  const seenPersona = new Map<string, number>();
  const preliminary = pool.map((v) => {
    const lang = v.lang.replace("_", "-");
    const accent = accentFromLang(lang);
    const shortName = cleanShortName(v.name) || v.name;
    const gender = guessGender(v.name);
    const quality: "neural" | "standard" = QUALITY_HINTS.test(v.name) ? "neural" : "standard";
    return { v, lang, accent, shortName, gender, quality };
  });

  // Sort neural/natural voices first inside each accent priority so the best-sounding voices appear at top.
  preliminary.sort((a, b) => {
    const pa = ACCENT_PRIORITY[a.lang] ?? 20;
    const pb = ACCENT_PRIORITY[b.lang] ?? 20;
    if (pa !== pb) return pa - pb;
    if (a.quality !== b.quality) return a.quality === "neural" ? -1 : 1;
    if (a.gender !== b.gender) return a.gender.localeCompare(b.gender);
    return a.shortName.localeCompare(b.shortName);
  });

  return preliminary.slice(0, 12).map(({ v, lang, accent, shortName, gender, quality }) => {
    const key = `${accent}:${gender}`;
    const count = seenPersona.get(key) ?? 0;
    seenPersona.set(key, count + 1);
    const persona = getPersona(accent, gender, count);
    return {
      voiceURI: v.voiceURI,
      name: v.name,
      shortName,
      coachName: persona.coachName,
      tagline: persona.tagline,
      lang,
      accent,
      gender,
      quality,
      intro: persona.intro,
    };
  });
}

export function getCoachVoiceOptions(): CoachVoiceOption[] {
  if (!isWebSpeechSupported()) return [];
  return mapRawVoices(window.speechSynthesis.getVoices());
}

export const FALLBACK_VOICE_PRESETS: CoachVoiceOption[] = [
  {
    voiceURI: "lang:en-IN:female",
    name: "Default Indian English",
    shortName: "System en-IN",
    coachName: "Coach Ananya",
    tagline: "Calm calculation & clear tactical plans",
    lang: "en-IN",
    accent: "Indian",
    gender: "Female",
    quality: "standard",
    intro: PERSONAS["Indian:Female"].intro,
  },
  {
    voiceURI: "lang:en-IN:male",
    name: "Default Indian English",
    shortName: "System en-IN",
    coachName: "Coach Arjun",
    tagline: "Sharp tactical vision & forcing lines",
    lang: "en-IN",
    accent: "Indian",
    gender: "Male",
    quality: "standard",
    intro: PERSONAS["Indian:Male"].intro,
  },
  {
    voiceURI: "lang:en-US:female",
    name: "Default US English",
    shortName: "System en-US",
    coachName: "Coach Claire",
    tagline: "Practical habits that win real games",
    lang: "en-US",
    accent: "US",
    gender: "Female",
    quality: "standard",
    intro: PERSONAS["US:Female"].intro,
  },
  {
    voiceURI: "lang:en-GB:male",
    name: "Default UK English",
    shortName: "System en-GB",
    coachName: "Coach Oliver",
    tagline: "Classical structure & crisp technique",
    lang: "en-GB",
    accent: "UK",
    gender: "Male",
    quality: "standard",
    intro: PERSONAS["UK:Male"].intro,
  },
];

export async function loadCoachVoiceOptions(): Promise<CoachVoiceOption[]> {
  if (isCapacitorNative()) {
    try {
      const { TextToSpeech } = await import("@capacitor-community/text-to-speech");
      const result = await Promise.race([
        TextToSpeech.getSupportedVoices(),
        new Promise<{ voices: [] }>((resolve) => setTimeout(() => resolve({ voices: [] }), 2500)),
      ]);
      const mapped = mapRawVoices(
        (result.voices || []).map((v) => ({
          voiceURI: v.voiceURI,
          name: v.name,
          lang: v.lang,
        }))
      );
      if (mapped.length > 0) return mapped;
    } catch {
      // Fall through to web speech / presets if native plugin is unavailable.
    }
  }
  const webVoices = getCoachVoiceOptions();
  return webVoices.length > 0 ? webVoices : [];
}

export function stopCoachSpeech(): void {
  if (isCapacitorNative()) {
    void import("@capacitor-community/text-to-speech")
      .then(({ TextToSpeech }) => TextToSpeech.stop())
      .catch(() => {});
  }
  if (isWebSpeechSupported()) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // Ignore browser speech errors.
    }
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
  if (input.lesson) parts.push(`Takeaway: ${input.lesson}`);

  return humanizeChessNotationForSpeech(parts.join(". "));
}

export function speakCoachText(
  text: string,
  options?: {
    voiceURI?: string;
    onStart?: () => void;
    onEnd?: () => void;
  }
): boolean {
  const spoken = humanizeChessNotationForSpeech(text);
  if (!spoken) return false;

  if (isCapacitorNative()) {
    const chosenURI = options?.voiceURI ?? getSavedCoachVoiceURI();
    options?.onStart?.();
    void (async () => {
      try {
        const { TextToSpeech } = await import("@capacitor-community/text-to-speech");
        await TextToSpeech.stop().catch(() => {});
        const { voices } = await TextToSpeech.getSupportedVoices().catch(() => ({ voices: [] }));
        const presetLang = chosenURI.startsWith("lang:") ? chosenURI.split(":")[1] : "";
        const idx = !presetLang && chosenURI ? voices.findIndex((v) => v.voiceURI === chosenURI) : -1;
        const lang = presetLang || (idx >= 0 ? voices[idx].lang : "en-IN");
        await TextToSpeech.speak({
          text: spoken,
          lang,
          rate: 0.96,
          pitch: 1.0,
          volume: 1.0,
          voice: idx >= 0 ? idx : undefined,
        });
      } catch {
        // Fallback to Web Speech if native bridge isn't compiled into the APK yet.
        speakWithWebSpeech(spoken, options);
        return;
      }
      options?.onEnd?.();
    })();
    return true;
  }

  return speakWithWebSpeech(spoken, options);
}

function speakWithWebSpeech(
  text: string,
  options?: {
    voiceURI?: string;
    onStart?: () => void;
    onEnd?: () => void;
  }
): boolean {
  if (!isWebSpeechSupported()) {
    options?.onEnd?.();
    return false;
  }
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const chosenURI = options?.voiceURI ?? getSavedCoachVoiceURI();
    const voices = window.speechSynthesis.getVoices();
    const presetLang = chosenURI.startsWith("lang:") ? chosenURI.split(":")[1] : "";
    const match =
      (!presetLang && chosenURI && voices.find((v) => v.voiceURI === chosenURI)) ||
      (presetLang && voices.find((v) => v.lang.replace("_", "-").toLowerCase().startsWith(presetLang.toLowerCase()))) ||
      voices.find((v) => /^en[-_]IN/i.test(v.lang) && QUALITY_HINTS.test(v.name)) ||
      voices.find((v) => /^en[-_]IN/i.test(v.lang)) ||
      voices.find((v) => /^en/i.test(v.lang) && QUALITY_HINTS.test(v.name)) ||
      voices.find((v) => /^en/i.test(v.lang));
    if (match) {
      utterance.voice = match;
      utterance.lang = match.lang;
    } else if (presetLang) {
      utterance.lang = presetLang;
    }
    utterance.rate = 0.94;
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
