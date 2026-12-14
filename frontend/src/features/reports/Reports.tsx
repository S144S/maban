import { useEffect, useRef, useState } from "react";
import { ArrowDownLeft, ArrowUpLeft, ChartNoAxesCombined, Check, Download, RefreshCw, Sparkles, Wallet, ChevronLeft, ChevronRight, Users, ChevronDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useActiveFamily } from "../families/ActiveFamily";
import { api, ApiError, errorMessage } from "@/lib/http";
import type { Family } from "../families/api";
import { SmartAnalysisPage } from "./SmartAnalysisPage";
import { ReportRangeFilter, type ReportPeriod } from "./ReportRangeFilter";
import { WealthReport } from "./WealthReport";
import { CashflowChart } from "./CashflowChart";
import { TransactionDialog } from "./TransactionDialog";
import { TransactionActions } from "./TransactionActions";
import { incomeSourceLabels } from "../income/sources";
import { change, dateLabel, downloadDaily, expenseLabels, money, presetRange, share, type Entry, type Range, type Report } from "./model";
import "./reports.css";

const reportTabs = [{ id: "cashflow", label: "دخل‌وخرج" }, { id: "investments", label: "سرمایه" }, { id: "assets", label: "دارایی" }] as const;

export function Reports({ userId, managedFamilyId, portfolioLoading, analysis, onOpenAnalysis, onBack }: {
  userId: string; managedFamilyId: string | null; portfolioLoading: boolean; analysis: boolean; onOpenAnalysis: () => void; onBack: () => void;
}) {
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const [section, setSection] = useState<"cashflow" | "investments" | "assets">("cashflow");
  const [families, setFamilies] = useState<Family[] | null>(null);
  const { selected } = useActiveFamily();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [period, setPeriod] = useState<ReportPeriod>(() => ({ preset: "month", range: presetRange("month") }));
  const { range } = period;
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    void api<{ families: Family[] }>("/families", { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setFamilies(result.families);
    }).catch(err => { if (!controller.signal.aborted) setError(errorMessage(err)); });
    return () => controller.abort();
  }, [retry]);
  const family = families?.find(f => f.id === selected) ?? families?.[0];
  if (analysis) return <SmartAnalysisPage family={family} loading={!families} error={error}
    period={period} onPeriodChange={setPeriod} onRetry={() => setRetry(n => n + 1)} onBack={onBack} />;

  return <div className="reports">
    <div className="report-heading"><h1>گزارش</h1>{family && <Button variant="analysis" type="button" onClick={onOpenAnalysis}>
      <Sparkles aria-hidden="true" />تحلیل هوشمند
    </Button>}</div>
    <div className="report-sections" role="tablist" aria-label="نوع گزارش">
      {reportTabs.map((item, index) => <button key={item.id} ref={node => { tabRefs.current[index] = node; }} type="button" role="tab" id={`report-tab-${item.id}`} aria-selected={section === item.id} aria-controls={`report-panel-${item.id}`} tabIndex={section === item.id ? 0 : -1} onClick={() => setSection(item.id)} onKeyDown={event => {
        const next = event.key === "ArrowLeft" ? (index + 1) % reportTabs.length : event.key === "ArrowRight" ? (index + reportTabs.length - 1) % reportTabs.length : event.key === "Home" ? 0 : event.key === "End" ? reportTabs.length - 1 : null;
        if (next === null) return;
        event.preventDefault();
        tabRefs.current[next]?.focus();
      }}>{item.label}</button>)}
    </div>
    <div role="tabpanel" id={`report-panel-${section}`} aria-labelledby={`report-tab-${section}`} tabIndex={0} className="report-panel">
      <ReportRangeFilter period={period} onChange={setPeriod} />
      {section !== "cashflow" ? (portfolioLoading ? <p className="report-state" role="status">در حال بررسی صندوق…</p> : managedFamilyId ? <WealthReport key={`${managedFamilyId}:${section}:${range.start}:${range.end}`} kind={section} range={range} familyId={managedFamilyId} /> : <p className="report-state">گزارش سرمایه و دارایی برای سازنده و همسر خانواده در دسترسه.</p>) : error ? <div className="report-state" role="alert"><p>{error}</p><Button variant="outline" onClick={() => setRetry(n => n + 1)}>تلاش دوباره</Button></div> : !families ? <p className="report-state" role="status">در حال دریافت خانواده‌ها…</p> : !family ? <div className="report-state"><Users size={32} aria-hidden="true" /><h2>گزارش از اولین ثبت شروع می‌شه</h2><p>یه خانواده بسازین یا به خانواده‌تون بپیوندین تا دخل‌وخرج رو اینجا ببینین.</p><Button asChild><a href="/families">رفتن به خانواده</a></Button></div> : <ReportContent key={`${family.id}:${range.start}:${range.end}`} familyId={family.id} userId={userId} canManage={family.id === managedFamilyId} range={range} />}
    </div>
  </div>;
}

