"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import AppearanceSettings from "@/components/AppearanceSettings";
import CoachVoiceSettings from "@/components/CoachVoiceSettings";
import AvatarPickerModal from "@/components/AvatarPickerModal";
import QuickGuideModal from "@/components/QuickGuideModal";
import ProfileStatistics from "@/components/ProfileStatistics";
import LearningStreakCard from "@/components/LearningStreakCard";
import { useChessCom } from "@/lib/ChessComContext";
import { getFallbackAvatarUrl, useUserAvatar } from "@/lib/avatars";
import { updateFavourite, useFavouriteGames } from "@/lib/favouriteGames";

export default function ProfilePage(): React.JSX.Element {
  const router = useRouter();
  const { profile, username, savedAccounts, isRestoring, isSyncing, error, connect, switchAccount, removeAccount, sync } = useChessCom();
  const [input, setInput] = useState("");
  const [addAccountOpen, setAddAccountOpen] = useState(false);
  const [newAccountInput, setNewAccountInput] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [avatarPickerOpen, setAvatarPickerOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [favouriteError, setFavouriteError] = useState("");
  const activeAvatar = useUserAvatar(username || "guest");
  const [analysisMode, setAnalysisMode] = useState<"none" | "setup" | "import">("none");
  const [fenInput, setFenInput] = useState("");
  const [importInput, setImportInput] = useState("");
  const [analysisInputError, setAnalysisInputError] = useState<string | null>(null);
  const [feedbackType, setFeedbackType] = useState<"Bug report" | "Feature request" | "General feedback">("General feedback");
  const [feedbackEmail, setFeedbackEmail] = useState("");
  const [feedbackMessage, setFeedbackMessage] = useState("");
  const [feedbackStatus, setFeedbackStatus] = useState<"idle" | "error" | "sent">("idle");
  const favourites = useFavouriteGames();
  const profileName = profile?.name?.trim();

  const handleFeedbackSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = feedbackMessage.trim();
    if (!trimmed) {
      setFeedbackStatus("error");
      return;
    }
    const subject = encodeURIComponent(`[Chesslysis] ${feedbackType}`);
    const metaLines = [
      trimmed,
      "",
      "---",
      `Category: ${feedbackType}`,
      username ? `Chess.com ID: ${username}` : null,
      feedbackEmail.trim() ? `Reply-To: ${feedbackEmail.trim()}` : null,
    ].filter((line): line is string => line !== null);
    const body = encodeURIComponent(metaLines.join("\n"));
    window.location.href = `mailto:paramrao07@gmail.com?subject=${subject}&body=${body}`;
    setFeedbackStatus("sent");
  };

  const handleAddAccount = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = newAccountInput.trim();
    if (!trimmed) return;
    try {
      await connect(trimmed);
      setNewAccountInput("");
      setAddAccountOpen(false);
    } catch {}
  };

  const syncIcon = (
    <svg className={`w-4 h-4 shrink-0 ${isSyncing ? "animate-spin" : ""}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
      <path d="M21 3v5h-5" />
    </svg>
  );

  useEffect(() => {
    const id = requestAnimationFrame(() => setInput(username || ""));
    return () => cancelAnimationFrame(id);
  }, [username]);

  return (
    <NavigationShell>
      <div className="flex-1 w-full max-w-4xl mx-auto p-3 sm:p-5 lg:p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">{settingsOpen ? "Settings" : "Profile"}</h1>
            {!settingsOpen && <p className="text-xs sm:text-sm text-[#9e9b94] mt-0.5">Track your performance and customize your board.</p>}
          </div>
          <button type="button" onClick={() => setSettingsOpen(open => !open)} aria-expanded={settingsOpen} className="min-h-[44px] flex shrink-0 items-center gap-2 rounded-xl border border-[#484541] bg-[#262522] px-4 py-2 font-semibold text-sm text-[#e4ded2] hover:bg-[#363430] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
            {settingsOpen ? "← Profile" : <><span aria-hidden="true">⚙</span><span>Settings</span></>}
          </button>
        </div>

        {settingsOpen ? (
          <>
            <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6 flex flex-col gap-5">
              <div className="flex items-center justify-between gap-3 pb-4 border-b border-[#363430]">
                <div className="flex items-center gap-3 min-w-0">
                  <button
                    type="button"
                    onClick={() => setAvatarPickerOpen(true)}
                    aria-label="Change avatar"
                    title="Change avatar"
                    className="group relative size-14 shrink-0 rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                  >
                    <span className="block size-full rounded-2xl overflow-hidden bg-[#1b1a17] border border-[#484541] group-hover:border-[#81b64c] transition-colors">
                      {activeAvatar && (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={activeAvatar} alt={username ? `${username} profile avatar` : "Your Chesslysis avatar"} className="size-full object-cover" />
                      )}
                    </span>
                    <span
                      aria-hidden="true"
                      className="absolute -bottom-1 -right-1 size-6 grid place-items-center rounded-full bg-[#81b64c] text-[#1d2817] ring-2 ring-[#262522] shadow-md group-hover:bg-[#95c95f] transition-colors"
                    >
                      <svg viewBox="0 0 24 24" className="size-3.5" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 20h9" />
                        <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
                      </svg>
                    </span>
                  </button>
                  <div className="min-w-0">
                    <h2 className="text-sm font-bold text-white">Avatar</h2>
                    <p className="text-xs text-[#a8a6a2]">Choose from 256 avatars or upload your own.</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setAvatarPickerOpen(true)}
                  className="min-h-[40px] shrink-0 rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-3.5 py-2 text-xs font-extrabold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                >
                  Change Avatar
                </button>
              </div>
              <AppearanceSettings />
              <div className="pt-4 border-t border-[#363430]">
                <CoachVoiceSettings />
              </div>
            </div>
            <section className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h2 className="text-base font-bold text-white">User guide &amp; move legend</h2>
                <p className="mt-0.5 text-xs sm:text-sm text-[#b9b6af]">
                  See what Brilliant, Great, Best, Miss, and Blunder badges mean, plus quick tips.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setGuideOpen(true)}
                className="shrink-0 min-h-[42px] rounded-xl border border-[#484541] bg-[#1b1a17] hover:border-[#81b64c] hover:text-[#a5ce76] px-4 py-2 text-xs font-bold text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
              >
                Open Guide
              </button>
            </section>
            <section className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
              <h2 className="text-base font-bold text-white">Favourite games</h2>
              {favourites.length === 0 ? <p className="mt-3 text-sm text-[#b9b6af]">Save a game from its review to find it here.</p> :
                <ul className="mt-3 divide-y divide-[#403c36]">
                  {favourites.map(game => (
                    <li key={game.id} className="flex items-center gap-3 py-3">
                      <Link href={`/analyse/${encodeURIComponent(game.id)}`} className="min-w-0 flex-1 hover:text-[#d4b184]">
                        <span className="block truncate font-semibold text-sm">{game.white.username} vs {game.black.username}</span>
                        <span className="text-xs text-[#aaa69d]">{new Date(game.savedAt).toLocaleDateString()} · Open review</span>
                      </Link>
                      <button type="button" className="shrink-0 min-h-[38px] rounded-lg border border-[#484541] hover:bg-[#363430] px-3 py-2 text-xs font-semibold text-[#d1cec7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]" onClick={() => {
                        try { updateFavourite(game, false); setFavouriteError(""); }
                        catch { setFavouriteError("Could not remove favourite."); }
                      }}>Remove</button>
                    </li>
                  ))}
                </ul>}
              {favouriteError && <p role="alert" className="text-sm text-red-300">{favouriteError}</p>}
            </section>
            <section className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
              <h2 className="text-base font-bold text-white">Accounts &amp; sync</h2>
              <p className="mt-1 text-sm text-[#b9b6af]">
                {username ? `Active account: ${username}` : "Log in with one or more Chess.com IDs to switch between profiles."}
              </p>

              {savedAccounts.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Saved accounts">
                  {savedAccounts.map((acc) => {
                    const isActive = username?.toLowerCase() === acc.username.toLowerCase();
                    return (
                      <div
                        key={acc.username}
                        className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors ${
                          isActive
                            ? "border-[#81b64c] bg-[#263321] text-white"
                            : "border-[#484541] bg-[#1b1a17] text-[#d1cec7] hover:border-[#81b64c]"
                        }`}
                      >
                        <button
                          type="button"
                          disabled={isSyncing || isActive}
                          onClick={() => { void switchAccount(acc.username).catch(() => {}); }}
                          className="inline-flex items-center gap-2 disabled:cursor-default"
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={getFallbackAvatarUrl(acc.username)} alt="" className="w-5 h-5 rounded-md object-cover" />
                          <span>{acc.username}</span>
                          {isActive && <span className="h-1.5 w-1.5 rounded-full bg-[#81b64c]" aria-label="Active" />}
                        </button>
                        {savedAccounts.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removeAccount(acc.username)}
                            aria-label={`Remove ${acc.username}`}
                            title={`Remove ${acc.username}`}
                            className="ml-0.5 size-7 flex items-center justify-center rounded-md text-[#9e9b94] hover:text-red-300 hover:bg-[#2a2824]"
                          >
                            ×
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                {profile && username && (
                  <button
                    type="button"
                    onClick={() => { void sync(); }}
                    disabled={isSyncing}
                    className="min-h-[44px] inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-[#1d2817] text-sm font-bold"
                  >
                    {syncIcon}
                    {isSyncing ? "Syncing…" : "Sync games"}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setAddAccountOpen((open) => !open)}
                  className="min-h-[44px] px-4 py-2.5 rounded-xl border border-[#484541] text-[#e4ded2] hover:bg-[#363430] text-sm font-bold"
                >
                  {addAccountOpen ? "Cancel" : "Login"}
                </button>
              </div>

              {addAccountOpen && (
                <form className="mt-3 flex flex-col sm:flex-row gap-2" onSubmit={handleAddAccount}>
                  <input
                    value={newAccountInput}
                    onChange={(event) => setNewAccountInput(event.target.value)}
                    placeholder="Chess.com username"
                    aria-label="Chess.com username"
                    autoComplete="off"
                    className="flex-1 min-w-0 min-h-[44px] rounded-xl border border-[#484541] bg-[#1b1a17] px-4 py-2.5 text-sm text-white placeholder:text-[#9e9b94] outline-none focus:border-[#81b64c]"
                  />
                  <button
                    type="submit"
                    disabled={isSyncing || !newAccountInput.trim()}
                    className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-5 py-2.5 text-sm font-bold text-white"
                  >
                    {isSyncing ? "Logging in…" : "Add & Switch"}
                  </button>
                </form>
              )}

              {error && <p role="alert" className="mt-3 text-sm text-red-300">{error}</p>}
            </section>

            <section className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
              <h2 className="text-base font-bold text-white">Send Feedback</h2>
              <p className="mt-1 text-sm text-[#b9b6af]">
                Found a bug or have an idea? Send it straight to{" "}
                <a href="mailto:paramrao07@gmail.com" className="text-[#a5ce76] hover:underline font-medium">
                  paramrao07@gmail.com
                </a>.
              </p>
              <form className="mt-4 flex flex-col gap-3" onSubmit={handleFeedbackSubmit}>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <select
                    value={feedbackType}
                    onChange={(e) => setFeedbackType(e.target.value as typeof feedbackType)}
                    aria-label="Feedback category"
                    className="rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#81b64c]"
                  >
                    <option value="General feedback">General feedback</option>
                    <option value="Bug report">Bug report</option>
                    <option value="Feature request">Feature request</option>
                  </select>
                  <input
                    type="email"
                    value={feedbackEmail}
                    onChange={(e) => setFeedbackEmail(e.target.value)}
                    placeholder="Your email (optional)"
                    aria-label="Your email"
                    className="rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#81b64c]"
                  />
                </div>
                <textarea
                  value={feedbackMessage}
                  onChange={(e) => {
                    setFeedbackMessage(e.target.value);
                    if (feedbackStatus !== "idle") setFeedbackStatus("idle");
                  }}
                  rows={4}
                  placeholder="Describe your feedback, bug, or feature request…"
                  aria-label="Feedback message"
                  className="w-full rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#81b64c]"
                />
                {feedbackStatus === "error" && (
                  <p role="alert" className="text-xs text-red-300 font-semibold">Please enter a message before sending.</p>
                )}
                {feedbackStatus === "sent" && (
                  <p role="status" className="text-xs text-[#a5ce76] font-semibold">
                    Opening your email client addressed to paramrao07@gmail.com.
                  </p>
                )}
                <div className="flex justify-end">
                  <button
                    type="submit"
                    className="min-h-[44px] px-5 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-[#1d2817] text-sm font-bold"
                  >
                    Send Feedback
                  </button>
                </div>
              </form>
            </section>
          </>
        ) : <>
        {isRestoring ? (
          <div role="status" aria-label="Loading profile" className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6 flex flex-col sm:flex-row items-center gap-5 motion-safe:animate-pulse">
            <div className="w-20 h-20 rounded-2xl bg-[#1b1a17] shrink-0" />
            <div className="flex-1 w-full space-y-2.5">
              <div className="h-6 w-40 rounded bg-[#1b1a17] mx-auto sm:mx-0" />
              <div className="h-4 w-28 rounded bg-[#1b1a17] mx-auto sm:mx-0" />
              <div className="h-8 w-52 rounded-xl bg-[#1b1a17] mx-auto sm:mx-0" />
            </div>
          </div>
        ) : profile && username ? (
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
            <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5">
              <button
                type="button"
                onClick={() => setAvatarPickerOpen(true)}
                aria-label="Change avatar"
                title="Change avatar"
                className="group relative w-20 h-20 rounded-2xl shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
              >
                <span className="block w-full h-full rounded-2xl overflow-hidden bg-[#1b1a17] border border-[#363430] group-hover:border-[#81b64c] transition-colors">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={activeAvatar || getFallbackAvatarUrl(username)}
                    alt=""
                    className="w-full h-full object-cover"
                  />
                </span>
                <span
                  aria-hidden="true"
                  className="absolute -bottom-1 -right-1 size-7 grid place-items-center rounded-full bg-[#81b64c] text-[#1d2817] ring-2 ring-[#262522] shadow-md group-hover:bg-[#95c95f] transition-colors"
                >
                  <svg viewBox="0 0 24 24" className="size-3.5" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 20h9" />
                    <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
                  </svg>
                </span>
              </button>
              <div className="flex-1 min-w-0 text-center sm:text-left">
                <p className="text-xl font-bold text-white break-words">{profileName || username}</p>
                {profileName && profileName.toLowerCase() !== username.toLowerCase() && (
                  <p className="mt-1 text-sm text-[#b9b6af] break-words">{username}</p>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-center sm:justify-start gap-2">
                  {savedAccounts.map((acc) => {
                    const isActive = acc.username.toLowerCase() === username.toLowerCase();
                    return (
                      <div
                        key={acc.username}
                        className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                          isActive
                            ? "border-[#81b64c] bg-[#263321] text-white"
                            : "border-[#484541] bg-[#1b1a17] text-[#d1cec7] hover:border-[#81b64c]"
                        }`}
                      >
                        <button
                          type="button"
                          disabled={isSyncing || isActive}
                          onClick={() => { void switchAccount(acc.username).catch(() => {}); }}
                          className="inline-flex items-center gap-1.5 disabled:cursor-default"
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={getFallbackAvatarUrl(acc.username)} alt="" className="w-4 h-4 rounded object-cover" />
                          <span>{acc.username}</span>
                        </button>
                        {savedAccounts.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removeAccount(acc.username)}
                            aria-label={`Remove ${acc.username}`}
                            title={`Remove ${acc.username}`}
                            className="size-7 flex items-center justify-center rounded-md text-[#9e9b94] hover:text-red-300 hover:bg-[#2a2824]"
                          >
                            ×
                          </button>
                        )}
                      </div>
                    );
                  })}
                  <button
                    type="button"
                    onClick={() => setAddAccountOpen((open) => !open)}
                    className="min-h-[38px] rounded-xl border border-[#484541] bg-[#1b1a17] hover:border-[#81b64c] px-3 py-1.5 text-xs font-bold text-[#e4ded2] transition-colors"
                  >
                    {addAccountOpen ? "Cancel" : "+ Login"}
                  </button>
                </div>

                {addAccountOpen && (
                  <form className="mt-3 flex flex-col sm:flex-row gap-2 max-w-md mx-auto sm:mx-0" onSubmit={handleAddAccount}>
                    <input
                      value={newAccountInput}
                      onChange={(event) => setNewAccountInput(event.target.value)}
                      placeholder="Add Chess.com username"
                      aria-label="Add Chess.com username"
                      autoComplete="off"
                      className="flex-1 min-w-0 min-h-[40px] rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2 text-xs text-white placeholder:text-[#9e9b94] outline-none focus:border-[#81b64c]"
                    />
                    <button
                      type="submit"
                      disabled={isSyncing || !newAccountInput.trim()}
                      className="min-h-[40px] rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-4 py-2 text-xs font-bold text-[#1d2817]"
                    >
                      {isSyncing ? "Logging in…" : "Login"}
                    </button>
                  </form>
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-7">
            <div className="max-w-xl">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/icon.png"
                alt="Chesslysis logo"
                className="w-12 h-12 rounded-xl object-contain border border-[#363430] bg-[#1b1a17] p-1.5"
              />
              <h2 className="text-xl font-bold text-white mt-4">Connect your Chess.com profile</h2>
              <p className="text-sm text-[#a9a69f] mt-2 leading-relaxed">
                Enter a public username to view ratings, game statistics and the game library. Chesslysis is independent of Chess.com. No password is required, and connecting a profile does not verify account ownership.
              </p>

              <form
                className="mt-5 flex flex-col sm:flex-row gap-2"
                onSubmit={async (event) => {
                  event.preventDefault();
                  if (!input.trim()) return;
                  try {
                    await connect(input);
                  } catch {}
                }}
              >
                <input
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  placeholder="Chess.com username"
                  autoComplete="off"
                  className="flex-1 min-w-0 rounded-xl border border-[#484541] bg-[#1b1a17] px-4 py-3 text-sm text-white outline-none focus:border-[#81b64c]"
                />
                <button
                  type="submit"
                  disabled={isSyncing || !input.trim()}
                  className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-5 py-3 text-sm font-bold text-white"
                >
                  {isSyncing ? "Connecting…" : "Connect"}
                </button>
              </form>
              {error && (
                <div className="mt-3 rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200">
                  {error}
                </div>
              )}
            </div>
          </div>
        )}

        {profile && username && error && (
          <div className="rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200">
            {error}
          </div>
        )}

        <section className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6 flex flex-col gap-3.5" aria-label="Analysis">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-bold text-white">Analysis</h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <Link
              href="/analyse"
              className="rounded-xl border border-[#363430] bg-[#1b1a17] hover:border-[#81b64c] px-4 py-3 text-sm font-bold text-white text-center transition-colors"
            >
              Starting Position
            </Link>
            <button
              type="button"
              aria-expanded={analysisMode === "setup"}
              onClick={() => {
                setAnalysisInputError(null);
                setAnalysisMode((m) => (m === "setup" ? "none" : "setup"));
              }}
              className={`rounded-xl border px-4 py-3 text-sm font-bold transition-colors ${
                analysisMode === "setup"
                  ? "border-[#81b64c] bg-[#263321] text-white"
                  : "border-[#363430] bg-[#1b1a17] hover:border-[#81b64c] text-white"
              }`}
            >
              Setup Position (FEN)
            </button>
            <button
              type="button"
              aria-expanded={analysisMode === "import"}
              onClick={() => {
                setAnalysisInputError(null);
                setAnalysisMode((m) => (m === "import" ? "none" : "import"));
              }}
              className={`rounded-xl border px-4 py-3 text-sm font-bold transition-colors ${
                analysisMode === "import"
                  ? "border-[#81b64c] bg-[#263321] text-white"
                  : "border-[#363430] bg-[#1b1a17] hover:border-[#81b64c] text-white"
              }`}
            >
              Import PGN or FEN
            </button>
          </div>

          {analysisMode === "setup" && (
            <form
              className="flex flex-col sm:flex-row gap-2 pt-1"
              onSubmit={(e) => {
                e.preventDefault();
                const trimmed = fenInput.trim();
                try {
                  const chess = new Chess(trimmed);
                  setAnalysisInputError(null);
                  router.push(`/analyse?fen=${encodeURIComponent(chess.fen())}`);
                } catch {
                  setAnalysisInputError("Invalid FEN position. Check piece placement and turn.");
                }
              }}
            >
              <input
                value={fenInput}
                onChange={(e) => setFenInput(e.target.value)}
                placeholder="Paste FEN (e.g. rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1)"
                aria-label="Setup position FEN"
                className="flex-1 min-w-0 rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2.5 text-xs font-mono text-white outline-none focus:border-[#81b64c]"
              />
              <button
                type="submit"
                disabled={!fenInput.trim()}
                className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-4 py-2.5 text-xs font-bold text-white shrink-0"
              >
                Verify &amp; Analyze
              </button>
            </form>
          )}

          {analysisMode === "import" && (
            <form
              className="flex flex-col gap-2 pt-1"
              onSubmit={(e) => {
                e.preventDefault();
                const trimmed = importInput.trim();
                if (!trimmed) return;
                try {
                  const fenBoard = new Chess(trimmed);
                  setAnalysisInputError(null);
                  router.push(`/analyse?fen=${encodeURIComponent(fenBoard.fen())}`);
                  return;
                } catch {}
                try {
                  const pgnBoard = new Chess();
                  pgnBoard.loadPgn(trimmed);
                  if (pgnBoard.history().length === 0) throw new Error("Empty PGN");
                  const id = `pgn-${Date.now()}`;
                  sessionStorage.setItem("analysis_meta", JSON.stringify({
                    pgn: trimmed,
                    gameId: id,
                    useLlm: true,
                    userProvider: "gemini",
                    isFast: true,
                  }));
                  sessionStorage.removeItem("current_game_analysis");
                  setAnalysisInputError(null);
                  router.push(`/analyse/${id}`);
                } catch {
                  setAnalysisInputError("Could not parse valid PGN moves or FEN position.");
                }
              }}
            >
              <textarea
                value={importInput}
                onChange={(e) => setImportInput(e.target.value)}
                rows={4}
                placeholder="Paste PGN or FEN here…"
                aria-label="Import PGN or FEN"
                className="w-full rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-2.5 text-xs font-mono text-white outline-none focus:border-[#81b64c]"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={!importInput.trim()}
                  className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 px-4 py-2 text-xs font-bold text-white"
                >
                  Verify &amp; Open
                </button>
              </div>
            </form>
          )}

          {analysisInputError && (
            <p role="alert" className="text-xs text-red-300 font-semibold">
              {analysisInputError}
            </p>
          )}
        </section>

        {profile && username && <ProfileStatistics key={username} username={username} />}

        <LearningStreakCard username={username} variant="detailed" />
        </>}

        <div className="hidden md:flex justify-start">
          <Link href="/analyse" className="text-sm font-bold text-[#81b64c] hover:text-[#9bd15d]">
            Open board analysis →
          </Link>
        </div>
      </div>
      <AvatarPickerModal
        open={avatarPickerOpen}
        onClose={() => setAvatarPickerOpen(false)}
        accountKey={username || "guest"}
      />
      <QuickGuideModal open={guideOpen} onClose={() => setGuideOpen(false)} />
    </NavigationShell>
  );
}
