"use client";

import React, { useEffect, useState } from "react";
import {
  FALLBACK_VOICE_PRESETS,
  getSavedCoachVoiceURI,
  isSpeechSupported,
  loadCoachVoiceOptions,
  saveCoachVoiceURI,
  speakCoachText,
  stopCoachSpeech,
  subscribeCoachVoice,
  type CoachVoiceOption,
} from "@/lib/coachVoice";

export default function CoachVoiceSettings(): React.JSX.Element {
  const [supported, setSupported] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [voices, setVoices] = useState<CoachVoiceOption[]>([]);
  const [usingFallback, setUsingFallback] = useState(false);
  const [selectedURI, setSelectedURI] = useState("");
  const [previewingURI, setPreviewingURI] = useState<string | null>(null);

  useEffect(() => {
    const ok = isSpeechSupported();
    setSupported(ok);
    if (!ok) {
      setLoaded(true);
      return;
    }

    let cancelled = false;
    const applyList = (list: CoachVoiceOption[], isFallback: boolean) => {
      if (cancelled) return;
      setVoices(list);
      setUsingFallback(isFallback);
      setLoaded(true);
      const saved = getSavedCoachVoiceURI();
      if (saved && list.some((v) => v.voiceURI === saved)) {
        setSelectedURI(saved);
      } else if (list.length > 0 && !saved) {
        setSelectedURI(list[0].voiceURI);
      }
    };

    const load = () => {
      void loadCoachVoiceOptions().then((list) => {
        if (list.length > 0) applyList(list, false);
      });
    };

    load();
    // Never hang forever on "Loading available voices…" in Android WebView / APK.
    const fallbackTimer = window.setTimeout(() => {
      if (cancelled) return;
      setVoices((cur) => {
        if (cur.length > 0) return cur;
        applyList(FALLBACK_VOICE_PRESETS, true);
        return FALLBACK_VOICE_PRESETS;
      });
    }, 2000);

    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.addEventListener("voiceschanged", load);
    }
    const unsub = subscribeCoachVoice((uri) => setSelectedURI(uri));
    return () => {
      cancelled = true;
      window.clearTimeout(fallbackTimer);
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.removeEventListener("voiceschanged", load);
      }
      unsub();
      stopCoachSpeech();
    };
  }, []);

  const handleSelect = (uri: string) => {
    setSelectedURI(uri);
    saveCoachVoiceURI(uri);
  };

  const handlePreview = (voice: CoachVoiceOption) => {
    if (previewingURI === voice.voiceURI) {
      stopCoachSpeech();
      setPreviewingURI(null);
      return;
    }
    handleSelect(voice.voiceURI);
    setPreviewingURI(voice.voiceURI);
    speakCoachText(voice.intro, {
      voiceURI: voice.voiceURI,
      onEnd: () => setPreviewingURI((cur) => (cur === voice.voiceURI ? null : cur)),
    });
  };

  if (!supported) {
    return (
      <div className="rounded-lg border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs text-[#a8a6a2]">
        Coach voice is not supported on this device/browser.
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#a8a6a2]">Coach voice</span>
        <span className="text-[11px] text-[#8f8c86]">Tap speaker to preview</span>
      </div>
      {!loaded && voices.length === 0 ? (
        <div className="rounded-lg border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs text-[#a8a6a2]">
          Loading available voices…
        </div>
      ) : (
        <>
          {usingFallback && (
            <p className="text-[11px] text-[#a8a6a2] leading-snug">
              Using device default voice accents. If audio is silent inside the APK, rebuild Android after <span className="font-mono text-[#e0deda]">npx cap sync android</span> to enable native TTS.
            </p>
          )}
          <div className="max-h-56 overflow-y-auto flex flex-col gap-1.5 pr-1">
          {voices.map((voice) => {
            const active = selectedURI === voice.voiceURI;
            const playing = previewingURI === voice.voiceURI;
            return (
              <div
                key={voice.voiceURI}
                className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 transition-colors ${
                  active
                    ? "border-[#81b64c] bg-[#263321]"
                    : "border-[#363430] bg-[#1b1a17] hover:border-[#4e4b45]"
                }`}
              >
                <button
                  type="button"
                  onClick={() => handleSelect(voice.voiceURI)}
                  aria-pressed={active}
                  className="flex-1 min-w-0 text-left focus-visible:outline-none"
                >
                  <div className="flex items-center gap-1.5 min-w-0 flex-wrap">
                    <span className={`text-xs font-bold truncate ${active ? "text-white" : "text-[#e0deda]"}`}>
                      {voice.coachName}
                    </span>
                    <span className="shrink-0 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-[#262522] text-[#a5ce76]">
                      {voice.accent}
                    </span>
                    {voice.gender !== "Neutral" && (
                      <span className="shrink-0 text-[10px] font-medium px-1.5 py-0.5 rounded bg-[#262522] text-[#b4b1a9]">
                        {voice.gender}
                      </span>
                    )}
                    {voice.quality === "neural" && (
                      <span className="shrink-0 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-[#81b64c]/20 text-[#b7e88e]">
                        HD
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] font-medium text-[#c9c6be] truncate mt-0.5">{voice.tagline}</p>
                  <p className="text-[10px] text-[#9e9b94] truncate mt-0.5">{voice.shortName}</p>
                </button>
                <button
                  type="button"
                  onClick={() => handlePreview(voice)}
                  aria-label={playing ? `Stop preview of ${voice.coachName}` : `Preview ${voice.coachName}`}
                  title={playing ? "Stop preview" : "Preview voice"}
                  className={`size-9 shrink-0 rounded-lg grid place-items-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                    playing
                      ? "bg-[#81b64c] text-[#1d2817]"
                      : "bg-[#262522] text-[#e0deda] hover:bg-[#363430]"
                  }`}
                >
                  {playing ? (
                    <svg className="size-4" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                      <rect x="6" y="6" width="12" height="12" rx="2" />
                    </svg>
                  ) : (
                    <svg className="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                      <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                      <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
                    </svg>
                  )}
                </button>
              </div>
            );
          })}
        </div>
        </>
      )}
    </div>
  );
}
