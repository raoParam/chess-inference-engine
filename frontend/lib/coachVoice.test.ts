import assert from "node:assert/strict";
import test from "node:test";
import { humanizeChessNotationForSpeech } from "./coachVoice.ts";

test("speaks piece moves naturally (Bd3, Qh5, Nc3, Nf6)", () => {
  assert.match(humanizeChessNotationForSpeech("Play Bd3 next."), /bishop to d3/i);
  assert.match(humanizeChessNotationForSpeech("After Qh5 and Nf6, Nc3 hangs the queen."), /queen to h5/i);
  assert.match(humanizeChessNotationForSpeech("After Qh5 and Nf6, Nc3 hangs the queen."), /knight to f6/i);
  assert.match(humanizeChessNotationForSpeech("After Qh5 and Nf6, Nc3 hangs the queen."), /knight to c3/i);
});

test("speaks captures, checks, and checkmates naturally", () => {
  assert.match(humanizeChessNotationForSpeech("Nxh5 wins the queen."), /knight takes h5/i);
  assert.match(humanizeChessNotationForSpeech("Qxe5+ is best."), /queen takes e5, check/i);
  assert.match(humanizeChessNotationForSpeech("Rxd6# ends it."), /rook takes d6, checkmate/i);
  assert.match(humanizeChessNotationForSpeech("exd4 opens the center."), /e takes d4/i);
});

test("speaks castling and promotions naturally", () => {
  assert.match(humanizeChessNotationForSpeech("Try O-O instead."), /castles kingside/i);
  assert.match(humanizeChessNotationForSpeech("Black plays O-O-O."), /castles queenside/i);
  assert.match(humanizeChessNotationForSpeech("a8=N is a neat underpromotion."), /a8 promotes to knight/i);
});

test("does not mangle normal English words", () => {
  const out = humanizeChessNotationForSpeech("A quiet move ignores the threat on your queen.");
  assert.equal(out, "A quiet move ignores the threat on your queen.");
});

test("pronounces Chesslysis as Chess lay-sis", () => {
  assert.equal(
    humanizeChessNotationForSpeech("Hey, I'm Arjun, welcome to Chesslysis."),
    "Hey, I'm Arjun, welcome to Chess lay-sis."
  );
});
