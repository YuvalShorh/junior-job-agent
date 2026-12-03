import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL ?? (
  import.meta.env.DEV ? "http://127.0.0.1:8000" : ""
);

const seniorityOptions = ["Intern", "Junior", "Mid", "Senior", "Lead"];
const workModeOptions = ["Remote", "Hybrid", "On-site"];
const pageSize = 24;
const emptyFilters = { category: "", seniority: "", max_experience: "", work_mode: "", source: "" };
const views = [
  { id: "jobs", label: "משרות", icon: "briefcase" },
  { id: "saved", label: "שמורות", icon: "bookmark" },
  { id: "applications", label: "הגשות", icon: "clipboard" },
  { id: "insights", label: "נתונים", icon: "chart" },
];
const applicationLabels = { review: "לבדיקה", to_apply: "להגיש", applied: "הוגש", interview: "ראיון" };

const seniorityLabels = {
  Intern: "התמחות",
  Junior: "ג׳וניור",
  Mid: "ביניים",
  Senior: "סניור",
  Lead: "הובלה",
};

const workModeLabels = {
  Remote: "מרחוק",
  Hybrid: "היברידי",
  "On-site": "מהמשרד",
};

const sourceLabels = {
  telegram: "Telegram",
  whatsapp: "WhatsApp",
  "linkedin-alert": "LinkedIn",
  "job-site": "אתר דרושים",
};

function getSourceType(source) {
  return source?.split(":", 1)[0] || "manual";
}

function Icon({ name }) {
  const paths = {
    briefcase: "M4 7h16v12H4z M9 7V4h6v3 M4 12h16",
    spark: "M12 2l1.8 5.2L19 9l-5.2 1.8L12 16l-1.8-5.2L5 9l5.2-1.8z",
    building: "M5 21V4h10v17 M15 9h4v12 M8 8h4 M8 12h4 M8 16h4",
    code: "M8 9l-3 3 3 3 M16 9l3 3-3 3 M14 5l-4 14",
    search: "M11 4a7 7 0 100 14 7 7 0 000-14z M16 16l4 4",
    filter: "M4 5h16l-6 7v5l-4 2v-7z",
    pin: "M12 21s6-5.2 6-11a6 6 0 10-12 0c0 5.8 6 11 6 11z M12 8v4",
    clock: "M12 3a9 9 0 100 18 9 9 0 000-18z M12 7v5l3 2",
    link: "M10 13a5 5 0 007 0l2-2a5 5 0 00-7-7l-1 1 M14 11a5 5 0 00-7 0l-2 2a5 5 0 007 7l1-1",
    bookmark: "M6 4h12v17l-6-4-6 4Z",
    clipboard: "M8 5H5v16h14V5h-3 M8 3h8v5H8z M9 12h6 M9 16h6",
    chart: "M4 4v16h16 M9 16v-4 M14 16V8 M19 16V5",
  };

  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}

function buildQuery(filters) {
  const params = new URLSearchParams();

  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "" && value !== null && value !== undefined) {
      params.set(key, value);
    }
  });

  return params.toString();
}

async function fetchJson(path, options) {
  const response = await fetch(`${API_URL}${path}`, options);

  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  return response.json();
}

