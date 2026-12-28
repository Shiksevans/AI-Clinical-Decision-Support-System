import { useEffect, useState } from "react";
import {
  Activity,
  Users,
  Bell,
  ScanLine,
  RefreshCw,
  HeartPulse,
  LayoutDashboard,
  List,
  Server,
  ArrowUpRight,
  Search,
  CircleDot,
  ChartColumn,
} from "lucide-react";

type Summary = {
  generated_at: string;
  simulation_only: boolean;
  patients: { active: number; total: number };
  observations_last_24h: number;
  observations_total: number;
  alerts: {
    by_status: Record<string, number>;
    open_by_severity: Record<string, number>;
    total: number;
  };
  news2_by_score: Record<string, number>;
  ai_total: number;
  ai_flagged: number;
  ai_unflagged: number;
  guideline_records: number;
};
type Row = {
  observation_id: string;
  patient_id: string;
  recorded_at: string;
  alert_count: number;
  news2_count: number;
  ai_count: number;
  latest_ai_flagged: boolean | null;
};
type Status = { database: string; ai: string };
type Data = { summary: Summary; rows: Row[]; status: Status | null };
const tabs = ["Overview", "Activity", "System"];
const icons = [LayoutDashboard, List, Server];
const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
const date = (s: string) =>
  new Date(s).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const res = await fetch("/api/dashboard/" + path, {
    signal,
    cache: "no-store",
  });
  if (!res.ok) throw Error(String(res.status));
  return res.json();
}

function Overview({ s }: { s: Summary }) {
  const severity = Object.entries(s.alerts.open_by_severity);
  const open = sum(severity.map(([, n]) => n));
  const scores = s.news2_by_score;
  const bins = Array.from({ length: 11 }, (_, i) =>
    i === 10
      ? sum(
          Object.entries(scores)
            .filter(([k]) => +k >= 10)
            .map(([, n]) => n),
        )
      : (scores[i] ?? 0),
  );
  const pct = s.ai_total ? (100 * s.ai_flagged) / s.ai_total : 0;
  const cards = [
    {
      name: "Active patients",
      v: s.patients.active,
      sub: s.patients.total + " registered",
      Icon: Users,
    },
    {
      name: "Observations",
      v: s.observations_last_24h,
      sub: "Last 24 hours",
      Icon: Activity,
    },
    {
      name: "Open alerts",
      v: open,
      sub: (s.alerts.open_by_severity.HIGH ?? 0) + " high priority",
      Icon: Bell,
    },
    {
      name: "AI flags",
      v: s.ai_flagged,
      sub: s.ai_total + " assessments",
      Icon: ScanLine,
    },
  ];
  return (
    <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map(({ name, v, sub, Icon }) => (
          <article key={name}>
            <div className="metric">
              <Icon size={21} />
              {name}
            </div>
            <strong>{v}</strong>
            <small>{sub}</small>
          </article>
        ))}
      </div>
      <div className="charts">
        <section>
          <h2>
            <ChartColumn />
            NEWS2 score distribution
          </h2>
          <p>{sum(bins)} saved assessments · All versions</p>
          <div className="plot">
            {bins.map((n, i) => (
              <div key={i} className="bar">
                <b>{n || ""}</b>
                <i
                  style={{
                    height: Math.max(1, (n / Math.max(1, ...bins)) * 123),
                  }}
                />
                <small>{i === 10 ? "10+" : i}</small>
              </div>
            ))}
          </div>
        </section>
        <section>
          <h2>
            <CircleDot />
            AI assessments
          </h2>
          <p>All model versions</p>
          <div className="split">
            <div
              className="ring"
              style={{
                background: s.ai_total
                  ? "conic-gradient(#b59aff " + pct + "%, #35d8be 0)"
                  : "#293a53",
              }}
            >
              <div>
                <strong>{s.ai_total}</strong>
                <small>Total</small>
              </div>
            </div>
            <div className="legend">
              <span>
                Flagged <b>{s.ai_flagged}</b>
              </span>
              <span>
                Unflagged <b>{s.ai_unflagged}</b>
              </span>
            </div>
          </div>
        </section>
      </div>
    </>
  );
}

