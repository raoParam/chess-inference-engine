/**
 * Client-side Opening Book Recognition Module.
 *
 * Source: Official Lichess aggregated chess openings dataset (CC0 Public Domain).
 * Keyed by UCI move sequences in a compact prefix trie.
 */

export interface OpeningTrieNode {
  e?: string; // ECO code
  o?: string; // Opening name
  n?: Record<string, OpeningTrieNode>; // Children keyed by UCI move
}

export interface MoveOpeningInfo {
  isBook: boolean;
  eco?: string;
  name?: string;
  continuations: string[];
}

let bookTrie: OpeningTrieNode | null = null;
let loadPromise: Promise<OpeningTrieNode | null> | null = null;

export async function loadOpeningBook(): Promise<OpeningTrieNode | null> {
  if (bookTrie) return bookTrie;
  if (loadPromise) return loadPromise;

  loadPromise = (async () => {
    try {
      const res = await fetch("/openings/book.json");
      if (!res.ok) {
        console.warn("Failed to fetch /openings/book.json:", res.status);
        return null;
      }
      bookTrie = (await res.json()) as OpeningTrieNode;
      return bookTrie;
    } catch (err) {
      console.warn("Failed to load client opening book:", err);
      return null;
    }
  })();

  return loadPromise;
}

export function isOpeningBookLoaded(): boolean {
  return bookTrie !== null;
}

export function getLoadedBookTrie(): OpeningTrieNode | null {
  return bookTrie;
}

/**
 * Classifies a played UCI sequence from the starting position.
 * Returns MoveOpeningInfo for each move in the sequence.
 * 
 * Rules:
 * - A move receives isBook = true while the sequence follows recognized opening theory.
 * - As soon as a played move is not among the trie continuations, the game deviates.
 * - Once deviated, all subsequent moves receive isBook = false.
 */
export function classifyGameOpeningSequence(
  uciSequence: string[],
  trie: OpeningTrieNode | null = bookTrie
): MoveOpeningInfo[] {
  const results: MoveOpeningInfo[] = [];
  if (!trie) {
    return uciSequence.map(() => ({
      isBook: false,
      continuations: [],
    }));
  }

  let currentNode: OpeningTrieNode | undefined = trie;
  let deviated = false;
  let lastEco: string | undefined;
  let lastName: string | undefined;

  for (const uci of uciSequence) {
    if (deviated || !currentNode) {
      results.push({
        isBook: false,
        eco: lastEco,
        name: lastName,
        continuations: [],
      });
      continue;
    }

    const children: Record<string, OpeningTrieNode> = currentNode.n ?? {};
    if (uci in children && children[uci]) {
      const nextNode: OpeningTrieNode = children[uci];
      if (nextNode.e) lastEco = nextNode.e;
      if (nextNode.o) lastName = nextNode.o;

      const nextContinuations = Object.keys(nextNode.n ?? {});
      results.push({
        isBook: true,
        eco: lastEco,
        name: lastName || "Theoretical Opening Move",
        continuations: nextContinuations,
      });
      currentNode = nextNode;
    } else {
      deviated = true;
      results.push({
        isBook: false,
        eco: lastEco,
        name: lastName,
        continuations: Object.keys(children),
      });
      currentNode = undefined;
    }
  }

  return results;
}
