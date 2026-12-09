import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api, ApiError, errorMessage } from "@/lib/http";
import { formatInvestmentValue } from "../investments/format";
import { portfolioPath } from "../portfolio/api";
import { WalletBalanceAmount } from "./WalletBalanceAmount";

type Summary = { total_toman: string; count: number; unpriced_count: number };

export function FamilyFundValue({ fund, familyId, revision, hidden }: { fund: "investments" | "assets"; familyId: string; revision: number; hidden: boolean }) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setSummary(null); setError("");
    void api<Summary>(portfolioPath(`/${fund}/current-summary`, familyId), { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setSummary(result);
    }).catch(err => {
      if (controller.signal.aborted) return;
      if (err instanceof ApiError && err.status === 401) window.location.replace("/login");
      setError(errorMessage(err));
    });
    return () => controller.abort();
  }, [fund, familyId, revision, retry]);
  if (error) return <div role="alert"><p className="dash-error">{error}</p><Button variant="ghost" onClick={() => setRetry(n => n + 1)}>تلاش دوباره</Button></div>;
  if (!summary) return <p role="status">در حال دریافت ارزش صندوق…</p>;
  const allUnpriced = summary.count > 0 && summary.count === summary.unpriced_count;
  const label = allUnpriced ? "نامشخص" : formatInvestmentValue(summary.total_toman);
  return <div aria-live="polite">
    <WalletBalanceAmount label={hidden ? "••••••" : label} showCurrency={!allUnpriced} />
    {summary.unpriced_count > 0 && <p className="wallet-fund-note">{summary.unpriced_count.toLocaleString("fa-IR")} مورد بدون قیمت{allUnpriced ? "؛ برای محاسبهٔ ارزش، قیمت لازمه." : " در این مبلغ حساب نشده."}</p>}
  </div>;
}
