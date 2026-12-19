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

export default function MoveTree({ nodes, activeId, onSelect }: {
  nodes: MoveTreeNode[];
  activeId: string | null;
  onSelect: (id: string | null) => void;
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
      box.scrollBy({ top: rect.top - bounds.top - box.clientHeight / 2, behavior: "smooth" });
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
        <div key={node.id} className={index > 0 ? "move-tree-branch" : ""}>
          <button type="button" ref={selected ? activeRef : undefined} aria-current={selected ? "step" : undefined}
            onClick={() => onSelect(node.id)} className={`move-tree-node ${selected ? "selected" : ""}`}>
            <span className="text-[11px] tabular-nums text-[#a7a59e] w-8 shrink-0 text-left">{number}{black ? "..." : "."}</span>
            <span className="font-semibold text-sm flex-1 text-left">{node.san}</span>
            {node.status === "pending" || node.status === "analyzing" ?
              <span className="size-3 rounded-full border-2 border-[#a6c650] border-t-transparent animate-spin" aria-label="Analyzing" /> :
              node.status === "failed" ? <span className="text-xs text-[#f3a59a]">Failed</span> :
              badge && <span className={`size-5 rounded-full grid place-items-center text-xs ${badge.bg}`} title={badge.text}>{badge.icon}</span>}
          </button>
          {index > 0 && renderChildren(node.id, ply + 1)}
        </div>
      );
    }).concat(siblings[0] ? renderChildren(siblings[0].id, ply + 1) : []);
  }

  return (
    <section className="move-tree">
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-[#383630]">
        <h2 className="text-xs font-bold text-[#dedbd3]">Move tree</h2>
        <span className="text-[11px] text-[#a8a6a2]">{nodes.filter(node => (children.get(node.parentId)?.length || 0) > 1).length ? "Variations" : "Main line"}</span>
      </div>
      <div ref={scrollRef} className="move-tree-scroll">
        <button type="button" aria-current={activeId === null ? "step" : undefined} className={`move-tree-node ${activeId === null ? "selected" : ""}`} onClick={() => onSelect(null)}>
          <span className="text-xs font-semibold">Starting position</span>
        </button>
        {nodes.length === 0 ? <p className="px-3 py-3 text-xs text-[#a8a6a2]">Play a move, then return to an earlier position to explore alternatives.</p> : renderChildren(null)}
      </div>
    </section>
  );
}