function Feed({
  rows,
  all,
  expand,
}: {
  rows: Row[];
  all: boolean;
  expand: () => void;
}) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All results");
  const visible = all
    ? rows.filter(
        (r) =>
          (r.patient_id + " " + r.observation_id).includes(
            query.toLowerCase().trim(),
          ) &&
          (filter === "All results" ||
            filter ===
              (r.latest_ai_flagged === null
                ? "Unscored"
                : r.latest_ai_flagged
                  ? "Flagged"
                  : "Unflagged")),
      )
    : rows.slice(0, 5);
  return (
    <section className="feed">
      <div className="flex justify-between items-center gap-2">
        <h2>
          <Activity />
          Recent observations
        </h2>
        {!all && (
          <button onClick={expand}>
            View more <ArrowUpRight size={16} />
          </button>
        )}
      </div>
      {all && (
        <>
          <p>Search the 50 most recent observations by full or partial ID.</p>
          <div className="filters">
            <label>
              <Search size={17} />
              <input
                aria-label="Search IDs"
                placeholder="Patient or observation ID"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <select
              aria-label="Latest AI result"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              {["All results", "Flagged", "Unflagged", "Unscored"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
        </>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Patient ID",
                "Recorded",
                "Alerts",
                "NEWS2 records",
                "Latest AI result",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => (
              <tr key={r.observation_id}>
                <td>
                  <details>
                    <summary>{r.patient_id.slice(0, 8).toUpperCase()}</summary>
                    Patient
                    <br />
                    {r.patient_id}
                    <br />
                    Observation
                    <br />
                    {r.observation_id}
                  </details>
                </td>
                <td>{date(r.recorded_at)}</td>
                <td>{r.alert_count}</td>
                <td>{r.news2_count}</td>
                <td>
                  {r.latest_ai_flagged === null ? (
                    "Unscored"
                  ) : (
                    <em className={r.latest_ai_flagged ? "flag" : ""}>
                      {r.latest_ai_flagged ? "Flagged" : "Unflagged"}
                    </em>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!visible.length && (
        <p className="py-6 text-center">
          {rows.length
            ? "No matching observations"
            : "No observations recorded yet"}
        </p>
      )}
    </section>
  );
}

export default function App() {
  const [tab, setTab] = useState(0);
  const [data, setData] = useState<Data | null>(null);
  const [state, setState] = useState("loading");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    const timeout = setTimeout(() => controller.abort(), 15000);
    let active = true;
    Promise.all([
      get<Summary>("summary", signal),
      get<Row[]>("activity?limit=50", signal),
      get<Status>("status", signal).catch(() => null),
    ])
      .then(([summary, rows, status]) => {
        if (!summary.simulation_only || !Array.isArray(rows)) throw Error();
        if (active) {
          setData({ summary, rows, status });
          setState("ready");
        }
      })
      .catch(() => {
        if (active) setState("error");
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [refresh]);
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="logo">
            <HeartPulse size={31} />
            WardLight <span>AI</span>
          </div>
          <nav>
            {tabs.map((name, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={name}
                  aria-pressed={tab === i}
                  onClick={() => setTab(i)}
                >
                  <Icon size={17} />
                  {name}
                </button>
              );
            })}
          </nav>
          <small className="demo">Simulation only</small>
        </div>
      </header>
      <main className="wrap">
        <div className="heading">
          <div>
            <h1>
              {["Ward overview", "Observation activity", "System status"][tab]}
            </h1>
            <p>
              {data
                ? "Snapshot · " +
                  date(data.summary.generated_at) +
                  " · Local time"
                : "Synthetic data only"}
            </p>
          </div>
          <button
            className="refresh"
            disabled={state === "loading"}
            onClick={() => {
              setState("loading");
              setRefresh((n) => n + 1);
            }}
          >
            <RefreshCw size={16} />
            {state === "loading" ? "Loading" : "Refresh"}
          </button>
        </div>
        {state === "error" && (
          <section role="alert">
            {data
              ? "Refresh failed. Showing the previous snapshot."
              : "Dashboard unavailable. Start FastAPI on port 8000 and refresh."}
          </section>
        )}
        {data && (
          <>
            {tab === 0 && <Overview s={data.summary} />}
            {tab !== 2 ? (
              <Feed rows={data.rows} all={tab === 1} expand={() => setTab(1)} />
            ) : (
              <section>
                <h2>
                  <Server />
                  Dependencies and records
                </h2>
                {Object.entries({
                  Database: data.status?.database ?? "Unknown",
                  "AI model": data.status?.ai ?? "Unknown",
                  "Guideline records": data.summary.guideline_records,
                  "All observations": data.summary.observations_total,
                  ...data.summary.alerts.by_status,
                }).map(([k, v]) => (
                  <div className="line" key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ))}
              </section>
            )}
          </>
        )}
        <footer>
          WardLight AI · Synthetic observations only · Not for clinical use
        </footer>
      </main>
    </>
  );
}
