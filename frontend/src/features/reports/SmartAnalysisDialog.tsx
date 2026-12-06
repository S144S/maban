import { useEffect, useRef, useState, type FormEvent } from "react";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { PersianDatePicker } from "@/components/ui/persian-date-picker";
import { api, ApiError, errorMessage } from "@/lib/http";
import { parseReminderDate, reminderDateFields } from "@/lib/persian-date";
import type { Family } from "../families/api";
import { dateLabel, type Range } from "./model";

export function SmartAnalysisDialog({ family, range }: { family: Family; range: Range }) {
  const [open, setOpen] = useState(false);

  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger asChild>
      <Button variant="outline"><Sparkles aria-hidden="true" />تحلیل هوشمند</Button>
    </DialogTrigger>
    <DialogContent dir="rtl" showCloseButton={false} onInteractOutside={event => event.preventDefault()}>
      {open && <AnalysisForm family={family} range={range} />}
    </DialogContent>
  </Dialog>;
}

function AnalysisForm({ family, range }: { family: Family; range: Range }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<{ range: Range; analysis: string } | null>(null);
  const pending = useRef<AbortController | null>(null);
  const resultTitle = useRef<HTMLHeadingElement>(null);

  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => {
    if (result) resultTitle.current?.focus();
  }, [result]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current) return;
    const fields = new FormData(event.currentTarget);
    const start = parseReminderDate(String(fields.get("start")), "12:00")?.slice(0, 10);
    const end = parseReminderDate(String(fields.get("end")), "12:00")?.slice(0, 10);
    if (!start || !end || start > end || Date.parse(end) - Date.parse(start) >= 366 * 86400000) {
      setError("تاریخ‌ها رو بررسی کنین. بازه باید بین ۱ تا ۳۶۶ روز باشه.");
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const { analysis } = await api<{ analysis: string }>(`/families/${family.id}/reports/smart-analysis`, {
        method: "POST", body: { start, end }, signal: controller.signal, timeoutMs: 100000,
      });
      if (!controller.signal.aborted) setResult({ range: { start, end }, analysis });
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
    <DialogHeader className="text-start sm:text-start">
      <DialogTitle>تحلیل هوشمند</DialogTitle>
      <DialogDescription>
        با زدن «دریافت تحلیل»، داده‌های مشترکِ دخل‌وخرج، کیف پول، خرید و گیاهان خانوادهٔ «<bdi>{family.name}</bdi>»
        برای تحلیل به سرویس هوش مصنوعی ارسال می‌شن.
      </DialogDescription>
    </DialogHeader>
    <form className="dash-form" onSubmit={submit}>
      <fieldset className="grid min-w-0 gap-4 sm:grid-cols-2" disabled={busy}>
        <PersianDatePicker id="analysis-from" name="start" label="از تاریخ" required disabled={busy}
          defaultValue={reminderDateFields(`${range.start}T12:00:00Z`).date} />
        <PersianDatePicker id="analysis-to" name="end" label="تا تاریخ" required disabled={busy}
          defaultValue={reminderDateFields(`${range.end}T12:00:00Z`).date} />
      </fieldset>
      {busy && <p role="status">داریم گزارش خانواده رو تحلیل می‌کنیم. ممکنه چند لحظه طول بکشه…</p>}
      {error && <p className="dash-error" role="alert">{error}</p>}
      <DialogFooter>
        <DialogClose asChild><Button type="button" variant="outline">بستن</Button></DialogClose>
        <Button type="submit" disabled={busy}>دریافت تحلیل</Button>
      </DialogFooter>
    </form>
    {result && <section aria-labelledby="analysis-result" className="min-w-0 rounded-lg border bg-muted p-4">
      <h3 id="analysis-result" ref={resultTitle} tabIndex={-1} className="font-semibold">نتیجهٔ تحلیل</h3>
      <p className="my-2 text-sm text-muted-foreground">{dateLabel(result.range.start)} — {dateLabel(result.range.end)}</p>
      <p className="whitespace-pre-wrap [overflow-wrap:anywhere] leading-7">{result.analysis}</p>
    </section>}
  </>;
}
