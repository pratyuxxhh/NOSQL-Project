import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import { useEffect, useRef } from "react";
import type { GraphData, GraphNode } from "../api";

export const NODE_COLORS: Record<string, string> = {
  Account: "#2563eb",
  User: "#64748b",
  Device: "#d97706",
  Card: "#ea580c",
  Address: "#0d9488",
  Phone: "#9333ea",
  Merchant: "#16a34a",
  Transaction: "#94a3b8",
  Ring: "#dc2626",
  FraudFlag: "#dc2626",
  Analyst: "#475569",
};

// One colour per relationship type, so links can be told apart without text.
export const EDGE_COLORS: Record<string, string> = {
  SHARED_DEVICE: "#f97316",
  SHARED_CARD: "#ef4444",
  SHARED_ADDRESS: "#14b8a6",
  SHARED_PHONE: "#a855f7",
  TRANSACTED_WITH: "#94a3b8",
};
const OTHER_EDGE = "#64748b";

function risk(node: GraphNode): number {
  const p = node.props;
  return Number(p.risk ?? 0) || 0;
}

interface Props {
  data: GraphData;
  height?: number;
  highlight?: Set<string>; // element ids to emphasise (e.g. a path)
  onSelect?: (node: GraphNode) => void;
  layout?: "cose" | "breadthfirst" | "concentric";
  root?: string;
}

/** Interactive graph: nodes coloured by type, accounts sized by risk, flagged
 * accounts outlined in red, edges labelled by relationship type. */
