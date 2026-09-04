"use client";

import React from "react";

interface LessonCardProps {
  lesson?: string;
}

export default function LessonCard({
  lesson = "Before placing a piece aggressively, verify whether it can be captured by a lower-value piece.",
}: LessonCardProps): React.JSX.Element {
  return (
    <div className="bg-[#2d261e] border border-[#5e4b2d] rounded-lg p-3 text-[#e3c078] shadow-sm">
      <div className="flex items-center gap-2 mb-1.5">
        <span className="text-base">💡</span>
        <span className="text-xs uppercase font-extrabold tracking-wider text-[#e3c078]">
          Key Chess Takeaway
        </span>
      </div>
      <p className="text-xs leading-relaxed text-[#ede7d8] font-medium">{lesson}</p>
    </div>
  );
}
