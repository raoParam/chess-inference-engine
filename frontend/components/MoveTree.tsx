"use client";

import { useEffect, useMemo, useRef, type ReactElement } from "react";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";

export interface MoveTreeNode {
  id: string;
  parentId: string | null;
  san: string;
  beforeFen?: string;
  classification?: string;
  status?: string;
}

export default function MoveTree({ nodes, activeId, onSelect, openingName }: {
  nodes: MoveTreeNode[];
  activeId: string | null;
  onSelect: (id: string | null) => void;
  openingName?: string;
}) {
  const activeRef = useRef<HTMLButtonElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const children = useMemo(() => {
    const map = new Map<string | null, MoveTreeNode[]>();
    for (const node of nodes) {
      const siblings = map.get(node.parentId) || [];
      siblings.push(node);
      map.set(node.parentId, siblings);
    }
    return map;
  }, [nodes]);

  useEffect(() => {
    const active = activeRef.current;
    const box = scrollRef.current;
    if (!active || !box) return;
    const rect = active.getBoundingClientRect();
    const bounds = box.getBoundingClientRect();
    if (rect.top < bounds.top || rect.bottom > bounds.bottom) {
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      box.scrollBy({ top: rect.top - bounds.top - box.clientHeight / 2, behavior: reduced ? "auto" : "smooth" });
    }
  }, [activeId]);

  function renderChildren(parentId: string | null, ply = 0): ReactElement[] {
    const siblings = children.get(parentId) || [];
    return siblings.map((node, index) => {
      const fields = node.beforeFen?.split(" ");
      const number = fields?.[5] || String(Math.floor(ply / 2) + 1);
      const black = fields ? fields[1] === "b" : ply % 2 === 1;
      const selected = activeId === node.id;
      const badge = CLASSIFICATION_CONFIG[node.classification?.toUpperCase() || ""];
      return (
        <div key={node.id} className={`min-w-0 ${index > 0 ? "move-tree-branch" : ""}`}>
          <button type="button" ref={selected ? activeRef : undefined} aria-current={selected ? "step" : undefined}
            onClick={() => onSelect(node.id)} className={`move-tree-node min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#81b64c] ${selected ? "selected" : ""}`}>
            <span className="text-[11px] tabular-nums text-[#a7a59e] min-w-[2.5rem] shrink-0 text-left">{number}{black ? "..." : "."}</span>
            <span className="font-semibold text-sm flex-1 min-w-0 truncate text-left">{node.san}</span>
            {node.status === "pending" || node.status === "analyzing" ?
              <span role="status" className="size-3 shrink-0 rounded-full border-2 border-[#a6c650] border-t-transparent animate-spin" aria-label="Analyzing" /> :
              node.status === "failed" ? <span className="text-xs shrink-0 text-[#f3a59a]">Failed</span> :
              badge && <span className={`size-5 shrink-0 rounded-full grid place-items-center text-xs leading-none ${badge.bg}`} title={badge.text} aria-label={badge.text}>{badge.icon}</span>}
          </button>
          {index > 0 && renderChildren(node.id, ply + 1)}
        </div>
      );
    }).concat(siblings[0] ? renderChildren(siblings[0].id, ply + 1) : []);
  }

  return (
    <section className="move-tree">
      {openingName && (
        <div className="px-3 py-2 border-b border-[#383630] bg-[#1e1d1a] flex items-center gap-2" aria-label="Opening">
          <span className="size-1.5 rounded-full bg-[#a5ce76] shrink-0" aria-hidden="true" />
          <span className="text-xs font-semibold text-[#dfd8cb] truncate" title={openingName}>{openingName}</span>
        </div>
      )}
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-[#383630]">
        <h2 className="text-xs font-bold text-[#dedbd3]">Move tree</h2>
        <span className="text-[11px] text-[#a8a6a2]">{nodes.filter(node => (children.get(node.parentId)?.length || 0) > 1).length ? "Variations" : "Main line"}</span>
      </div>
      <div ref={scrollRef} className="move-tree-scroll">
        <button type="button" aria-current={activeId === null ? "step" : undefined} className={`move-tree-node ${activeId === null ? "selected" : ""}`} onClick={() => onSelect(null)}>
          <span className="text-xs font-semibold">Starting position</span>
        </button>
        {nodes.length === 0 ? (
          <div className="px-3 py-4 mt-1 rounded-lg bg-[#1b1a17]/60 border border-dashed border-[#383630] flex flex-col items-center text-center gap-2">
            <svg className="size-5 text-[#9e9b94]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="6" cy="6" r="2.5" />
              <circle cx="18" cy="6" r="2.5" />
              <circle cx="6" cy="18" r="2.5" />
              <path d="M6 8.5V15.5" />
              <path d="M18 8.5C18 12.5 6 11.5 6 15.5" />
            </svg>
            <div className="space-y-0.5">
              <p className="text-xs font-semibold text-[#dedbd3]">No moves recorded yet</p>
              <p className="text-[11px] text-[#a8a6a2] leading-snug">
                Play a move on the board to build your line or return to any position to branch variations.
              </p>
            </div>
            <div className="hidden lg:flex items-center gap-3 pt-1 text-[11px] text-[#9e9b94]">
              <span className="inline-flex items-center gap-1">
                <kbd className="px-1.5 py-0.5 rounded bg-[#262522] border border-[#383630] font-mono text-[10px] text-[#dedbd3]">←</kbd>
                <kbd className="px-1.5 py-0.5 rounded bg-[#262522] border border-[#383630] font-mono text-[10px] text-[#dedbd3]">→</kbd>
                Step
              </span>
              <span className="inline-flex items-center gap-1">
                <kbd className="px-1.5 py-0.5 rounded bg-[#262522] border border-[#383630] font-mono text-[10px] text-[#dedbd3]">F</kbd>
                Flip board
              </span>
            </div>
          </div>
        ) : renderChildren(null)}
      </div>
    </section>
  );
}
