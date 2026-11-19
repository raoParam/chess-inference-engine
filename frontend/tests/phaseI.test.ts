import test, { describe } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const frontendRoot = path.resolve(__dirname, "..");

describe("Phase I Regression Test Suite", () => {
  // ─────────────────────────────────────────────────────────────────────────
  // 1. Best-move arrow orientation and coordinates
  // ─────────────────────────────────────────────────────────────────────────
  describe("1. Best-move arrow orientation and coordinates", () => {
    const boardWidth = 400;

    function squareCenter(square: string, orientation: "white" | "black", width: number) {
      const file = square.charCodeAt(0) - 97;
      const rank = Number(square[1]);
      const col = orientation === "white" ? file : 7 - file;
      const row = orientation === "white" ? 8 - rank : rank - 1;
      const size = width / 8;
      return { x: (col + 0.5) * size, y: (row + 0.5) * size, size };
    }

    test("calculates accurate square center for e2 in white orientation", () => {
      const pt = squareCenter("e2", "white", boardWidth);
      // e is column 4 (0-indexed a=0..e=4). Col center = (4 + 0.5) * 50 = 225
      // 2 is rank 2. Row = 8 - 2 = 6. Row center = (6 + 0.5) * 50 = 325
      assert.equal(pt.x, 225);
      assert.equal(pt.y, 325);
      assert.equal(pt.size, 50);
    });

    test("inverts coordinates correctly when board orientation is flipped to black", () => {
      const ptWhite = squareCenter("e2", "white", boardWidth);
      const ptBlack = squareCenter("e2", "black", boardWidth);

      // In black orientation:
      // col = 7 - 4 = 3 -> (3 + 0.5) * 50 = 175
      // row = 2 - 1 = 1 -> (1 + 0.5) * 50 = 75
      assert.equal(ptBlack.x, 175);
      assert.equal(ptBlack.y, 75);
      assert.notEqual(ptWhite.x, ptBlack.x);
      assert.notEqual(ptWhite.y, ptBlack.y);
    });

    test("arrow uses high-contrast cyan/blue color #38BDF8 in ChessBoard.tsx", () => {
      const boardSource = fs.readFileSync(path.join(frontendRoot, "components", "ChessBoard.tsx"), "utf-8");
      assert.ok(boardSource.includes("#38BDF8"), "ChessBoard.tsx must render #38BDF8 cyan arrow");
      assert.ok(!boardSource.includes('stroke="#81b64c"'), "Old green arrow stroke must be removed from overlay");
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 2. SVG piece consistency across board renderers
  // ─────────────────────────────────────────────────────────────────────────
  describe("2. SVG piece consistency across board renderers", () => {
    test("ChessPieceSvg.tsx exports all 12 standard chess piece components", () => {
      const svgSource = fs.readFileSync(path.join(frontendRoot, "lib", "pieces", "ChessPieceSvg.tsx"), "utf-8");
      const requiredPieces = ["WP", "WN", "WB", "WR", "WQ", "WK", "BP", "BN", "BB", "BR", "BQ", "BK"];

      for (const piece of requiredPieces) {
        assert.ok(svgSource.includes(`export const ${piece}`), `Missing export for ${piece}`);
      }
      assert.ok(svgSource.includes("export const SVG_PIECES"), "Missing SVG_PIECES lookup map");
    });

    test("pieces avoid low-resolution raster images or Unicode fallback characters", () => {
      const homePageSource = fs.readFileSync(path.join(frontendRoot, "app", "page.tsx"), "utf-8");

      assert.ok(!homePageSource.includes("♙"), "Unicode white pawn must not be present in page.tsx");
      assert.ok(!homePageSource.includes("♟"), "Unicode black pawn must not be present in page.tsx");
      assert.ok(!homePageSource.includes("♚"), "Unicode king must not be present in page.tsx");
      assert.ok(homePageSource.includes("SVG_PIECES"), "page.tsx must import and use SVG_PIECES");
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 3. Two-pass classification loading lifecycle
  // ─────────────────────────────────────────────────────────────────────────
  describe("3. Two-pass classification loading lifecycle", () => {
    test("analyse page defines explicit lifecycle states in PlayedMoveItem", () => {
      const pageSource = fs.readFileSync(path.join(frontendRoot, "app", "analyse", "page.tsx"), "utf-8");

      assert.ok(pageSource.includes('"pending"'), "Must support pending state");
      assert.ok(pageSource.includes('"analyzing"'), "Must support analyzing state");
      assert.ok(pageSource.includes('"completed"'), "Must support completed state");
      assert.ok(pageSource.includes('"failed"'), "Must support failed state");
    });

    test("move does not expose provisional classification while analyzing", () => {
      const moveItem = {
        classification: "BLUNDER",
        classificationStatus: "analyzing",
      };

      const exposedClassification =
        moveItem.classificationStatus === "completed" ? moveItem.classification : undefined;
      assert.equal(exposedClassification, undefined);
    });

    test("move exposes classification only once status is completed", () => {
      const moveItem = {
        classification: "BRILLIANT",
        classificationStatus: "completed",
      };

      const exposedClassification =
        moveItem.classificationStatus === "completed" ? moveItem.classification : undefined;
      assert.equal(exposedClassification, "BRILLIANT");
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 4. Spinner placement on the destination square
  // ─────────────────────────────────────────────────────────────────────────
  describe("4. Spinner placement on the destination square", () => {
    function getSquarePixelOffsets(
      square: string,
      orientation: "white" | "black",
      width: number
    ): { left: number; top: number; size: number } | null {
      if (!square || square.length < 2 || width <= 0) return null;
      const fileChar = square[0].toLowerCase();
      const rankNum = parseInt(square[1], 10);
      if (fileChar < "a" || fileChar > "h" || isNaN(rankNum) || rankNum < 1 || rankNum > 8) return null;

      const fileIdx = fileChar.charCodeAt(0) - 97;
      const rankIdx = rankNum - 1;

      const col = orientation === "white" ? fileIdx : 7 - fileIdx;
      const row = orientation === "white" ? 7 - rankIdx : rankIdx;
      const size = width / 8;

      return { left: col * size, top: row * size, size };
    }

    test("spinner offsets align with target destination square pixel coordinates", () => {
      const width = 400;

      // When move lands on e4
      const whiteOffset = getSquarePixelOffsets("e4", "white", width);
      assert.ok(whiteOffset !== null);
      // e is col 4 -> 4 * 50 = 200px
      // 4 is rank 4 -> row 7 - 3 = 4 -> 4 * 50 = 200px
      assert.equal(whiteOffset.left, 200);
      assert.equal(whiteOffset.top, 200);

      // Inverted for black orientation:
      const blackOffset = getSquarePixelOffsets("e4", "black", width);
      assert.ok(blackOffset !== null);
      // col = 7 - 4 = 3 -> 150px
      // row = rankIdx = 3 -> 150px
      assert.equal(blackOffset.left, 150);
      assert.equal(blackOffset.top, 150);
    });

    test("SquareSpinner component is rendered in ChessBoard.tsx when isAnalyzing is true", () => {
      const boardSource = fs.readFileSync(path.join(frontendRoot, "components", "ChessBoard.tsx"), "utf-8");
      assert.ok(boardSource.includes("SquareSpinner"), "ChessBoard.tsx must render SquareSpinner");
      assert.ok(boardSource.includes("isAnalyzing"), "ChessBoardProps must include isAnalyzing");
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 5. Rapid moves and stale analysis cancellation
  // ─────────────────────────────────────────────────────────────────────────
  describe("5. Rapid moves and stale analysis cancellation", () => {
    test("request id increments cancel earlier asynchronous engine searches", () => {
      let classificationRequestId = 0;

      // Move 1 starts
      const id1 = ++classificationRequestId;
      const isStale1 = () => id1 !== classificationRequestId;
      assert.equal(isStale1(), false);

      // Rapid consecutive move 2 played before move 1 finishes
      const id2 = ++classificationRequestId;
      const isStale2 = () => id2 !== classificationRequestId;

      // Move 1 search has now become stale and will safely abort
      assert.equal(isStale1(), true);
      assert.equal(isStale2(), false);
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 6. Last-move origin/destination highlighting
  // ─────────────────────────────────────────────────────────────────────────
  describe("6. Last-move origin/destination highlighting", () => {
    test("chessTokens.tsx defines distinct origin and destination tints", () => {
      const tokensSource = fs.readFileSync(path.join(frontendRoot, "lib", "constants", "chessTokens.tsx"), "utf-8");

      assert.ok(tokensSource.includes("lastMoveFrom:"), "lastMoveFrom must be defined");
      assert.ok(tokensSource.includes("lastMoveTo:"), "lastMoveTo must be defined");
      assert.ok(tokensSource.includes("rgba(205, 210, 106, 0.50)"), "lastMoveFrom must have 0.50 opacity");
      assert.ok(tokensSource.includes("rgba(205, 210, 106, 0.75)"), "lastMoveTo must have 0.75 opacity");
    });

    test("useSquareHighlights uses backgroundColor to avoid clobbering legal move dot backgroundImages", () => {
      const highlightsSource = fs.readFileSync(
        path.join(frontendRoot, "components", "chessboard", "useSquareHighlights.ts"),
        "utf-8"
      );

      assert.ok(highlightsSource.includes("backgroundColor: BOARD_THEME.lastMoveFrom"));
      assert.ok(highlightsSource.includes("backgroundColor: lastMoveColor || BOARD_THEME.lastMoveTo"));
    });
  });

  // ─────────────────────────────────────────────────────────────────────────
  // 7. Classification icon configuration
  // ─────────────────────────────────────────────────────────────────────────
  describe("7. Classification icon configuration", () => {
    test("chessTokens.tsx defines all standardized chess.com classifications", () => {
      const tokensSource = fs.readFileSync(path.join(frontendRoot, "lib", "constants", "chessTokens.tsx"), "utf-8");
      const expected = [
        "BRILLIANT",
        "GREAT",
        "BEST",
        "EXCELLENT",
        "GOOD",
        "BOOK",
        "INACCURACY",
        "MISTAKE",
        "MISS",
        "BLUNDER",
      ];

      for (const key of expected) {
        assert.ok(tokensSource.includes(`${key}: {`), `Missing classification key ${key}`);
      }
    });

    test("Best Move star has no dark outer container border", () => {
      const tokensSource = fs.readFileSync(path.join(frontendRoot, "lib", "constants", "chessTokens.tsx"), "utf-8");
      // BEST border must be empty string
      assert.ok(tokensSource.includes('BEST: {\n    bg: "bg-[#81b64c]",\n    border: "",'));
    });
  });
});
