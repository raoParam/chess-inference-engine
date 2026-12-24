import type { MoveAnalysis } from "@/lib/api";

export const REPORT_GRADES = ["BRILLIANT", "GREAT", "BOOK", "FORCED", "BEST", "EXCELLENT", "GOOD", "INACCURACY", "MISTAKE", "MISS", "BLUNDER"] as const;

export const REPORT_COLORS: Record<string, string> = {
  BRILLIANT: "#26c2a3", GREAT: "#749bbf", BOOK: "#d5a47d", FORCED: "#96af8b", BEST: "#81b64c",
  EXCELLENT: "#96bc4b", GOOD: "#95b776", INACCURACY: "#f7c631",
  MISTAKE: "#e6912c", MISS: "#ff7769", BLUNDER: "#fa412d",
};

export function whiteWinChance(pawns: number) {
  return 100 / (1 + Math.exp(-0.368208 * pawns));
}

// Empirical accuracy (%) -> approximate Elo anchors inspired by Chess.com game reviews.
const ACCURACY_ELO_ANCHORS: ReadonlyArray<[number, number]> = [
  [30, 200],
  [45, 400],
  [55, 700],
  [62, 950],
  [68, 1180],
  [73, 1400],
  [77, 1600],
  [81, 1820],
  [85, 2060],
  [89, 2320],
  [93, 2580],
  [96, 2760],
  [99, 2900],
  [100, 2950],
];

function accuracyToRawElo(accuracy: number): number {
  const clamped = Math.max(0, Math.min(100, accuracy));
  if (clamped <= ACCURACY_ELO_ANCHORS[0][0]) return ACCURACY_ELO_ANCHORS[0][1];
  for (let i = 1; i < ACCURACY_ELO_ANCHORS.length; i++) {
    const [a1, e1] = ACCURACY_ELO_ANCHORS[i - 1];
    const [a2, e2] = ACCURACY_ELO_ANCHORS[i];
    if (clamped <= a2) {
      const t = (clamped - a1) / (a2 - a1);
      return e1 + t * (e2 - e1);
    }
  }
  return ACCURACY_ELO_ANCHORS[ACCURACY_ELO_ANCHORS.length - 1][1];
}

function parseRating(value?: string | number | null): number | null {
  if (value === null || value === undefined) return null;
  const num = typeof value === "number" ? value : Number(String(value).trim());
  if (!Number.isFinite(num) || num <= 0 || num > 3500) return null;
  return num;
}

export interface GameReportRatings {
  white?: string | number | null;
  black?: string | number | null;
}

export function calculateGameReport(moves: MoveAnalysis[], fens: string[], ratings?: GameReportRatings) {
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
    if (grade !== "BOOK" && grade !== "FORCED") {
      side.accuracyScores.push(Math.max(0, Math.min(100, 103.1668 * Math.exp(-0.04354 * loss) - 3.1669)));
    }
    evaluations.push({ index, chance: after, grade });
  });

  function summarize(side: typeof sides.white, knownRatingRaw?: string | number | null) {
    const scores = side.accuracyScores;
    const average = scores.length ? scores.reduce((sum, score) => sum + score, 0) / scores.length : null;
    const harmonic = scores.length ? scores.length / scores.reduce((sum, score) => sum + 1 / Math.max(1, score), 0) : null;
    const accuracy = average === null || harmonic === null ? null : (average + harmonic) / 2;
    const knownRating = parseRating(knownRatingRaw);

    let rating: number | null = null;
    if (accuracy !== null && side.assessed === side.total) {
      const sampleCount = scores.length;
      const blunders = side.counts.BLUNDER || 0;
      const mistakes = side.counts.MISTAKE || 0;
      const rawPerf = accuracyToRawElo(accuracy);
      const isExtraordinaryGame = accuracy >= 95 && blunders === 0 && mistakes === 0 && sampleCount >= 14;

      if (knownRating !== null) {
        // Empirical-Bayes anchor toward player's known Chess.com rating.
        // Short samples stay close to knownRating; longer games let performance move it more.
        const sampleFactor = Math.min(1, sampleCount / 24);
        const rawWeight = isExtraordinaryGame
          ? Math.max(0.68, sampleFactor)
          : 0.25 + sampleFactor * 0.35; // 25%..60%
        let estimated = knownRating * (1 - rawWeight) + rawPerf * rawWeight;

        // Avoid absurd spikes on normal games while still allowing genuine masterpieces.
        const maxUp = isExtraordinaryGame ? 1100 : 450;
        const maxDown = 450;
        estimated = Math.max(knownRating - maxDown, Math.min(knownRating + maxUp, estimated));
        rating = Math.max(100, Math.min(3000, Math.round(estimated / 50) * 50));
      } else {
        // Without a known rating, gently damp tiny samples toward a neutral baseline.
        const sampleWeight = Math.min(1, sampleCount / 10);
        const baseline = 1200;
        const damped = isExtraordinaryGame ? rawPerf : baseline * (1 - sampleWeight) + rawPerf * sampleWeight;
        rating = Math.max(100, Math.min(3000, Math.round(damped / 50) * 50));
      }
    }

    return { ...side, accuracy, rating };
  }

  return {
    white: summarize(sides.white, ratings?.white),
    black: summarize(sides.black, ratings?.black),
    evaluations,
  };
}
