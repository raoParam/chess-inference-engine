"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { SVG_PIECES } from "@/lib/pieces/ChessPieceSvg";
import { useAnalysisFocus } from "@/components/NavigationShell";
import { useUserAvatar, warmAvatarUrl } from "@/lib/avatars";

export interface AnalysisPlayer {
  name: string;
  rating?: string | number | null;
  clock?: string;
  avatar?: string | null;
}

export function AnalysisHeader({
  onSettings,
  onFlipBoard,
  onShare,
  title = "Analysis",
  showControls = true,
}: {
  onSettings?: () => void;
  onFlipBoard?: () => void;
  onShare?: () => void;
  title?: string;
  showControls?: boolean;
}) {
  const { focused, toggleFocus } = useAnalysisFocus();
  const controlClass = "size-11 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors";
  return (
    <header className="analysis-header">
      <Link href="/" aria-label="Back to home" title="Back to home" className={controlClass}>
        <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
        </svg>
      </Link>
      <h1 className="text-center text-base sm:text-lg font-bold text-white truncate">{title}</h1>
      {showControls ? <div className="flex items-center gap-0.5">
        {onShare && (
          <button type="button" onClick={onShare} title="Share & export PGN" aria-label="Share game review" className={controlClass}>
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
            </svg>
          </button>
        )}
        {onFlipBoard && (
          <button type="button" onClick={onFlipBoard} title="Flip board" aria-label="Flip board" className={controlClass}>
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
            </svg>
          </button>
        )}
        <button type="button" onClick={toggleFocus} title={focused ? "Exit full screen" : "Full screen"} aria-label={focused ? "Exit full screen" : "Full screen"} className={controlClass}>
          <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4h4M20 8V4h-4M4 16v4h4M20 16v4h-4" />
          </svg>
        </button>
        {onSettings && (
          <button type="button" onClick={onSettings} title="Analysis settings" aria-label="Analysis settings" className={controlClass}>
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </button>
        )}
      </div> : <div />}
    </header>
  );
}

export function PlayerAvatar({ color, player }: { color: "white" | "black"; player?: AnalysisPlayer }) {
  const King = SVG_PIECES[color === "white" ? "wk" : "bk"];
  const [failedUrl, setFailedUrl] = useState<string>();
  const userAvatar = useUserAvatar(player?.name || color);
  const localAvatar =
    player?.avatar && (/^\/(avatars|bots)\//.test(player.avatar) || player.avatar.startsWith("data:image/"))
      ? player.avatar
      : undefined;
  const src = localAvatar && failedUrl !== localAvatar ? localAvatar : (userAvatar || "");

  useEffect(() => {
    if (src) warmAvatarUrl(src);
  }, [src]);

  if (!src || failedUrl === src) {
    return <King size={32} />;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt="" onError={() => setFailedUrl(src)} className="size-full object-cover rounded-md" />
  );
}

export function AnalysisPlayerRow({ color, player }: { color: "white" | "black"; player?: AnalysisPlayer }) {
  return (
    <div className="analysis-player">
      <div className="flex items-center min-w-0 gap-2.5">
        <div className="size-9 rounded-md bg-[#343434] flex items-center justify-center shrink-0">
          <PlayerAvatar color={color} player={player} />
        </div>
        <span className="truncate text-sm font-semibold text-[#eee]">{player?.name || (color === "white" ? "White" : "Black")}</span>
        {player?.rating && <span className="text-xs text-[#b3b3b3] tabular-nums shrink-0">{player.rating}</span>}
      </div>
      {player?.clock && <span className="analysis-clock" aria-label={`${color} clock ${player.clock}`}>{player.clock}</span>}
    </div>
  );
}

export function MoveNavigation({ onPrev, onNext, canPrev, canNext }: {
  onPrev: () => void; onNext: () => void; canPrev: boolean; canNext: boolean;
}) {
  return (
    <div className="analysis-move-navigation" aria-label="Move navigation">
      <button type="button" disabled={!canPrev} onClick={onPrev} aria-label="Previous move" className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M15 18l-6-6 6-6" />
        </svg>
      </button>
      <button type="button" disabled={!canNext} onClick={onNext} aria-label="Next move" className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M9 18l6-6-6-6" />
        </svg>
      </button>
    </div>
  );
}

export function AnalysisWorkspace({ board, tools, coach, report, review, evalPlacement = "auto", opening }: {
  board: ReactNode;
  tools: ReactNode;
  coach?: ReactNode;
  report?: ReactNode;
  review?: { started: boolean; onChange: (started: boolean) => void };
  evalPlacement?: "auto" | "top" | "side";
  opening?: { name?: string; eco?: string };
}) {
  const { focused, toggleFocus } = useAnalysisFocus();
  const toolsRef = useRef<HTMLElement>(null);
  const started = review?.started;
  const onReviewChange = review?.onChange;
  const [hasStarted, setHasStarted] = useState(Boolean(started));
  const overview = Boolean(review && !started && !focused);
  useEffect(() => {
    if (focused && started === false) onReviewChange?.(true);
  }, [focused, started, onReviewChange]);

  const changeReview = (value: boolean) => {
    setHasStarted(true);
    if (!value && focused) toggleFocus();
    onReviewChange?.(value);
    toolsRef.current?.scrollTo({ top: 0 });
    window.scrollTo({ top: 0, behavior: "instant" });
  };
  return (
    <div className="analysis-workspace" data-review={review ? (overview ? "overview" : "analysis") : "free"} data-eval-placement={evalPlacement}>
      {focused && (
        <button type="button" onClick={toggleFocus} aria-label="Exit full screen" title="Exit full screen"
          className="analysis-focus-close size-11 grid place-items-center rounded-xl border border-[#393939] bg-[#1d1d1d] text-[#ddd] hover:text-white hover:bg-[#303030] shadow-lg">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" d="m6 6 12 12M18 6 6 18" />
            </svg>
        </button>
      )}
      <section className="analysis-board-column">
        {board}
      </section>
      <section className="analysis-tools-column" ref={toolsRef}>
        {overview ? (
          <div className="analysis-report-section">
            {report}
            <button type="button" className="review-start-button" onClick={() => changeReview(true)}>
              {hasStarted ? "Resume analysis" : "Start analysis"}
            </button>
          </div>
        ) : (
          <>
            {review && <button type="button" className="review-overview-link" onClick={() => changeReview(false)}>← Game review</button>}
            {coach && <div className="analysis-coach">{coach}</div>}
            <div className="analysis-detail-tools">{tools}</div>
          </>
        )}
      </section>
    </div>
  );
}
