"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import NavigationShell from "@/components/NavigationShell";
import AppearanceSettings from "@/components/AppearanceSettings";
import ProfileStatistics from "@/components/ProfileStatistics";
import { useChessCom } from "@/lib/ChessComContext";

export default function ProfilePage(): React.JSX.Element {
  const { profile, username, isRestoring, isSyncing, error, connect, sync, disconnect } = useChessCom();
  const [input, setInput] = useState("");

  useEffect(() => {
    if (username) setInput(username);
  }, [username]);

  return (
    <NavigationShell>
      <div className="flex-1 w-full max-w-4xl mx-auto p-4 sm:p-8 flex flex-col gap-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Profile</h1>
          <p className="text-sm text-[#9e9b94] mt-1">Track your performance and customize your board.</p>
        </div>

        {isRestoring ? (
          <div className="h-44 rounded-2xl border border-[#363430] bg-[#262522] animate-pulse" />
        ) : profile && username ? (
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
            <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5">
              {profile.avatar ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={profile.avatar} alt="" className="w-20 h-20 rounded-2xl object-cover border border-[#484541]" />
              ) : (
                <div className="w-20 h-20 rounded-2xl bg-[#363430] border border-[#484541] flex items-center justify-center text-3xl font-black text-[#81b64c]">
                  {username.charAt(0).toUpperCase()}
                </div>
              )}
              <div className="flex-1 min-w-0 text-center sm:text-left">
                <p className="text-xl font-bold text-white">{profile.name || username}</p>
                {profile.title && <p className="text-xs text-[#81b64c] font-bold mt-1">{profile.title}</p>}
                <a
                  href={profile.url || `https://www.chess.com/member/${encodeURIComponent(username)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm text-[#b9b6af] hover:text-white"
                >
                  chess.com/member/{username}
                </a>
                <div className="mt-4 flex flex-wrap justify-center sm:justify-start gap-2">
                  <button
                    type="button"
                    onClick={() => { void sync(); }}
                    disabled={isSyncing}
                    className="px-4 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-white text-sm font-bold"
                  >
                    {isSyncing ? "Syncing…" : "Sync games"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      disconnect();
                    }}
                    className="px-4 py-2.5 rounded-xl border border-[#484541] text-[#d1cec7] hover:bg-[#363430] text-sm font-bold"
                  >
                    Disconnect
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-7">
            <div className="max-w-xl">
              <div className="w-12 h-12 rounded-xl bg-[#81b64c]/15 border border-[#81b64c]/30 flex items-center justify-center text-xl font-black text-[#81b64c]">
                ♞
              </div>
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

        {profile && username && <ProfileStatistics key={username} username={username} />}

        <div className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6">
          <AppearanceSettings />
        </div>

        <div className="flex justify-start">
          <Link href="/analyse" className="text-sm font-bold text-[#81b64c] hover:text-[#9bd15d]">
            Open board analysis →
          </Link>
        </div>
      </div>
    </NavigationShell>
  );
}
