import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, ApiError, errorMessage } from "@/lib/http";
import type { Family } from "../families/api";
import thinkingSquirrel from "./assets/thinking-squirrel.webp";
import { dateLabel } from "./model";
import { ReportRangeFilter, type ReportPeriod } from "./ReportRangeFilter";

type AnalysisPageProps = {
  family?: Family;
  loading: boolean;
  error: string;
  period: ReportPeriod;
  onPeriodChange: (period: ReportPeriod) => void;
  onRetry: () => void;
  onBack: () => void;
};

export function SmartAnalysisPage({ family, loading, error, period, onPeriodChange, onRetry, onBack }: AnalysisPageProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);

  return <div className="reports">
    <div className="report-heading flex-wrap">
      <h1 ref={heading} tabIndex={-1}>تحلیل هوشمند</h1>
      <Button variant="outline" type="button" onClick={onBack}><ArrowLeft aria-hidden="true" />بازگشت به گزارش</Button>
    </div>
    {error ? <div className="report-state" role="alert">
      <p>{error}</p><Button variant="outline" onClick={onRetry}>تلاش دوباره</Button>
    </div> : loading ? <p className="report-state" role="status">در حال دریافت خانواده…</p>
      : family ? <Analysis key={family.id} family={family} period={period} onPeriodChange={onPeriodChange} />
        : <p className="report-state">برای گرفتن تحلیل، یه خانواده بسازین یا به یه خانواده بپیوندین.</p>}
  </div>;
}

function Analysis({ family, period, onPeriodChange }: {
  family: Family;
  period: ReportPeriod;
  onPeriodChange: (period: ReportPeriod) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState("");
  const [customOpen, setCustomOpen] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const resultTitle = useRef<HTMLHeadingElement>(null);
  const { range } = period;

  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => { if (result) resultTitle.current?.focus(); }, [result]);

  async function generate() {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    setResult("");
    try {
      const { analysis } = await api<{ analysis: string }>(`/families/${family.id}/reports/smart-analysis`, {
        method: "POST", body: range, signal: controller.signal, timeoutMs: 100000,
      });
      if (!controller.signal.aborted) setResult(analysis);
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof ApiError && err.status === 401) {
        window.location.replace("/login");
        return;
      }
      setError(errorMessage(err));
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <>
    <section className="report-card grid gap-4" aria-labelledby="analysis-period">
      <h2 id="analysis-period" className="font-semibold">بازهٔ تحلیل</h2>
      <ReportRangeFilter period={period} disabled={busy} applyLabel="اعمال بازه" onCustomToggle={setCustomOpen} onChange={next => {
        if (next.range.start !== range.start || next.range.end !== range.end) {
          setResult("");
          setError("");
        }
        onPeriodChange(next);
      }} />
      <Button type="button" className="w-full" disabled={busy || customOpen} onClick={() => void generate()}>
        <Sparkles aria-hidden="true" />{busy ? "در حال تحلیل…" : "دریافت تحلیل"}
      </Button>
      <p role="status" className="sr-only">{busy ? "در حال تحلیل گزارش خانواده" : ""}</p>
      {busy && <div className="analysis-thinking" aria-hidden="true">
        <img src={thinkingSquirrel} alt="" width={128} height={128} />
        <div className="analysis-thinking-dots"><span /><span /><span /></div>
      </div>}
      {error && <p className="dash-error" role="alert">{error}</p>}
    </section>
    {result && <section aria-labelledby="analysis-result" className="report-card">
      <div className="report-section-head">
        <h2 id="analysis-result" ref={resultTitle} tabIndex={-1}>نتیجهٔ تحلیل</h2>
      </div>
      <p className="mb-3 text-sm text-muted-foreground">{dateLabel(range.start)} — {dateLabel(range.end)}</p>
      <p className="whitespace-pre-wrap [overflow-wrap:anywhere] leading-8">{result}</p>
    </section>}
  </>;
}
