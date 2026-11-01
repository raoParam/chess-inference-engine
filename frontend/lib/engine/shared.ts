import { StockfishEngine } from "./stockfishEngine";

let engine: StockfishEngine | null = null;

export function getSharedEngine(): StockfishEngine {
  if (!engine) engine = new StockfishEngine("lite", 16);
  return engine;
}
