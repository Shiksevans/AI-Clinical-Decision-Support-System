import Diagnostics from "./Diagnostics"
import {FlaskConical as DxIcon} from "lucide-react"
import MedicationFlow from "./MedicationFlow"
import {Pill as MedIcon} from "lucide-react"
import Wards from "./Wards"
import {Hospital as WardIcon,BedDouble as AdmissionIcon} from "lucide-react"
import PatientProfile from "./PatientProfile";
import { directoryUrl } from "./patientRoute";
import RegisterPatient from "./RegisterPatient";
import { UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import {
  Menu,
  PanelLeft,
  Moon,
  Sun,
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
const tabs = ["Overview", "Observations", "System", "Patients", "Alerts", "Wards & Units", "Admissions", "Medications", "Lab & Radiology"];
const icons = [LayoutDashboard, List, Server, Users, Bell, WardIcon, AdmissionIcon, MedIcon, DxIcon];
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
  const [selected, select] = useState<number | null>(null);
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
          <p aria-live="polite">
            {selected === null
              ? sum(bins) + " saved assessments · All versions"
              : "Score " +
                (selected === 10 ? "10+" : selected) +
                " · " +
                bins[selected] +
                " assessments"}
          </p>
          <div className="plot">
            {bins.map((n, i) => (
              <button
                key={i}
                className="bar"
                aria-label={
                  "Score " + (i === 10 ? "10+" : i) + ", " + n + " assessments"
                }
                aria-pressed={selected === i}
                onClick={() => select(selected === i ? null : i)}
              >
                <b>{n || ""}</b>
                <i
                  style={{
                    height: Math.max(1, (n / Math.max(1, ...bins)) * 123),
                  }}
                />
                <small>{i === 10 ? "10+" : i}</small>
              </button>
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

type Patient = {
  id: string;
  full_name: string;
  age: number;
  medical_record_number: string;
  is_active: boolean;
};
type Page = { patients: Patient[]; total: number; has_next: boolean };

function Directory({
  query,
  refresh,
  reload,
}: {
  query: string;
  refresh: number;
  reload: () => void;
}) {
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{ key: string; data: Page | null }>();
  const key = query + "|" + page + "|" + refresh;
  useEffect(() => {
    const ctrl = new AbortController();
    const id = setTimeout(async () => {
      try {
        const res = await fetch(directoryUrl(query, page), {
          signal: ctrl.signal,
        });
        if (!res.ok) throw Error();
        const data: Page = await res.json();
        if (!Array.isArray(data.patients)) throw Error();
        if (!ctrl.signal.aborted) setResult({ key, data });
      } catch {
        if (!ctrl.signal.aborted) setResult({ key, data: null });
      }
    }, 250);
    return () => {
      clearTimeout(id);
      ctrl.abort();
    };
  }, [page, query, key]);
  if (result?.key !== key) return <section>Searching patients…</section>;
  const data = result.data;
  if (!data)
    return (
      <section role="alert">
        Patient directory unavailable. Check FastAPI and refresh.
      </section>
    );
  return (
    <section>
      <h2>
        <Users />
        Patient directory
      </h2>
      <p>
        {data.total} {data.total === 1 ? "result" : "results"} · Page {page}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Patient</th>
              <th>Medical record</th>
              <th>Age</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {data.patients.map((p) => (
              <tr key={p.id}>
                <td>
                  <PatientProfile
                    reload={reload}
                    id={p.id}
                    name={p.full_name}
                  />
                </td>
                <td>{p.medical_record_number}</td>
                <td>{p.age === 0 ? "Under 1 year" : p.age}</td>
                <td>{p.is_active ? "Active" : "Inactive"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!data.patients.length && (
        <p>No matches. Try a surname or medical record number.</p>
      )}
      <div className="flex gap-4 mt-5">
        <button disabled={page === 1} onClick={() => setPage(page - 1)}>
          Previous
        </button>
        <button disabled={!data.has_next} onClick={() => setPage(page + 1)}>
          Next
        </button>
      </div>
    </section>
  );
}

export default function App() {
  const [register, setRegister] = useState(false);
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
  const [light, setLight] = useState(
    () => localStorage.getItem("wl-theme") === "light",
  );
  const [compact, setCompact] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [query, setQuery] = useState("");
  const [auto, setAuto] = useState(true);
  useEffect(() => {
    if (!auto) return;
    const timer = setInterval(() => {
      if (!document.hidden && !document.querySelector("dialog[open]"))
        setRefresh((n) => n + 1);
    }, 60000);
    return () => clearInterval(timer);
  }, [auto]);
  const count = data
    ? sum(Object.values(data.summary.alerts.open_by_severity))
    : null;
  const [registeredMRN,setRegisteredMRN]=useState("");
  function go(i: number) {
    setRegisteredMRN("");
    setTab(i);
    setMobile(false);
    if (i !== 3) setQuery("");
  }
  return (
    <div
      className={
        "shell " +
        (light ? "light " : "") +
        (compact ? "compact " : "") +
        (mobile ? "mobile" : "")
      }
      onKeyDown={(e) => {
        if (e.key === "Escape") setMobile(false);
      }}
    >
      {mobile && (
        <button
          className="veil"
          aria-label="Close navigation"
          onClick={() => setMobile(false)}
        />
      )}
      <aside>
        <div className="logo">
          <HeartPulse size={32} />
          <span>
            WardLight <b>AI</b>
          </span>
        </div>
        <nav>
          <small>WORKSPACE</small>
          {[0, 7, 8, 5, 6, 3, 1, 4, 2].map((i) => {
            const Icon = icons[i];
            return (
              <button
                key={i}
                title={tabs[i]}
                aria-label={tabs[i]}
                aria-pressed={tab === i}
                onClick={() => go(i)}
              >
                <Icon size={19} />
                <span>{tabs[i]}</span>
                {i === 4 && count !== null && <b>{count}</b>}
              </button>
            );
          })}
          <button
            title="Register patient"
            aria-label="Register patient"
            onClick={() => {
              setMobile(false);
              setRegister(true);
            }}
          >
            <UserPlus size={19} />
            <span>Register patient</span>
          </button>
        </nav>
        <div className="profile">
          <b>ES</b>
          <div>
            Evans Shikutwa<p>Demo profile</p>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <div className="wrap top">
            <button
              className="desktop"
              aria-label="Toggle sidebar"
              onClick={() => setCompact(!compact)}
            >
              <PanelLeft size={20} />
            </button>
            <button
              className="menu"
              aria-label="Menu"
              onClick={() => setMobile(true)}
            >
              <Menu size={20} />
            </button>
            <label className="global">
              <Search size={18} />
              <input
                aria-label="Search patients"
                value={query}
                placeholder="Search patients by name or MRN"
                onFocus={() => go(3)}
                onChange={(e) => {
                  go(3);
                  setQuery(e.target.value);
                }}
              />
            </label>
            <small className="demo">Simulation only</small>
            <button
              aria-label="Toggle theme"
              onClick={() => {
                localStorage.setItem("wl-theme", light ? "dark" : "light");
                setLight(!light);
              }}
            >
              {light ? <Moon size={20} /> : <Sun size={20} />}
            </button>
            <button
              className="notify"
              aria-label="View open alerts"
              onClick={() => go(4)}
            >
              <Bell size={21} />
              {count !== null && <b>{count}</b>}
            </button>
          </div>
        </header>
        <main className="wrap">
          <div className="heading">
            <div>
              <h1>
                {
                  [
                    "Ward overview",
                    "Observation activity",
                    "System status",
                    "Patients",
                    "Alert centre", "Wards & Units", "Admissions", "Medications", "Lab & Radiology",
                  ][tab]
                }
              </h1>
              <p>
                {data
                  ? "Snapshot · " +
                    date(data.summary.generated_at) +
                    " · Local time"
                  : "Synthetic data only"}
              </p>
            </div>
            {(tab === 0 || tab === 3) && (
              <button
                className="primary start"
                onClick={() => setRegister(true)}
              >
                <UserPlus size={17} />
                Add patient
              </button>
            )}
            <button
              className="auto"
              aria-pressed={auto}
              onClick={() => setAuto(!auto)}
            >
              <span /> {auto ? "Auto · 60s" : "Auto off"}
            </button>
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
          {tab === 0 && <button className="wshortcut" onClick={()=>go(5)}><WardIcon size={18}/> Wards &amp; Units →</button>}
          {tab===8&&<Diagnostics/>}
          {tab===7&&<MedicationFlow refresh={refresh}/>}
          {(tab===5||tab===6)&&<Wards registered={registeredMRN} key={tab+registeredMRN} admissions={tab===6} refresh={refresh}/>}
          {tab === 3 && (
            <Directory
              reload={() => setRefresh((n) => n + 1)}
              key={query}
              query={query}
              refresh={refresh}
            />
          )}
          {data && tab === 4 && (
            <section>
              <h2>
                <Bell />
                {count} open alerts
              </h2>
              <p>Open alerts by severity</p>
              {Object.entries(data.summary.alerts.open_by_severity).map(
                ([k, v]) => (
                  <div className="line" key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ),
              )}
              <h2 className="mt-6">All alert statuses</h2>
              {Object.entries(data.summary.alerts.by_status).map(([k, v]) => (
                <div className="line" key={k}>
                  {k}
                  <b>{v}</b>
                </div>
              ))}
            </section>
          )}
          {data && tab < 3 && (
            <>
              {tab === 0 && <Overview s={data.summary} />}
              {tab !== 2 ? (
                <Feed
                  rows={data.rows}
                  all={tab === 1}
                  expand={() => setTab(1)}
                />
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
          {register && (
            <RegisterPatient
              close={() => setRegister(false)}
              registered={(mrn) => {
                go(6);
                setRegisteredMRN(mrn);
                setRefresh((n) => n + 1);
              }}
            />
          )}
          <footer>
            WardLight AI · Synthetic observations only · Not for clinical use
          </footer>
        </main>
      </div>
    </div>
  );
}
