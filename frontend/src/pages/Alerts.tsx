import { useState } from "react";
import { api, useApi } from "../api";
import { Badge, Button, Card, ErrorBox, inputClass, Loading, PageHeader, Table, Td } from "../components/ui";

interface Alert {
  id: string;
  type: string;
  severity: string;
  status: string;
  subject: string;
  message: string;
}

const TYPES = ["", "RING_DETECTED", "LINKED_TO_FRAUD", "RULE_HIT"];

export default function Alerts() {
  const [status, setStatus] = useState("OPEN");
  const [type, setType] = useState("");
  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (type) query.set("type", type);
  const { data, error, reload } = useApi<Alert[]>(`/api/alerts?${query}`);

  const setAlertStatus = async (id: string, next: string) => {
    await api(`/api/alerts/${id}`, { method: "PATCH", body: JSON.stringify({ status: next }) });
    await reload();
  };

  return (
    <>
      <PageHeader title="Alerts" subtitle="Created by Cypher (cypher/06_alerts.cypher) from rule hits, detected rings and propagated risk" />
      <Card
        title={data ? `${data.length} alerts` : "Alerts"}
        actions={
          <div className="flex gap-2">
            <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="OPEN">Open</option>
              <option value="RESOLVED">Resolved</option>
              <option value="">Any status</option>
            </select>
            <select className={inputClass} value={type} onChange={(e) => setType(e.target.value)}>
              {TYPES.map((t) => <option key={t} value={t}>{t ? t.replaceAll("_", " ") : "Any type"}</option>)}
            </select>
          </div>
        }
      >
        <ErrorBox error={error} />
        {!data ? <Loading /> : (
          <Table head={["Severity", "Type", "About", "What happened", "Status", ""]}>
            {data.map((a) => (
              <tr key={a.id}>
                <Td><Badge value={a.severity} /></Td>
                <Td className="text-xs whitespace-nowrap">{a.type.replaceAll("_", " ")}</Td>
                <Td className="font-mono text-xs">{a.subject}</Td>
                <Td className="text-xs">{a.message}</Td>
                <Td><Badge value={a.status} /></Td>
                <Td>
                  <Button variant="secondary" onClick={() => setAlertStatus(a.id, a.status === "OPEN" ? "RESOLVED" : "OPEN")}>
                    {a.status === "OPEN" ? "Resolve" : "Reopen"}
                  </Button>
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
