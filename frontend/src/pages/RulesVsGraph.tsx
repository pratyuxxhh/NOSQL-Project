import { useApi } from "../api";
import { Card, ErrorBox, Kpi, Loading, PageHeader } from "../components/ui";

interface Side {
  accounts: string[];
  real_fraud: string[];
}
interface Comparison {
  rules: Side;
  graph: Side;
  only_graph: string[];
  only_rules: string[];
  missed: string[];
  rules_explained: string;
  graph_explained: string;
}

function Ids({ ids }: { ids: string[] }) {
  return <p className="mt-2 font-mono text-xs break-words text-slate-600 dark:text-slate-400">{ids.join(", ") || "none"}</p>;
}

export default function RulesVsGraph() {
  const { data, error } = useApi<Comparison>("/api/comparison");
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <PageHeader
        title="Rules vs Graph"
        subtitle="Which suspicious accounts does each approach find? Accounts already flagged as fraud are left out."
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Rules (the existing method)">
          <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">{data.rules_explained}</p>
          <div className="grid grid-cols-2 gap-3">
            <Kpi label="Accounts flagged" value={data.rules.accounts.length} />
            <Kpi label="Really in a ring" value={data.rules.real_fraud.length} tone="warning" />
          </div>
          <Ids ids={data.rules.accounts} />
        </Card>
        <Card title="Graph (Neo4j)">
          <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">{data.graph_explained}</p>
          <div className="grid grid-cols-2 gap-3">
            <Kpi label="Accounts flagged" value={data.graph.accounts.length} />
            <Kpi label="Really in a ring" value={data.graph.real_fraud.length} tone="danger" />
          </div>
          <Ids ids={data.graph.accounts} />
        </Card>
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Card title="Found only by the graph">
          <p className="text-sm">Found through connections although no rule fired. Check this list for false alarms too.</p>
          <Ids ids={data.only_graph} />
        </Card>
        <Card title="Found only by the rules">
          <p className="text-sm">Mostly ordinary customers making one big or unusual purchase (false alarms).</p>
          <Ids ids={data.only_rules} />
        </Card>
      </div>
      <Card className="mt-4" title="Planted fraud that BOTH methods missed">
        <p className="text-sm">For example, money sent in a circle between accounts that share nothing.</p>
        <Ids ids={data.missed} />
      </Card>
    </>
  );
}
