import { useState } from "react";
import { useApi, type GraphData, type GraphNode } from "../api";
import { GraphView, NodeDetails } from "../components/GraphView";
import { Card, ErrorBox, Loading, PageHeader } from "../components/ui";

const VIEWS = {
  accounts: "Accounts and the links between them (shared device / card / address / phone, money transfers)",
  everything: "Every node: users, accounts, devices, cards, addresses, phones, merchants and rings (individual transactions hidden)",
};

export default function FullGraph() {
  const [view, setView] = useState<keyof typeof VIEWS>("accounts");
  const { data, error } = useApi<GraphData>(`/api/graph-all?view=${view}`);
  const [selected, setSelected] = useState<GraphNode | null>(null);

  return (
    <>
      <PageHeader title="Full Graph" subtitle="The whole database at once. Scroll to zoom, drag to move, click a node for details." />
      <div className="mb-3 flex flex-wrap gap-2">
        {(Object.keys(VIEWS) as (keyof typeof VIEWS)[]).map((v) => (
          <button
            key={v}
            onClick={() => { setView(v); setSelected(null); }}
            className={`rounded-md px-3 py-1.5 text-sm ${view === v ? "bg-blue-600 text-white" : "border border-slate-300 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"}`}
          >
            {v === "accounts" ? "Accounts only" : "Everything"}
          </button>
        ))}
      </div>
      <ErrorBox error={error} />
      <Card title={data ? `${data.nodes.length} nodes, ${data.edges.length} relationships` : "Loading"}>
        <p className="mb-3 text-sm text-slate-500">{VIEWS[view]}</p>
        {!data ? <Loading /> : (
          <div className="grid gap-4 lg:grid-cols-4">
            <div className="lg:col-span-3">
              <GraphView data={data} onSelect={setSelected} height={680} />
            </div>
            <NodeDetails node={selected} />
          </div>
        )}
      </Card>
    </>
  );
}