const TRANSACTIONS_PAGE_SIZE = 5;
const transactionDate = new Intl.DateTimeFormat("fa-IR", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Tehran" });
type TransactionKind = "expense" | "income";
type ReportGroup = Report["groups"][number];
type GroupFilter = Pick<ReportGroup, "key" | "name">;

function matchesGroup(group: GroupFilter, filter: GroupFilter | null) {
  return filter?.key === group.key && filter.name === group.name;
}

function ReportContent({ familyId, userId, canManage, range }: { familyId: string; userId: string; canManage: boolean; range: Range }) {
  const [data, setData] = useState<{ income: Report; expense: Report } | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [{ kind, group }, setSelection] = useState<{ kind: TransactionKind; group: GroupFilter | null }>({ kind: "expense", group: null });
  const [page, setPage] = useState(0);
  const [pageResult, setPageResult] = useState<{ key: string; report?: Report; error?: string } | null>(null);
  const [pageRetry, setPageRetry] = useState(0);
  const [transaction, setTransaction] = useState<{ row: Entry; action: "edit" | "delete" } | null>(null);
  const [notice, setNotice] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const transactions = useRef<HTMLDetailsElement>(null);
  const transactionSummary = useRef<HTMLElement>(null);
  const actionButton = useRef<HTMLButtonElement>(null);
  const query = `start=${range.start}&end=${range.end}`;
  const ledgerQuery = new URLSearchParams(query);
  ledgerQuery.set("offset", String(page * TRANSACTIONS_PAGE_SIZE));
  if (group) {
    ledgerQuery.set("group_key", group.key);
    if (kind === "expense") ledgerQuery.set("group_name", group.name);
  }
  const ledgerUrl = group || page > 0 ? `/families/${familyId}/${kind === "income" ? "income" : "expenses"}/report?${ledgerQuery}` : null;
  const ledgerKey = `${ledgerUrl}:${revision}:${pageRetry}`;
  useEffect(() => {
    const controller = new AbortController();
    setRefreshing(true); setError("");
    void Promise.all([api<Report>(`/families/${familyId}/income/report?${query}`, { signal: controller.signal }), api<Report>(`/families/${familyId}/expenses/report?${query}`, { signal: controller.signal })]).then(([income, expense]) => {
      if (!controller.signal.aborted) setData({ income, expense });
    }).catch(err => {
      if (controller.signal.aborted) return;
      if (err instanceof ApiError && err.status === 401) window.location.replace("/login");
      setError(errorMessage(err));
    }).finally(() => { if (!controller.signal.aborted) setRefreshing(false); });
    return () => controller.abort();
  }, [familyId, query, revision]);
  useEffect(() => {
    if (!ledgerUrl) return;
    const controller = new AbortController();
    void api<Report>(ledgerUrl, { signal: controller.signal }).then(report => {
      if (!controller.signal.aborted) setPageResult({ key: ledgerKey, report });
    }).catch(err => { if (!controller.signal.aborted) setPageResult({ key: ledgerKey, error: errorMessage(err) }); });
    return () => controller.abort();
  }, [ledgerUrl, ledgerKey]);

  function selectLedger(nextKind: TransactionKind, nextGroup: GroupFilter | null) {
    setSelection({ kind: nextKind, group: nextGroup });
    setPage(0);
    if (nextGroup && transactions.current) {
      transactions.current.open = true;
      transactionSummary.current?.focus({ preventScroll: true });
      transactions.current.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }

  function refresh() {
    setRefreshing(true);
    setPage(0);
    setRevision(n => n + 1);
  }
  if (error) return <div className="report-state" role="alert"><p>{error}</p><Button variant="outline" onClick={() => setRevision(n => n + 1)}>تلاش دوباره</Button></div>;
  if (!data) return <div className="report-state" role="status"><ChartNoAxesCombined size={28} aria-hidden="true" /><p>در حال آماده‌سازی گزارش شما…</p></div>;
  const { income, expense } = data;
  const net = BigInt(income.total_toman) - BigInt(expense.total_toman);
  const selected = data[kind];
  const result = pageResult?.key === ledgerKey ? pageResult : null;
  const ledger = ledgerUrl ? result?.report : selected;
  const pageError = ledgerUrl ? result?.error : undefined;
  const count = ledger?.count ?? (group ? selected.groups.find(item => matchesGroup(item, group))?.count ?? 0 : selected.count);
  const groupLabel = group && ((kind === "income" ? incomeSourceLabels : expenseLabels)[group.name] ?? group.name);
  return <>
    <section className="report-overview" aria-labelledby="report-overview-title">
      <div className="report-section-head"><h2 id="report-overview-title">خلاصهٔ</h2></div>
      <div className="report-net"><span><Wallet size={18} aria-hidden="true" />خالص جریان پول</span><strong><bdi>{money(net)}</bdi><small>تومان</small></strong><p>{net < 0n ? <>این بار خرج جلو زد، دخل جا موند <span aria-hidden="true">🥲</span></> : net > 0n ? <>این بار دخل از خرج جلو زد! <span aria-hidden="true">🌱</span></> : "دخل و خرج این بازه برابرند."}</p></div>
      <div className="report-kpis">
        {[{ key: "income", label: "جمع دخل", report: income, Icon: ArrowDownLeft }, { key: "expense", label: "جمع خرج", report: expense, Icon: ArrowUpLeft }].map(({ key, label, report, Icon }) => <div className="report-kpi" key={key}>
          <div className="report-kpi-heading"><span className="report-kpi-icon"><Icon size={18} aria-hidden="true" /></span><span>{label}</span></div>
          <div className="report-kpi-amount"><strong><bdi>{money(report.total_toman)}</bdi></strong><small>تومان</small></div>
          <p className="report-kpi-change"><span className="report-change-value" data-tone={BigInt(report.previous_total_toman) === 0n || report.total_toman === report.previous_total_toman ? "neutral" : (BigInt(report.total_toman) > BigInt(report.previous_total_toman)) === (key === "income") ? "positive" : "negative"} aria-label={BigInt(report.previous_total_toman) === 0n && BigInt(report.total_toman) > 0n ? "درصد تغییر قابل محاسبه نیست" : `${change(report.total_toman, report.previous_total_toman).replace("↑", "رشد").replace("↓", "افت").replace("-", "بدون تغییر")}`}><bdi dir="rtl">{change(report.total_toman, report.previous_total_toman)}</bdi></span><span>نسبت به مدت مشابه قبل</span></p>
        </div>)}
      </div>
    </section>
    <section className="report-card" aria-labelledby="report-trend-title"><div className="report-section-head"><h2 id="report-trend-title">روند دخل و خرج</h2><ChartNoAxesCombined size={20} aria-hidden="true" /></div><CashflowChart income={income} expense={expense} /></section>
    <div className="report-breakdowns">
      <Breakdown report={expense} labels={expenseLabels} title="پول‌ها کجا خرج شده؟" empty="در این بازه خرجی ثبت نشده."
        selected={kind === "expense" ? group : null} onSelect={item => selectLedger("expense", item)} />
      <Breakdown report={income} labels={incomeSourceLabels} title="دخل از کجا بوده؟" empty="در این بازه دخلی ثبت نشده."
        selected={kind === "income" ? group : null} onSelect={item => selectLedger("income", item)} />
    </div>
    <details ref={transactions} id="report-transactions" className="report-card report-transactions" aria-busy={refreshing}>
      <summary ref={transactionSummary}><h2>تراکنش‌ها</h2><ChevronDown size={20} aria-hidden="true" /></summary>
      <div className="report-transactions-body">
        <div className="report-ledger-tabs" role="group" aria-label="نوع ثبت">
          {(["expense", "income"] as const).map(k => <button key={k} disabled={refreshing} aria-pressed={kind === k}
            onClick={() => selectLedger(k, null)}>{k === "expense" ? "خرج‌ها" : "دخل‌ها"}</button>)}
        </div>
        {group && <div className="report-category-filter">
          <strong>دسته: <bdi>{groupLabel}</bdi></strong>
          <Button variant="outline" type="button" onClick={() => {
            selectLedger(kind, null);
            transactionSummary.current?.focus({ preventScroll: true });
          }}>نمایش همه</Button>
        </div>}
        {notice && <p className="auth-feedback" role="status">{notice}</p>}
        {pageError ? <div role="alert"><p className="dash-error">{pageError}</p><Button variant="outline" onClick={() => setPageRetry(n => n + 1)}>تلاش دوباره</Button></div>
        : !ledger ? <p role="status">در حال دریافت ثبت‌ها…</p> : ledger.entries.length === 0 ? <p className="report-empty">در این بازه موردی ثبت نشده.</p> : <ul className="report-ledger">
          {ledger.entries.slice(0, TRANSACTIONS_PAGE_SIZE).map(row => {
            const category = row.category_name ?? row.title;
            const name = kind === "income"
              ? incomeSourceLabels[row.source ?? ""] ?? row.source
              : row.title && row.title !== "خرج" ? row.title : category;
            const date = row.occurred_at ?? row.created_at;
            const editable = row.version !== undefined && (canManage || row.created_by === userId);
            return <li key={row.id}>
              <span className="report-ledger-icon">{kind === "income" ? <ArrowDownLeft size={18} aria-hidden="true" /> : <ArrowUpLeft size={18} aria-hidden="true" />}</span>
              <div><strong>{name}</strong><time dateTime={date}>{transactionDate.format(new Date(date))}</time>
                {kind === "expense" && category && category !== name && <p>{category}</p>}
                {(row.description || row.location_name) && <p>{row.description || row.location_name}</p>}
              </div>
              <span className="report-entry-amount"><bdi>{money(row.amount_toman)}</bdi><small>تومان</small></span>
              {editable && <TransactionActions name={name} disabled={refreshing} onSelect={(action, trigger) => {
                actionButton.current = trigger;
                setTransaction({ row, action });
              }} />}
            </li>;
          })}
        </ul>}
        {count > TRANSACTIONS_PAGE_SIZE && <div className="report-pagination"><Button variant="outline" aria-label="صفحهٔ قبل" disabled={refreshing || page === 0} onClick={() => setPage(p => p - 1)}><ChevronRight size={18} /></Button><span>صفحهٔ {(page + 1).toLocaleString("fa-IR")} از {Math.ceil(count / TRANSACTIONS_PAGE_SIZE).toLocaleString("fa-IR")}</span><Button variant="outline" aria-label="صفحهٔ بعد" disabled={refreshing || (page + 1) * TRANSACTIONS_PAGE_SIZE >= count} onClick={() => setPage(p => p + 1)}><ChevronLeft size={18} /></Button></div>}
      </div>
    </details>
    {transaction && <TransactionDialog familyId={familyId} kind={kind} row={transaction.row} action={transaction.action}
      onCancel={() => setTransaction(null)}
      onRestoreFocus={saved => {
        const opener = actionButton.current;
        if (!saved && opener?.isConnected) opener.focus({ preventScroll: true });
        else transactionSummary.current?.focus({ preventScroll: true });
      }}
      onSaved={() => {
        setNotice(transaction.action === "edit" ? "تغییرات تراکنش ذخیره شد." : "تراکنش حذف شد.");
        setTransaction(null);
        refresh();
      }} />}
    <div className="report-actions"><Button variant="outline" onClick={() => downloadDaily(income, expense)}><Download size={18} aria-hidden="true" />خروجی روزانه CSV</Button><Button variant="ghost" onClick={refresh}><RefreshCw size={18} aria-hidden="true" />به‌روزرسانی</Button></div>
  </>;
}

function Breakdown({ report, labels, title, empty, selected, onSelect }: {
  report: Report; labels: Record<string, string>; title: string; empty: string;
  selected: GroupFilter | null; onSelect: (group: GroupFilter) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const groups = expanded ? report.groups : report.groups.slice(0, 5);
  return <section className="report-card"><div className="report-section-head"><h2>{title}</h2><span>{report.groups.length.toLocaleString("fa-IR")} دسته</span></div>{groups.length === 0 ? <p className="report-empty">{empty}</p> : <ul className="report-ranking">{groups.map((group, i) => {
    const percent = share(group.total_toman, report.total_toman);
    const label = labels[group.name] ?? group.name;
    const active = matchesGroup(group, selected);
    return <li key={JSON.stringify([group.key, group.name])}>
      <button type="button" aria-pressed={active} aria-controls="report-transactions" onClick={() => onSelect(group)}>
        <span className="report-ranking-heading">
          <span className="report-rank" aria-hidden="true">{(i + 1).toLocaleString("fa-IR")}</span>
          <strong><bdi>{label}</bdi></strong><span>{percent.toLocaleString("fa-IR")}٪</span>
          {active ? <Check size={16} aria-hidden="true" /> : <ChevronLeft size={16} aria-hidden="true" />}
        </span>
        <progress value={percent} max={100} aria-hidden="true" />
        <span className="report-ranking-meta"><span><bdi>{money(group.total_toman)}</bdi> تومان</span><span>{group.count.toLocaleString("fa-IR")} ثبت</span></span>
      </button>
    </li>;
  })}</ul>}{report.groups.length > 5 && <Button variant="ghost" onClick={() => setExpanded(v => !v)} aria-expanded={expanded}>{expanded ? "نمایش کمتر" : "همهٔ دسته‌ها"}</Button>}</section>;
}
