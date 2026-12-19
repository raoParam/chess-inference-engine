import type { MoveAnalysis } from "@/lib/api";

export const REPORT_GRADES = ["BRILLIANT", "GREAT", "BOOK", "BEST", "EXCELLENT", "GOOD", "INACCURACY", "MISTAKE", "MISS", "BLUNDER"] as const;

export const REPORT_COLORS: Record<string, string> = {
  BRILLIANT: "#26c2a3", GREAT: "#749bbf", BOOK: "#d5a47d", BEST: "#81b64c",
  EXCELLENT: "#96bc4b", GOOD: "#95b776", INACCURACY: "#f7c631",
  MISTAKE: "#e6912c", MISS: "#ff7769", BLUNDER: "#fa412d",
};

export function whiteWinChance(pawns: number) {
  return 100 / (1 + Math.exp(-0.368208 * pawns));
}

export function calculateGameReport(moves: MoveAnalysis[], fens: string[]) {
  const sides = {
    white: { counts: {} as Record<string, number>, accuracyScores: [] as number[], assessed: 0, total: 0 },
    black: { counts: {} as Record<string, number>, accuracyScores: [] as number[], assessed: 0, total: 0 },
  };
  const evaluations: { index: number; chance: number; grade: string }[] = [];
  moves.forEach((move, index) => {
    const color = fens[index]?.split(" ")[1] || (index % 2 ? "b" : "w");
    const side = color === "w" ? sides.white : sides.black;
    side.total++;
    const grade = move.classification?.toUpperCase();
    if (!REPORT_GRADES.some(key => key === grade) || (move.classificationStatus && move.classificationStatus !== "completed")) return;
    side.counts[grade] = (side.counts[grade] || 0) + 1;
    side.assessed++;
    if (!Number.isFinite(move.eval_before) || !Number.isFinite(move.eval_after)) return;
    const before = whiteWinChance(move.eval_before);
    const after = whiteWinChance(move.eval_after);
    const loss = Math.max(0, (before - after) * (color === "w" ? 1 : -1));
    // Win-chance loss to accuracy, using the published Lichess move formula.
    if (grade !== "BOOK") {
      side.accuracyScores.push(Math.max(0, Math.min(100, 103.1668 * Math.exp(-0.04354 * loss) - 3.1669)));
    }
    evaluations.push({ index, chance: after, grade });
  });

  function summarize(side: typeof sides.white) {
    const scores = side.accuracyScores;
    const average = scores.length ? scores.reduce((sum, score) => sum + score, 0) / scores.length : null;
    const harmonic = scores.length ? scores.length / scores.reduce((sum, score) => sum + 1 / Math.max(1, score), 0) : null;
    const accuracy = average === null || harmonic === null ? null : (average + harmonic) / 2;
    // Coarse heuristic for a single game, based on accuracy; intentionally rounded to 100 Elo.
    const rating = accuracy === null || side.assessed !== side.total
      ? null : Math.max(100, Math.min(3000, Math.round((400 + (accuracy - 50) * 48) / 100) * 100));
    return { ...side, accuracy, rating };
  }

  return { white: summarize(sides.white), black: summarize(sides.black), evaluations };
}
