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
  const [failedSrc, setFailedSrc] = useState<{ name: string; attempt: number }>({
    name: bot.name,
    attempt: 0,
  });

  const attempt = failedSrc.name === bot.name ? failedSrc.attempt : 0;

  if (attempt >= EXTENSIONS.length) {
    return (
      <div
        className={`${className} rounded-xl flex items-center justify-center font-black shrink-0 select-none`}
        style={{ backgroundColor: `${bot.accent}24`, color: bot.accent }}
        role="img"
        aria-label={bot.name}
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
      width={48}
      height={48}
      decoding="async"
      onError={() =>
        setFailedSrc((prev) => ({
          name: bot.name,
          attempt: (prev.name === bot.name ? prev.attempt : 0) + 1,
        }))
      }
      className={`${className} rounded-xl object-cover shrink-0`}
    />
  );
}
