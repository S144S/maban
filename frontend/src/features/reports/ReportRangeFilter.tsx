import { useId, useState, type FormEvent } from "react";
import { SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PersianDatePicker } from "@/components/ui/persian-date-picker";
import { parseReminderDate, reminderDateFields } from "@/lib/persian-date";
import { dateLabel, presetRange, type Range } from "./model";

const presets = [
  { id: "week", label: "۷ روز اخیر" },
  { id: "month", label: "این ماه" },
  { id: "quarter", label: "۹۰ روز اخیر" },
] as const;

export type ReportPeriod = { preset: typeof presets[number]["id"] | "custom"; range: Range };

export function ReportRangeFilter({ period, onChange, disabled = false, applyLabel = "نمایش گزارش", onCustomToggle }: {
  period: ReportPeriod;
  onChange: (period: ReportPeriod) => void;
  disabled?: boolean;
  applyLabel?: string;
  onCustomToggle?: (open: boolean) => void;
}) {
  const id = useId();
  const [custom, setCustom] = useState(false);
  const [error, setError] = useState("");
  const { preset, range } = period;

  function showCustom(open: boolean) {
    setCustom(open);
    onCustomToggle?.(open);
    setError("");
  }

  function choose(next: ReportPeriod) {
    onChange(next);
    showCustom(false);
  }

  function applyCustom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const start = parseReminderDate(String(fields.get("start")), "12:00")?.slice(0, 10);
    const end = parseReminderDate(String(fields.get("end")), "12:00")?.slice(0, 10);
    if (!start || !end || start > end || Date.parse(end) - Date.parse(start) >= 366 * 86400000) {
      setError("تاریخ معتبر انتخاب کنین. بازه باید بین ۱ تا ۳۶۶ روز باشه.");
      return;
    }
    choose({ preset: "custom", range: { start, end } });
  }

  return <section className="report-filters" aria-label="فیلترهای گزارش">
    <div className="report-periods" role="group" aria-label="بازهٔ گزارش">
      {presets.map(({ id: value, label }) => <button key={value} type="button" disabled={disabled}
        aria-pressed={preset === value} onClick={() => choose({ preset: value, range: presetRange(value) })}>{label}</button>)}
      <button type="button" disabled={disabled} aria-expanded={custom} aria-controls={custom ? `${id}-custom` : undefined}
        aria-pressed={preset === "custom"} onClick={() => showCustom(!custom)}>
        <SlidersHorizontal size={16} aria-hidden="true" />دلخواه
      </button>
    </div>
    {custom && <form id={`${id}-custom`} className="report-custom dash-form" onSubmit={applyCustom}>
      <PersianDatePicker id={`${id}-from`} name="start" label="از تاریخ" inlineLabel required disabled={disabled}
        defaultValue={reminderDateFields(`${range.start}T12:00:00Z`).date} />
      <PersianDatePicker id={`${id}-to`} name="end" label="تا تاریخ" inlineLabel required disabled={disabled}
        defaultValue={reminderDateFields(`${range.end}T12:00:00Z`).date} />
      {error && <p role="alert" className="dash-error">{error}</p>}
      <Button type="submit" disabled={disabled}>{applyLabel}</Button>
    </form>}
    <p className="report-range" aria-live="polite">{dateLabel(range.start)} — {dateLabel(range.end)}</p>
  </section>;
}