export function GraphView({ data, height = 520, highlight, onSelect, layout = "cose", root }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const select = useRef(onSelect);
  select.current = onSelect;

  useEffect(() => {
    if (!container.current) return;
    const dark = document.documentElement.classList.contains("dark");

    // Merge parallel links: two accounts sharing a device AND an address get one
    // line (coloured by its strongest kind) whose hover label lists both.
    const small = data.nodes.length <= 12;
    const merged = new Map<string, { id: string; source: string; target: string; types: string[]; hl: boolean }>();
    for (const e of data.edges) {
      const key = [e.source, e.target].sort().join("|");
      const m = merged.get(key);
      if (m) {
        if (!m.types.includes(e.type)) m.types.push(e.type);
        m.hl ||= !!highlight?.has(e.id);
      } else {
        merged.set(key, { id: e.id, source: e.source, target: e.target, types: [e.type], hl: !!highlight?.has(e.id) });
      }
    }

    const elements: ElementDefinition[] = [
      ...data.nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.caption,
          color: NODE_COLORS[n.label] ?? "#64748b",
          size: (n.label === "Account" ? 30 + risk(n) * 20 : 22) * (small ? 1.6 : 1.3),
          flagged: n.props.is_flagged ? 1 : 0,
        },
        classes: highlight?.has(n.id) ? "hl" : "",
      })),
      ...[...merged.values()].map((e) => {
        const main = e.types.find((t) => t !== "TRANSACTED_WITH") ?? e.types[0];
        return {
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            label: e.types.map((t) => t.replace("SHARED_", "shared ").replace("_", " ").toLowerCase()).join(" + "),
            color: EDGE_COLORS[main] ?? OTHER_EDGE,
            width: e.types.length > 1 ? 4 : main === "TRANSACTED_WITH" ? 1.5 : 2.5,
            dashed: e.types.length === 1 && main === "TRANSACTED_WITH" ? 1 : 0,
          },
          classes: e.hl ? "hl" : "",
        };
      }),
    ];
    cy.current?.destroy();
    cy.current = cytoscape({
      container: container.current,
      elements,
      wheelSensitivity: 1.5, // how much one scroll step zooms (Cytoscape default is 1)
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(color)",
            width: "data(size)",
            height: "data(size)",
            label: "data(label)",
            "font-size": small ? 16 : 15,
            color: dark ? "#e2e8f0" : "#0f172a",
            "text-valign": "bottom",
            "text-margin-y": 4,
            "text-max-width": "110px",
            "text-wrap": "ellipsis",
            "border-width": 2,
            "border-color": dark ? "#0f172a" : "#ffffff",
          },
        },
        { selector: "node[flagged = 1]", style: { "border-width": 4, "border-color": "#dc2626" } },
        {
          // No text on links by default: hover or click a link to read it.
          selector: "edge",
          style: {
            width: "data(width)",
            "line-color": "data(color)",
            "curve-style": "straight",
            opacity: 0.85,
            "font-size": 10,
            color: dark ? "#e2e8f0" : "#0f172a",
            "text-background-color": dark ? "#1e293b" : "#ffffff",
            "text-background-opacity": 1,
            "text-background-padding": "2px",
            "text-background-shape": "roundrectangle",
          },
        },
        { selector: "edge[dashed = 1]", style: { "line-style": "dashed" } },
        { selector: "edge.hover, edge:selected", style: { label: "data(label)", opacity: 1, width: 5, "z-index": 10 } },
        { selector: "node.hl", style: { "border-width": 5, "border-color": "#facc15" } },
        { selector: "edge.hl", style: { "line-color": "#facc15", width: 4 } },
        { selector: "node:selected", style: { "border-width": 4, "border-color": "#22d3ee" } },
      ],
      layout:
        layout === "breadthfirst"
          ? { name: "breadthfirst", roots: root ? [root] : undefined, spacingFactor: 1.2, padding: 30 }
          : layout === "concentric"
            ? { name: "concentric", minNodeSpacing: 40, padding: 30 }
            : small
              ? { name: "circle", padding: 40 }
              : { name: "cose", animate: false, padding: 30, randomize: true, componentSpacing: 140, nodeRepulsion: () => 120000, idealEdgeLength: () => 90, nodeOverlap: 40, gravity: 0.4, numIter: 2500 },
    });
    cy.current.on("mouseover", "edge", (evt) => evt.target.addClass("hover"));
    cy.current.on("mouseout", "edge", (evt) => evt.target.removeClass("hover"));
    cy.current.on("tap", "node", (evt) => {
      const node = data.nodes.find((n) => n.id === evt.target.id());
      if (node) select.current?.(node);
    });
    return () => {
      cy.current?.destroy();
      cy.current = null;
    };
  }, [data, highlight, layout, root]);

  return (
    <div>
      <div ref={container} style={{ height }} className="w-full rounded-md border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950" />
      <Legend types={[...new Set(data.nodes.map((n) => n.label))]} links={[...new Set(data.edges.map((e) => e.type))]} />
    </div>
  );
}

function Legend({ types, links }: { types: string[]; links: string[] }) {
  return (
    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600 dark:text-slate-400">
      {types.map((t) => (
        <span key={t} className="flex items-center gap-1">
          <span className="inline-block h-3 w-3 rounded-full" style={{ background: NODE_COLORS[t] ?? "#64748b" }} />
          {t}
        </span>
      ))}
      <span className="flex items-center gap-1"><span className="inline-block h-3 w-3 rounded-full border-2 border-red-600" />flagged</span>
      {links.map((t) => (
        <span key={t} className="flex items-center gap-1">
          <span className="inline-block h-1 w-4 rounded" style={{ background: EDGE_COLORS[t] ?? OTHER_EDGE }} />
          {t.toLowerCase().replaceAll("_", " ")}
        </span>
      ))}
      <span>· bigger account = more risk · hover a link to read it</span>
    </div>
  );
}

export function NodeDetails({ node }: { node: GraphNode | null }) {
  if (!node) return <p className="text-sm text-slate-500">Click a node to see its details.</p>;
  const entries = Object.entries(node.props).filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && !v.length));
  return (
    <div className="text-sm">
      <div className="mb-2 font-semibold">{node.label}: {node.caption}</div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
        {entries.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-slate-500">{k}</dt>
            <dd className="break-words">{Array.isArray(v) ? v.join(" | ") : typeof v === "number" ? +v.toFixed(4) : String(v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
