import { useMemo, useState, type FormEvent } from "react";
import { api, type GraphData } from "../api";
import { GraphView } from "../components/GraphView";
import { Button, Card, ErrorBox, inputClass, PageHeader } from "../components/ui";

interface PathResult extends Partial<GraphData> {
  found: boolean;
  hops?: number;
  text?: string;
}

const EXAMPLES = [
  ["F02", "F05", "same phone handset"],
  ["T01", "T05", "transitive ring"],
  ["R01", "R03", "money circle"],
  ["L01", "L05", "money passed along a chain"],
  ["M02", "M04", "both send money to M01"],
  ["A05", "A06", "a family (not fraud)"],
];

export default function PathFinder() {
  const [from, setFrom] = useState("F02");
  const [to, setTo] = useState("F05");
  const [result, setResult] = useState<PathResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const find = async (a: string, b: string) => {
    setFrom(a);
    setTo(b);
    try {
      setResult(await api<PathResult>(`/api/path?from=${encodeURIComponent(a)}&to=${encodeURIComponent(b)}`));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void find(from.trim(), to.trim());
  };

  const highlight = useMemo(
    () => new Set(result?.nodes ? [...result.nodes.map((n) => n.id), ...(result.edges ?? []).map((e) => e.id)] : []),
    [result],
  );

  return (
    <>
      <PageHeader title="Path Finder" subtitle="How are two accounts connected? Neo4j's shortestPath() walks devices, cards, addresses, phones and transfers" />
      <Card>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <label className="text-sm">From<input className={`${inputClass} mt-1 block`} value={from} onChange={(e) => setFrom(e.target.value)} required /></label>
          <label className="text-sm">To<input className={`${inputClass} mt-1 block`} value={to} onChange={(e) => setTo(e.target.value)} required /></label>
          <Button type="submit">Find path</Button>
        </form>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          Try:
          {EXAMPLES.map(([a, b, why]) => (
            <button key={a + b} onClick={() => find(a, b)} className="rounded border border-slate-300 px-2 py-0.5 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              {a} → {b} <span className="text-slate-500">({why})</span>
            </button>
          ))}
        </div>
      </Card>
      <ErrorBox error={error} />
      {result && !result.found && <p className="mt-4 text-sm">No connection found within 10 hops.</p>}
      {result?.found && result.nodes && result.edges && (
        <Card className="mt-4" title={`Connected in ${result.hops} hops`}>
          <p className="mb-3 font-mono text-sm break-words">{result.text}</p>
          <GraphView data={{ nodes: result.nodes, edges: result.edges }} highlight={highlight} layout="breadthfirst" height={360} />
        </Card>
      )}
    </>
  );
}
