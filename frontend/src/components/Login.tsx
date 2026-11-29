import { useState, type FormEvent } from "react";
import { api, setToken } from "../api";
import { Button, Card, ErrorBox, inputClass } from "./ui";

/** Shown instead of the whole dashboard until the user logs in. */
export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ token: string }>("/api/login", { method: "POST", body: JSON.stringify({ username, password }) });
      setToken(r.token);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto mt-20 max-w-sm px-4">
      <div className="mb-4 text-center">
        <div className="text-2xl font-bold">FraudMesh</div>
        <div className="text-sm text-slate-500">Fraud rings with Neo4j</div>
      </div>
      <Card title="Log in">
        <form onSubmit={submit} className="flex flex-col gap-3">
          <ErrorBox error={error} />
          <label className="flex flex-col gap-1 text-sm">
            Username
            <input className={inputClass} autoComplete="username" required value={username} onChange={(e) => setUsername(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Password
            <input className={inputClass} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <Button type="submit" disabled={busy}>{busy ? "Logging in…" : "Log in"}</Button>
        </form>
      </Card>
    </div>
  );
}
