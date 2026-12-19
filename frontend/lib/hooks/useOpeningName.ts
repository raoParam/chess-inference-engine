"use client";

import { useEffect, useMemo, useState } from "react";
import { classifyGameOpeningSequence, getLoadedBookTrie, loadOpeningBook } from "@/lib/openingBook";

export function useOpeningName(uciSequence: string[], enabled = true) {
  const [book, setBook] = useState(getLoadedBookTrie);

  useEffect(() => {
    if (!enabled || book) return;
    let cancelled = false;
    void loadOpeningBook().then(trie => {
      if (!cancelled) setBook(trie);
    });
    return () => { cancelled = true; };
  }, [enabled, book]);

  return useMemo(() => {
    if (!enabled || !book || !uciSequence.length) return undefined;
    const opening = classifyGameOpeningSequence(uciSequence, book).at(-1);
    if (!opening?.name || opening.name === "Theoretical Opening Move") return undefined;
    return { name: opening.name, eco: opening.eco };
  }, [enabled, book, uciSequence]);
}
