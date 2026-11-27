import { useState, type FormEvent } from "react";
import { api, useApi, type GraphData, type GraphNode } from "../api";
import { GraphView, NodeDetails } from "../components/GraphView";
import { Badge, Button, Card, ErrorBox, inputClass, Loading, PageHeader, pct, Table, Td } from "../components/ui";

interface Ring {
  id: string;
  size: number;
  known_fraud: number;
  hub: string;
  accounts: string[];
}
interface RiskRow {
  account: string;
  risk: number;
  caught_by_rules: boolean;
  why: string;
}

export default function Rings() {
  const rings = useApi<Ring[]>("/api/rings");
  const risk = useApi<RiskRow[]>("/api/risk");
  const [title, setTitle] = useState("");
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [account, setAccount] = useState("");
  const [error, setError] = useState<string | null>(null);

  const showRing = async (ring: Ring) => {
    const r = await api<{ graph: GraphData }>(`/api/rings/${ring.id}`);
    setTitle(`${ring.id}: ${ring.size} accounts linked by SHARED_* relationships`);
    setGraph(r.graph);
    setSelected(null);
  };

  const showAccount = async (id: string) => {
    try {
      setGraph(await api<GraphData>(`/api/graph/${encodeURIComponent(id)}`));
      setTitle(`Everything within 2 hops of ${id}`);
      setSelected(null);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (account.trim()) void showAccount(account.trim());
  };

  return (
    <>
      <PageHeader
        title="Rings & Graph"
        subtitle="Rings found by Neo4j Graph Data Science (connected components + PageRank), and risk spread from known fraud"
      />
      <ErrorBox error={rings.error ?? error} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Detected rings">
          {!rings.data ? <Loading /> : (
            <Table head={["Ring", "Accounts", "Known fraud", "Hub (PageRank)", ""]}>
              {rings.data.map((r) => (
                <tr key={r.id}>
                  <Td className="font-mono">{r.id}</Td>
                  <Td className="font-mono text-xs">{r.accounts.join(", ")}</Td>
                  <Td>{r.known_fraud ? <Badge value="CRITICAL" /> : "–"}</Td>
                  <Td className="font-mono">{r.hub}</Td>
                  <Td><Button variant="secondary" onClick={() => showRing(r)}>Show</Button></Td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
        <Card title="Risk spread from known fraud (risk ≥ 0.3)">
          {!risk.data ? <Loading /> : (
            <Table head={["Account", "Risk", "Rules caught it?", "Why"]}>
              {risk.data.map((r) => (
                <tr key={r.account}>
                  <Td>
                    <button className="font-mono text-blue-600 hover:underline dark:text-blue-400" onClick={() => showAccount(r.account)}>
                      {r.account}
                    </button>
                  </Td>
                  <Td className="tabular-nums">{pct(r.risk)}</Td>
                  <Td>{r.caught_by_rules ? "yes" : <b>no</b>}</Td>
                  <Td className="font-mono text-xs">{r.why}</Td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      </div>

      <Card
        className="mt-4"
        title={title || "Graph"}
        actions={
          <form onSubmit={submit} className="flex gap-2">
            <input className={inputClass} placeholder="Account, e.g. F02 or A05" value={account} onChange={(e) => setAccount(e.target.value)} />
            <Button type="submit">Show neighbourhood</Button>
          </form>
        }
      >
        {graph ? (
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <GraphView data={graph} onSelect={setSelected} height={480} />
            </div>
            <NodeDetails node={selected} />
          </div>
        ) : (
          <p className="text-sm text-slate-500">Pick a ring, click an account in the risk table, or type an account ID.</p>
        )}
      </Card>
    </>
  );
}
