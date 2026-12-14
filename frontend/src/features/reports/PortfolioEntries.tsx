import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/http";
import { portfolioPath } from "../portfolio/api";
import { wealthMoney } from "./wealth-model";

type Holding = {
  id: string;
  kind: string;
  title?: string | null;
  location?: string | null;
  brand?: string | null;
  model?: string | null;
  symbol?: string | null;
  area_sqm?: string | null;
  grams?: string | null;
  shares?: number | null;
  quantity?: string | null;
  description: string | null;
  savings_amount_toman?: number;
  purchase_price_toman?: number | null;
  price_per_sqm_toman?: number | null;
  total_price_toman?: number | null;
  calculated_total_toman?: string | null;
};
type Holdings = { entries: Holding[]; count: number };
const pageSize = 50;

export function PortfolioEntries({ kind, familyId, names, revision }: {
  kind: "investments" | "assets";
  familyId: string;
  names: Record<string, string>;
  revision: number;
}) {
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Holdings | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setError("");
    void api<Holdings>(portfolioPath(`/${kind}?offset=${offset}`, familyId), { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setData(result); })
      .catch(err => { if (!controller.signal.aborted) setError(errorMessage(err)); });
    return () => controller.abort();
  }, [kind, familyId, offset, revision, retry]);

  return <section className="report-card">
    <div className="report-section-head"><h2>ثبت‌های فعلی صندوق</h2></div>
    {error ? <div role="alert"><p>{error}</p><Button variant="outline" onClick={() => setRetry(value => value + 1)}>تلاش دوباره</Button></div>
      : !data ? <p role="status">در حال دریافت ثبت‌ها…</p>
        : data.entries.length === 0 ? <p className="report-empty">هنوز موردی در این صندوق ثبت نشده.</p>
          : <ul className="report-ranking">{data.entries.map(entry => {
            const name = entry.title ?? (entry.model ? [entry.brand, entry.model].filter(Boolean).join(" ") : entry.symbol);
            const amount = entry.savings_amount_toman ?? entry.purchase_price_toman ??
              entry.total_price_toman ?? entry.calculated_total_toman;
            const quantity = entry.area_sqm ?? entry.grams ?? entry.shares ?? entry.quantity;
            const unit = entry.area_sqm ? "مترمربع" : entry.grams ? "گرم" : entry.shares ? "سهم" :
              entry.kind === "bond" ? "ورقه" : "واحد";
            return <li key={entry.id}>
              <div><strong>{names[entry.kind] ?? entry.kind}{name && <> · <bdi>{name}</bdi></>}</strong></div>
              {quantity != null && <p><bdi>{wealthMoney(String(quantity))}</bdi> {unit}</p>}
              {amount != null && <p>{entry.kind === "savings" ? "مبلغ ثبت‌شده" : "مبلغ خرید"} <bdi>{wealthMoney(String(amount))}</bdi> تومان</p>}
              {entry.price_per_sqm_toman != null && <p>قیمت خرید هر مترمربع <bdi>{wealthMoney(String(entry.price_per_sqm_toman))}</bdi> تومان</p>}
              {entry.location && <p>{entry.location}</p>}
              {entry.description && <p>{entry.description}</p>}
            </li>;
          })}</ul>}
    {data && (offset > 0 || data.count > offset + pageSize) && <div className="report-pagination">
      <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(value => value - pageSize)}>جدیدتر</Button>
      <Button variant="outline" disabled={data.count <= offset + pageSize} onClick={() => setOffset(value => value + pageSize)}>قدیمی‌تر</Button>
    </div>}
  </section>;
}
