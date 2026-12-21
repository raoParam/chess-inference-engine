import { Chess } from "chess.js";
import { getSharedEngine } from "./shared";
import type { ThreatEvidence } from "@/lib/types/evidence";

/** A null move is only analysed when the original side is free to move. */
export function opponentToMoveFen(fen: string): string | null {
  try {
    const board = new Chess(fen);
    if (board.isCheck() || board.isGameOver()) return null;
    const fields = board.fen().split(" ");
    fields[1] = fields[1] === "w" ? "b" : "w";
    fields[3] = "-";
    const probe = new Chess(fields.join(" "));
    return probe.isGameOver() ? null : probe.fen();
  } catch {
    return null;
  }
}

/** Optional on-demand worker search, limited to 300ms of search time. */
export async function probeThreat(fen: string, signal?: AbortSignal): Promise<ThreatEvidence | undefined> {
  const root = opponentToMoveFen(fen);
  if (!root || signal?.aborted) return undefined;
  let expired = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let abort: (() => void) | undefined;
  const deadline = new Promise<undefined>((resolve) => {
    const stop = () => {
      expired = true;
      resolve(undefined);
    };
    timer = setTimeout(stop, 8000);
    abort = stop;
    signal?.addEventListener("abort", stop, { once: true });
  });
  try {
    const search = getSharedEngine().analyze(root, {
      movetimeMs: 300, multipv: 1, isStale: () => expired || Boolean(signal?.aborted),
    }).then((result): ThreatEvidence | undefined => {
      if (expired || result.depth <= 0 || !result.pv.length || (result.cp === null && result.mate === null)) return undefined;
      return {
        fen: root,
        line: { cp: result.cp, mate: result.mate, depth: result.depth, pv: result.pv.slice(0, 12) },
      };
    }).catch(() => undefined);
    return await Promise.race([search, deadline]);
  } finally {
    clearTimeout(timer);
    if (abort) signal?.removeEventListener("abort", abort);
  }
}
