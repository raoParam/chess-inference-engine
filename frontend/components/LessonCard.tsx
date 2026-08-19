"use client";

import React from "react";

interface LessonCardProps {
  lesson?: string;
}

export default function LessonCard({
  lesson = "Before placing a piece aggressively, verify whether it can be captured by a lower-value piece.",
}: LessonCardProps): React.JSX.Element {
  return (
    <div className="bg-amber-950/40 border border-amber-500/30 rounded-lg p-3 text-amber-200">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-base">💡</span>
        <span className="text-xs uppercase font-bold tracking-wider text-amber-400">
          Chess Lesson
        </span>
      </div>
      <p className="text-xs leading-relaxed text-amber-100/90">{lesson}</p>
    </div>
  );
}
