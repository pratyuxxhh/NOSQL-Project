import { useEffect, useState } from "react";
import { setToken, useLoggedIn } from "./api";
import Login from "./components/Login";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import Alerts from "./pages/Alerts";
import FullGraph from "./pages/FullGraph";
import PathFinder from "./pages/PathFinder";
import Rings from "./pages/Rings";
import RulesVsGraph from "./pages/RulesVsGraph";

const NAV = [
  { to: "/rings", label: "Rings & Graph" },
  { to: "/full-graph", label: "Full Graph" },
  { to: "/paths", label: "Path Finder" },
  { to: "/alerts", label: "Alerts" },
  { to: "/rules-vs-graph", label: "Rules vs Graph" },
];

export default function App() {
  const [dark, setDark] = useState(() => window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  if (!useLoggedIn()) return <Login />;

  return (
    <BrowserRouter>
      <div className="min-h-screen md:flex">
        <aside className="border-b border-slate-200 bg-white p-3 md:h-screen md:w-52 md:shrink-0 md:border-r md:border-b-0 dark:border-slate-800 dark:bg-slate-900">
          <div className="px-2 text-lg font-bold">FraudMesh</div>
          <div className="mb-3 px-2 text-xs text-slate-500">Fraud rings with Neo4j</div>
          <nav className="flex gap-1 overflow-x-auto md:block">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `block rounded-md px-3 py-1.5 text-sm whitespace-nowrap ${isActive ? "bg-blue-600 text-white" : "hover:bg-slate-100 dark:hover:bg-slate-800"}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <button className="mt-3 ml-2 text-xs text-slate-500 underline" onClick={() => setDark(!dark)}>
            {dark ? "Light mode" : "Dark mode"}
          </button>
          <button className="mt-3 ml-3 text-xs text-slate-500 underline" onClick={() => setToken(null)}>
            Log out
          </button>
        </aside>
        <main className="min-w-0 flex-1 p-4 md:p-6">
          <Routes>
            <Route path="/rings" element={<Rings />} />
            <Route path="/full-graph" element={<FullGraph />} />
            <Route path="/paths" element={<PathFinder />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/rules-vs-graph" element={<RulesVsGraph />} />
            <Route path="*" element={<Navigate to="/rings" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
