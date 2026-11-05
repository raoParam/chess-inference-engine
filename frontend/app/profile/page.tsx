"use client";

import React from "react";
import Link from "next/link";
import NavigationShell from "@/components/NavigationShell";

export default function ProfilePage(): React.JSX.Element {
  return (
    <NavigationShell>
      <div className="flex-1 p-4 sm:p-8 max-w-4xl mx-auto w-full flex flex-col gap-6">
        {/* Header */}
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">Profile</h1>
          <p className="text-sm text-[#9e9b94] mt-1">Manage your account and personalized chess stats.</p>
        </div>

        {/* User Card */}
        <div className="bg-[#262522] border border-[#363430] rounded-2xl p-5 sm:p-6 shadow-xl flex flex-col sm:flex-row items-center sm:items-start gap-5">
          <div className="w-18 h-18 sm:w-20 sm:h-20 rounded-2xl bg-gradient-to-tr from-[#363430] to-[#484541] border border-[#484541] flex items-center justify-center text-3xl font-black text-[#81b64c] shadow-inner">
            ♟
          </div>
          <div className="flex-1 text-center sm:text-left min-w-0">
            <div className="flex flex-col sm:flex-row sm:items-center gap-2">
              <h2 className="text-xl font-bold text-white">Guest Player</h2>
              <span className="inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#81b64c]/20 text-[#81b64c] border border-[#81b64c]/40 self-center sm:self-auto">
                Local Analysis Mode
              </span>
            </div>
            <p className="text-xs text-[#9e9b94] mt-1">
              Currently running in private browser mode. All Stockfish computations occur locally on your machine.
            </p>
            <div className="flex flex-wrap justify-center sm:justify-start gap-4 mt-4 pt-4 border-t border-[#363430]/70 text-xs text-[#c3c0b9]">
              <div>
                <span className="text-[#81b64c] font-bold">Engine:</span> Stockfish 19 Lite WASM
              </div>
              <div>
                <span className="text-[#81b64c] font-bold">Privacy:</span> 100% Client-Side
              </div>
              <div>
                <span className="text-[#81b64c] font-bold">AI Coach:</span> Claude / Gemini
              </div>
            </div>
          </div>
        </div>

        {/* Coming Soon Notice Card */}
        <div className="bg-gradient-to-br from-[#262522] to-[#1c1b18] border border-[#363430] rounded-2xl p-6 sm:p-8 shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 transform translate-x-4 -translate-y-4 w-36 h-36 bg-[#81b64c]/10 rounded-full blur-2xl pointer-events-none" />

          <div className="flex items-center gap-2.5">
            <span className="px-3 py-1 rounded-full text-xs font-black uppercase tracking-wider bg-[#81b64c] text-white shadow-md">
              Coming Soon
            </span>
            <span className="text-xs text-[#9e9b94]">Roadmap Phase 12</span>
          </div>

          <h3 className="text-xl sm:text-2xl font-black text-white mt-4">
            Personalized Player Analytics & Cloud Library
          </h3>
          <p className="text-sm text-[#9e9b94] mt-2 max-w-2xl leading-relaxed">
            We are building a rich coaching dashboard to track your rating progression, identify recurring tactical blunders, and master your opening repertoire across every analyzed game.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 mt-6">
            <div className="p-4 rounded-xl bg-[#1b1a17]/90 border border-[#363430] flex items-start gap-3">
              <span className="text-xl">📈</span>
              <div>
                <p className="text-sm font-bold text-white">Performance & Elo Tracking</p>
                <p className="text-xs text-[#9e9b94] mt-0.5">
                  Automated estimated rating curves and move accuracy percentages over time.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#1b1a17]/90 border border-[#363430] flex items-start gap-3">
              <span className="text-xl">🎯</span>
              <div>
                <p className="text-sm font-bold text-white">Tactical Weakness Diagnostics</p>
                <p className="text-xs text-[#9e9b94] mt-0.5">
                  Identify patterns like hanging pieces, missed pins, and early queen attacks.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#1b1a17]/90 border border-[#363430] flex items-start gap-3">
              <span className="text-xl">📖</span>
              <div>
                <p className="text-sm font-bold text-white">Opening Repertoire Training</p>
                <p className="text-xs text-[#9e9b94] mt-0.5">
                  Compare your opening choices with grandmaster lines and master theory.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#1b1a17]/90 border border-[#363430] flex items-start gap-3">
              <span className="text-xl">☁️</span>
              <div>
                <p className="text-sm font-bold text-white">Cloud Game Sync & Archive</p>
                <p className="text-xs text-[#9e9b94] mt-0.5">
                  Save and tag your favorite reviews to replay them anytime from any device.
                </p>
              </div>
            </div>
          </div>

          <div className="mt-6 pt-5 border-t border-[#363430]/70 flex justify-center sm:justify-start">
            <Link
              href="/analysis"
              className="px-5 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#90c558] text-white font-bold text-sm transition-all shadow-lg shadow-[#81b64c]/20"
            >
              Start Free Board Analysis →
            </Link>
          </div>
        </div>
      </div>
    </NavigationShell>
  );
}
