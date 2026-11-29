import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { MoneyInput } from "@/components/ui/money-input";
import { PersianDatePicker } from "@/components/ui/persian-date-picker";
import { Select } from "@/components/ui/select";
import { api, ApiError, errorMessage } from "@/lib/http";
import { parseReminderDate, reminderDateFields } from "@/lib/persian-date";
import { parseAmount } from "../dashboard/model";
import type { ExpenseCategory } from "../expenses/CategoryField";
import type { Member } from "../families/api";
import type { MoneyLocation } from "../money-locations/LocationField";
import { labels, money, type Entry } from "./model";

const incomeSources = ["salary", "subsidy", "voucher", "gift"].map(value => ({ value, label: labels[value] }));
const NO_ACCOUNT = "none";

type EditOptions = {
  members: Member[];
  choices: { value: string; label: string }[];
};

export function TransactionDialog({ action, familyId, kind, row, onCancel, onSaved, onRestoreFocus }: {
  action: "edit" | "delete";
  familyId: string;
  kind: "expense" | "income";
  row: Entry;
  onCancel: () => void;
  onSaved: () => void;
  onRestoreFocus: (saved: boolean) => void;
}) {
  const expense = kind === "expense";
  const deleting = action === "delete";
  const familyPath = `/families/${familyId}`;
  const entryPath = `${familyPath}/${expense ? "expenses" : "income"}/${row.id}`;
  const [options, setOptions] = useState<EditOptions | null>(null);
  const [loadError, setLoadError] = useState("");
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const saved = useRef(false);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const occurred = reminderDateFields(row.occurred_at ?? row.created_at);
  const name = expense ? row.title : labels[row.source ?? ""];

  useEffect(() => {
    if (deleting) return;
    const controller = new AbortController();
    const config = { signal: controller.signal };
    setLoadError("");
    const choices = expense
      ? api<{ categories: ExpenseCategory[] }>(familyPath + "/expenses/categories", config).then(({ categories }) =>
          categories.map(item => ({ value: item.id, label: item.name })))
      : api<{ locations: MoneyLocation[] }>(familyPath + "/money-locations", config).then(({ locations }) =>
          [{ value: NO_ACCOUNT, label: "بدون حساب" }, ...locations.map(item => ({ value: item.id, label: item.name }))]);
    void Promise.all([api<{ members: Member[] }>(familyPath, config), choices])
      .then(([{ members }, items]) => {
        if (!controller.signal.aborted) setOptions({ members, choices: items });
      })
      .catch(err => {
        if (!controller.signal.aborted) setLoadError(errorMessage(err));
      });
    return () => controller.abort();
  }, [deleting, expense, familyPath, retry]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current || row.version === undefined) return;
    const fields = new FormData(event.currentTarget);
    const value = (name: string) => String(fields.get(name) ?? "");
    let body;
    if (!deleting) {
      const amount = parseAmount(value("amount"));
      if (amount === null) {
        setError("مبلغ رو بین ۱ تا ۱٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰ تومان وارد کنین.");
        return;
      }
      const date = expense ? parseReminderDate(value("date"), occurred.time) : null;
      if (expense && !date) {
        setError("تاریخ خرج رو بررسی کنین.");
        return;
      }
      const choice = value("choice");
      body = {
        amount_toman: amount,
        description: value("description").trim() || null,
        version: row.version,
        ...(expense ? {
          title: value("title").trim(),
          paid_by_member_id: value("member"),
          ...(choice.startsWith("legacy:") ? { category: choice.slice(7) } : { category_id: choice }),
          ...(date && reminderDateFields(date).date !== occurred.date ? { occurred_at: date } : {}),
        } : {
          source: value("source"),
          from_member_id: value("member"),
          location_id: choice === NO_ACCOUNT ? null : choice,
        }),
      };
      if (expense && !value("title").trim()) {
        setError("عنوان خرج رو وارد کنین.");
        return;
      }
    }
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      await api(deleting ? `${entryPath}?version=${row.version}` : entryPath,
        { method: deleting ? "DELETE" : "PUT", body });
      saved.current = true;
      onSaved();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) window.location.replace("/login");
      setError(errorMessage(err));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  const selectedChoice = expense ? row.category_id ?? `legacy:${row.category}` : row.location_id ?? NO_ACCOUNT;
  const choices = options?.choices ?? [];
  const choiceOptions = choices.some(item => item.value === selectedChoice)
    ? choices
    : [...choices, { value: selectedChoice, label: expense ? row.category_name ?? "دسته‌بندی فعلی" : row.location_name ?? "حساب فعلی" }];
  const member = expense ? row.paid_by_member_id : row.from_member_id;
  return <Dialog open onOpenChange={open => { if (!open && !pending.current) onCancel(); }}>
    <DialogContent dir="rtl" showCloseButton={false}
      onOpenAutoFocus={event => {
        event.preventDefault();
        (deleting ? cancelButton.current : title.current)?.focus({ preventScroll: true });
      }}
      onCloseAutoFocus={event => { event.preventDefault(); onRestoreFocus(saved.current); }}
      onInteractOutside={event => event.preventDefault()}
      onEscapeKeyDown={event => { if (pending.current) event.preventDefault(); }}>
      <DialogHeader>
        <DialogTitle ref={title} tabIndex={-1}>{deleting ? "حذف تراکنش" : "ویرایش تراکنش"}</DialogTitle>
        <DialogDescription>{deleting
          ? <>«<bdi>{name}</bdi>» به مبلغ <bdi>{money(row.amount_toman)}</bdi> تومان از تراکنش‌ها حذف می‌شه و موجودی و گزارش‌ها به‌روز می‌شن.</>
          : "تغییرات این تراکنش در موجودی و گزارش‌های خانواده اعمال می‌شن."}</DialogDescription>
      </DialogHeader>
      <form className="dash-form" onSubmit={submit}>
        {!deleting && (loadError
          ? <div role="alert"><p className="dash-error">{loadError}</p><Button type="button" variant="outline" onClick={() => setRetry(n => n + 1)}>تلاش دوباره</Button></div>
          : options ? <fieldset className="dash-form" disabled={busy}>
            <label htmlFor="edit-transaction-amount">مبلغ (تومان)<MoneyInput id="edit-transaction-amount" name="amount" defaultValue={row.amount_toman} required maxLength={24} /></label>
            {expense
              ? <label htmlFor="edit-transaction-title">عنوان خرج<input id="edit-transaction-title" name="title" defaultValue={row.title} required maxLength={80} /></label>
              : <label htmlFor="edit-transaction-source">منبع درآمد<Select id="edit-transaction-source" name="source" defaultValue={row.source} options={incomeSources} required /></label>}
            <label htmlFor="edit-transaction-choice">{expense ? "دسته‌بندی" : "واریز به"}<Select id="edit-transaction-choice" name="choice" defaultValue={selectedChoice} options={choiceOptions} required /></label>
            <label htmlFor="edit-transaction-member">{expense ? "پرداخت‌کننده" : "از جانب"}<Select id="edit-transaction-member" name="member" defaultValue={member} options={options.members.map(item => ({ value: item.user_id, label: item.name }))} required /></label>
            {expense && <PersianDatePicker id="edit-transaction-date" name="date" label="تاریخ خرج" defaultValue={occurred.date} required />}
            <label htmlFor="edit-transaction-description">توضیح (اختیاری)<input id="edit-transaction-description" name="description" defaultValue={row.description ?? ""} maxLength={500} /></label>
          </fieldset> : <p role="status">در حال آماده‌سازی فرم…</p>)}
        {error && <p className="dash-error" role="alert">{error}</p>}
        <DialogFooter className="flex-col">
          <Button type="button" ref={cancelButton} variant="outline" disabled={busy} onClick={onCancel}>انصراف</Button>
          <Button type="submit" className={deleting ? "report-confirm-delete" : undefined} disabled={busy || (!deleting && !options)}>
            {busy ? "در حال انجام…" : deleting ? "حذف تراکنش" : "ذخیرهٔ تغییرات"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>;
}