function MetricCard({ icon, label, value, accent }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${accent}`}>
        <Icon name={icon} />
      </div>
      <div>
        <span>{label}</span>
        <strong>{value ?? "—"}</strong>
      </div>
    </article>
  );
}

function SelectField({ label, value, onChange, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      <div className="select-wrap">
        <select value={value} onChange={onChange}>
          {children}
        </select>
        <span className="chevron">⌄</span>
      </div>
    </label>
  );
}

function JobCard({ job, onTrack, pending }) {
  const sourceType = getSourceType(job.source);
  const date = job.created_at
    ? new Intl.DateTimeFormat("he-IL", {
        day: "2-digit",
        month: "short",
      }).format(new Date(job.created_at))
    : null;

  return (
    <article className="job-card">
      <div className="job-card-top">
        <div className="job-identity">
          <h3>{job.job_title || "משרה ללא כותרת"}</h3>
          <p className="company-name">{job.company || "חברה לא צוינה"}</p>
          <div className="job-kicker">
            {job.seniority && (
              <span className="soft-badge">
                {seniorityLabels[job.seniority] || job.seniority}
              </span>
            )}
          </div>
        </div>
        <button type="button" className="save-button" aria-pressed={job.is_saved}
          aria-label={job.is_saved ? "הסר משמורות" : "שמור משרה"} disabled={pending}
          onClick={() => onTrack(job, { is_saved: !job.is_saved })}><Icon name="bookmark" /></button>
      </div>

      <div className="job-meta">
        {job.location && (
          <span><Icon name="pin" />{job.location}</span>
        )}
        {job.experience_min !== null && <span>{job.experience_min === 0 ? "ללא ניסיון נדרש" : `${job.experience_min}+ שנות ניסיון`}</span>}
      </div>

      <div className="job-actions">
        {/^https?:\/\//i.test(job.job_url ?? "") && (
          <a className="apply-button" href={job.job_url} target="_blank" rel="noreferrer"><Icon name="link" />פתח מודעה</a>
        )}
        <select className="application-select" aria-label="סטטוס הגשה" value={job.application_status ?? ""}
          disabled={pending} onChange={(event) => onTrack(job, { application_status: event.target.value || null })}>
          <option value="">סטטוס הגשה</option>
          {Object.entries(applicationLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </div>
      <details className="job-details">
        <summary>פרטי המשרה</summary>
        <div className="job-meta">
          <span className={`source-badge source-${sourceType}`}>{sourceLabels[sourceType] || "מקור ידני"}</span>
          {job.category && <span>{job.category}</span>}
          {job.work_mode && <span>{workModeLabels[job.work_mode] || job.work_mode}</span>}
          {date && <span><Icon name="clock" />{date}</span>}
          {job.applied_at && <span>הוגש ב־{new Intl.DateTimeFormat("he-IL").format(new Date(job.applied_at))}</span>}
        </div>
        <div className="skills-row">
          {job.required_skills.map((skill) => (
            <span className="skill required" key={`r-${skill}`}>{skill}</span>
          ))}
          {job.preferred_skills.map((skill) => (
            <span className="skill preferred" key={`p-${skill}`}>{skill}</span>
          ))}
        </div>
      </details>
    </article>
  );
}

function SkeletonJobs() {
  return Array.from({ length: 4 }, (_, index) => (
    <div className="job-card skeleton-card" key={index}>
      <div className="skeleton line short" />
      <div className="skeleton line title" />
      <div className="skeleton line medium" />
      <div className="skeleton pills" />
    </div>
  ));
}

export default function App() {
  const [summary, setSummary] = useState(null);
  const [categories, setCategories] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [skills, setSkills] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filters, setFilters] = useState(emptyFilters);
  const [view, setView] = useState("jobs");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [page, setPage] = useState(0);
  const [pending, setPending] = useState(null);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    Promise.all([
      fetchJson("/analytics/summary"),
      fetchJson("/analytics/categories"),
    ])
      .then(([summaryData, categoryData]) => {
        setSummary(summaryData);
        setCategories(categoryData.filter((item) => item.category));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const options = { signal: controller.signal };
    const request = view === "insights"
      ? fetchJson(`/analytics/skills?${buildQuery(filters)}`, options)
        .then((data) => setSkills(data.skills.slice(0, 10)))
      : fetchJson(`/jobs?${buildQuery({
        ...(view === "jobs" ? { ...filters, search: search.trim() } : { collection: view }),
        limit: pageSize + 1,
        offset: page * pageSize,
      })}`, options).then(setJobs);
    request.catch(() => {
      if (!controller.signal.aborted) setError("טעינת הנתונים נכשלה. אפשר לנסות שוב.");
    })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [view, filters, search, page, revision]);

  const activeFilterCount = Object.values(filters).filter(Boolean).length;

  const maxCategoryCount = Math.max(
    1,
    ...categories.map((item) => item.job_count),
  );
  const maxSkillPercentage = Math.max(
    1,
    ...skills.map((item) => item.total_percentage),
  );

  function updateFilter(name, value) {
    setPage(0);
    setFilters((current) => ({ ...current, [name]: value }));
  }

  function resetFilters() {
    setFilters(emptyFilters);
    setSearch("");
    setPage(0);
  }

  function openView(nextView) {
    setView(nextView);
    setPage(0);
    window.scrollTo(0, 0);
  }

  async function trackJob(job, changes) {
    setPending(job.id);
    setError("");
    try {
      const tracking = await fetchJson(`/jobs/${job.id}/tracking`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });
      setJobs((current) => current.map((item) => item.id === job.id ? { ...item, ...tracking } : item));
      if ((view === "saved" && !tracking.is_saved) || (view === "applications" && !tracking.application_status)) {
        setRevision((current) => current + 1);
      }
    } catch {
      setError("השינוי לא נשמר. אפשר לנסות שוב.");
    } finally {
      setPending(null);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-mark"><Icon name="briefcase" /></div>
        <div className="brand-copy">
          <strong>לוח המשרות שלי</strong>
        </div>
        <nav className="board-nav" aria-label="ניווט בלוח המשרות">
          {views.map((item) => <button type="button" key={item.id} aria-current={view === item.id ? "page" : undefined}
            onClick={() => openView(item.id)}><Icon name={item.icon} />{item.label}</button>)}
        </nav>
      </header>

      <main className={view === "jobs" ? "board-search-layout" : undefined}>
        {view === "jobs" && <section className="filter-panel" aria-label="חיפוש וסינון">
          <div className="search-toolbar">
            <label className="field search-field">
              <div className="input-wrap">
                <Icon name="search" />
                <input type="search" aria-label="חיפוש משרות" maxLength={150} value={search}
                  onChange={(event) => { setSearch(event.target.value); setPage(0); }}
                  placeholder="תפקיד, חברה או טכנולוגיה" />
              </div>
            </label>
            <button className="filter-toggle" type="button" aria-expanded={filtersOpen} aria-controls="extra-filters"
              onClick={() => setFiltersOpen(!filtersOpen)}><Icon name="filter" />סינון {activeFilterCount || ""}</button>
          </div>
          <div className="quick-filters">
            {[["seniority", "Junior", "ג׳וניור"], ["seniority", "Intern", "סטודנט / התמחות"], ["max_experience", "2", "עד שנתיים"]].map(([key, value, label]) => (
              <button type="button" key={value} aria-pressed={filters[key] === value}
                onClick={() => updateFilter(key, filters[key] === value ? "" : value)}>{label}</button>
            ))}
            {(activeFilterCount > 0 || search) && <button className="text-button" type="button" onClick={resetFilters}>איפוס</button>}
          </div>
          {filtersOpen && <div className="filters-grid" id="extra-filters">

            <SelectField label="תחום" value={filters.category} onChange={(event) => updateFilter("category", event.target.value)}>
              <option value="">כל התחומים</option>
              {categories.map((item) => <option key={item.category} value={item.category}>{item.category}</option>)}
            </SelectField>

            <SelectField label="רמת ניסיון" value={filters.seniority} onChange={(event) => updateFilter("seniority", event.target.value)}>
              <option value="">כל הרמות</option>
              {seniorityOptions.map((value) => <option key={value} value={value}>{seniorityLabels[value]}</option>)}
            </SelectField>

            <SelectField label="ניסיון מקסימלי" value={filters.max_experience} onChange={(event) => updateFilter("max_experience", event.target.value)}>
              <option value="">ללא הגבלה</option>
              {[0, 1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} שנים</option>)}
            </SelectField>

            <SelectField label="אופן עבודה" value={filters.work_mode} onChange={(event) => updateFilter("work_mode", event.target.value)}>
              <option value="">הכול</option>
              {workModeOptions.map((value) => <option key={value} value={value}>{workModeLabels[value]}</option>)}
            </SelectField>

            <SelectField label="מקור" value={filters.source} onChange={(event) => updateFilter("source", event.target.value)}>
              <option value="">כל המקורות</option>
              <option value="telegram">Telegram</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="linkedin-alert">LinkedIn</option>
              <option value="job-site">אתרי דרושים</option>
            </SelectField>
          </div>}
        </section>}

        {error && (
          <section className="error-banner" role="alert">
            <strong>{error}</strong>
            <button type="button" className="text-button" onClick={() => setRevision((current) => current + 1)}>טעינה מחדש</button>
          </section>
        )}

        {view === "insights" && <>
        <h1 className="board-title">נתוני משרות</h1>
        <section className="metrics-grid" aria-label="נתוני מפתח">
          <MetricCard icon="briefcase" label="משרות שנאספו" value={summary?.total_jobs} accent="blue" />
          <MetricCard icon="spark" label="משרות כניסה" value={summary?.entry_level_jobs} accent="purple" />
          <MetricCard icon="code" label="טכנולוגיות שונות" value={summary?.unique_skills} accent="teal" />
          <MetricCard icon="building" label="חברות מגייסות" value={summary?.companies} accent="orange" />
        </section>
        <section className="insights-grid">
          <article className="panel chart-panel">
            <div className="section-heading">
              <div>
                <h2>התפלגות לפי תחום</h2>
                <p>איפה נמצאות רוב ההזדמנויות</p>
              </div>
            </div>
            <div className="bar-chart">
              {categories.map((item, index) => (
                <div className="bar-row" key={item.category}>
                  <div className="bar-label"><span>{item.category}</span><strong>{item.job_count}</strong></div>
                  <div className="bar-track">
                    <div className={`bar-fill shade-${(index % 4) + 1}`} style={{ width: `${(item.job_count / maxCategoryCount) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </article>

          <article className="panel chart-panel">
            <div className="section-heading">
              <div>
                <h2>הטכנולוגיות המבוקשות</h2>
                <p>אחוז מתוך המשרות המסוננות</p>
              </div>
            </div>
            <div className="skill-chart">
              {skills.map((skill) => (
                <div className="skill-bar" key={skill.skill}>
                  <div className="bar-label"><span>{skill.skill}</span><strong>{skill.total_percentage}%</strong></div>
                  <div className="bar-track segmented">
                    <div className="bar-fill required-part" style={{ width: `${(skill.required_percentage / maxSkillPercentage) * 100}%` }} />
                    <div className="bar-fill preferred-part" style={{ width: `${(skill.preferred_percentage / maxSkillPercentage) * 100}%` }} />
                  </div>
                </div>
              ))}
              <div className="legend">
                <span><i className="required-key" />חובה</span>
                <span><i className="preferred-key" />יתרון</span>
              </div>
            </div>
          </article>
        </section></>}

        {view !== "insights" && <section className="jobs-section">
          <div className="section-heading jobs-heading">
            <div>
              <h1 className="board-title">{view === "jobs" ? "משרות" : view === "saved" ? "משרות שמורות" : "מעקב הגשות"}</h1>
            </div>
            {loading && <span role="status">טוען משרות…</span>}
          </div>

          <div className="jobs-list">
            {loading ? (
              <SkeletonJobs />
            ) : jobs.length > 0 ? (
              jobs.slice(0, pageSize).map((job) => <JobCard job={job} onTrack={trackJob} pending={pending !== null} key={job.id} />)
            ) : (
              <div className="empty-state">
                <div className="empty-icon"><Icon name="search" /></div>
                <h3>{view === "jobs" ? "לא נמצאו משרות" : view === "saved" ? "עדיין אין משרות שמורות" : "עדיין אין הגשות במעקב"}</h3>
                <p>{view === "jobs" ? "נסה לשנות את החיפוש או את הסינון." : view === "saved" ? "לחץ על הסימנייה בכרטיס משרה כדי לשמור אותה." : "בחר סטטוס הגשה בכרטיס משרה כדי להוסיף אותה למעקב."}</p>
              </div>
            )}
          </div>
          {!loading && (page > 0 || jobs.length > pageSize) && <div className="pagination">
            <button type="button" disabled={page === 0} onClick={() => { setPage(page - 1); window.scrollTo(0, 0); }}>הקודם</button>
            <span>עמוד {page + 1}</span>
            <button type="button" disabled={jobs.length <= pageSize} onClick={() => { setPage(page + 1); window.scrollTo(0, 0); }}>הבא</button>
          </div>}
        </section>}
      </main>
    </div>
  );
}
