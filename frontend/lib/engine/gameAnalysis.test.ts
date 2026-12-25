import assert from "node:assert/strict";
import test from "node:test";
import {
  isCoherentEval,
  resolvePass2Eval,
  scanGame,
  type PositionEval,
} from "./gameAnalysis.ts";

const FEN_BEFORE_NC3 = "rnbqkb1r/pppp1ppp/5n2/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3";
const FEN_AFTER_NC3 = "rnbqkb1r/pppp1ppp/5n2/4p2Q/4P3/2N5/PPPP1PPP/R1B1KBNR b KQkq - 3 3";

function makeEval(overrides: Partial<PositionEval> = {}): PositionEval {
  return {
    fen: FEN_AFTER_NC3,
    bestMove: "f6h5",
    depth: 12,
    cp: -813,
    mate: null,
    pv: ["f6h5", "d2d4", "f8b4"],
    lines: [
      {
        multipv: 1,
        depth: 12,
        cp: -813,
        mate: null,
        pv: ["f6h5", "d2d4", "f8b4"],
        sans: ["Nxh5", "d4", "Bb4"],
      },
    ],
    nps: 1000,
    ms: 100,
    stage: 1,
    ...overrides,
  };
}

test("Pass 1 and Pass 2 agreeing selects Pass 2 intact", () => {
  const p1 = makeEval({ stage: 1, depth: 10, cp: -800 });
  const p2 = makeEval({ stage: 2, depth: 14, cp: -813 });
  const res = resolvePass2Eval(FEN_AFTER_NC3, p1, p2, true);
  assert.equal(res.selected, p2);
  assert.equal(res.needsEnrichment, false);
});

test("Different best moves across passes never mixes PV with another search's score", () => {
  const p1 = makeEval({
    stage: 1,
    depth: 10,
    bestMove: "f6h5",
    cp: -810,
    pv: ["f6h5", "g1f3"],
  });
  const p2 = makeEval({
    stage: 2,
    depth: 14,
    bestMove: "b8c6",
    cp: -94,
    pv: ["b8c6", "h5d1"],
  });
  const res = resolvePass2Eval(FEN_AFTER_NC3, p1, p2, true);
  assert.equal(res.selected, p2);
  assert.equal(res.selected.pv[0], res.selected.bestMove);
  assert.equal(res.selected.cp, -94);
  assert.equal(res.selected.depth, 14);
});

test("Pass 2 incomplete PV keeps complete Pass 1 search intact without splicing", () => {
  const p1 = makeEval({
    stage: 1,
    depth: 10,
    bestMove: "f6h5",
    cp: -810,
    pv: ["f6h5", "d2d4"],
  });
  const p2Incomplete = makeEval({
    stage: 2,
    depth: 14,
    bestMove: "b8c6",
    cp: -94,
    pv: [],
  });
  const res = resolvePass2Eval(FEN_AFTER_NC3, p1, p2Incomplete, true);
  // Entire coherent Pass 1 candidate survives intact (NOT p2 score + p1 pv!).
  assert.equal(res.selected, p1);
  assert.equal(res.selected.bestMove, "f6h5");
  assert.equal(res.selected.cp, -810);
  assert.equal(res.selected.depth, 10);
  assert.equal(res.selected.stage, 1);
  assert.equal(res.needsEnrichment, false);
});

test("isCoherentEval rejects illegal PV moves and mismatched bestMove", () => {
  assert.equal(isCoherentEval(FEN_AFTER_NC3, makeEval({ bestMove: "b8c6", pv: ["f6h5"] })), false);
  assert.equal(isCoherentEval(FEN_AFTER_NC3, makeEval({ bestMove: "a1a8", pv: ["a1a8"] })), false);
  assert.equal(isCoherentEval(FEN_AFTER_NC3, makeEval({ pv: [] })), false);
  assert.equal(isCoherentEval(FEN_AFTER_NC3, makeEval()), true);
});

test("scanGame enforces cancellation and bounded enrichment budget", async () => {
  // Cancellation check
  const cancel = { cancelled: true };
  let calls = 0;
  const fakeEngine = {
    async analyze(fen: string) {
      calls++;
      return makeEval({ fen, bestMove: "h5e5", pv: ["h5e5"], cp: 20 });
    },
  } as unknown as Parameters<typeof scanGame>[0];

  await assert.rejects(
    () =>
      scanGame(
        fakeEngine,
        [FEN_BEFORE_NC3, FEN_AFTER_NC3],
        { fastMs: 50, deepMs: 50, fastMultipv: 1, deepMultipv: 1, maxCritical: 2, minLossCp: 45 },
        () => {},
        cancel,
        ["b1c3"],
      ),
    /cancelled/,
  );
  assert.equal(calls, 0);

  // Budget exhaustion check: 12 suspicious 1-ply after-positions must cap enrichment at 8.
  let enrichCalls = 0;
  const budgetEngine = {
    async analyze(fen: string, opts: { multipv?: number }) {
      if (opts.multipv === 2) enrichCalls++;
      return {
        fen,
        bestMove: "b8c6",
        depth: 8,
        cp: -200,
        mate: null,
        pv: ["b8c6"],
        lines: [{ multipv: 1, depth: 8, cp: -200, mate: null, pv: ["b8c6"], sans: ["Nc6"] }],
        nps: 1000,
        ms: 10,
      };
    },
  } as unknown as Parameters<typeof scanGame>[0];

  const fens = [FEN_BEFORE_NC3, ...Array(12).fill(FEN_AFTER_NC3)];
  await scanGame(
    budgetEngine,
    fens,
    { fastMs: 50, deepMs: 50, fastMultipv: 1, deepMultipv: 1, maxCritical: 0, minLossCp: 9999 },
    () => {},
    { cancelled: false },
    Array(12).fill("b1c3"),
  );
  assert.equal(enrichCalls, 8);
});
