"use client";

import { useState } from "react";
import type { BotProfile } from "@/lib/bots/botConfig";

const EXTENSIONS = ["png", "webp", "jpg", "jpeg"] as const;

export default function BotAvatar({
  bot,
  className = "size-12",
}: {
  bot: BotProfile;
  className?: string;
}) {
  const [attempt, setAttempt] = useState(0);

  if (attempt >= EXTENSIONS.length) {
    return (
      <div
        className={`${className} rounded-xl flex items-center justify-center font-black text-white border border-[#484541] shrink-0 select-none`}
        style={{ backgroundColor: `${bot.accent}24`, color: bot.accent }}
        aria-hidden="true"
      >
        {bot.name.charAt(0)}
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={`/bots/${bot.name}.${EXTENSIONS[attempt]}`}
      alt={bot.name}
      onError={() => setAttempt((prev) => prev + 1)}
      className={`${className} rounded-xl object-cover border border-[#484541] bg-[#1b1a17] shrink-0`}
    />
  );
}
