import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, ApiError, errorMessage } from "@/lib/http";

export type SkilledContact = {
  id: string;
  name: string;
  specialty: string;
  phone: string;
  note: string | null;
  version: number;
};

export type ContactAction =
  | { kind: "create" }
  | { kind: "edit" | "delete"; contact: SkilledContact };

export function ContactDialog({ path, action, onClose, onSaved, onRestoreFocus }: {
  path: string;
  action: ContactAction;
  onClose: () => void;
  onSaved: (message: string) => void;
  onRestoreFocus: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [phoneError, setPhoneError] = useState("");
  const [stale, setStale] = useState(false);
  const pending = useRef(false);
  const cancel = useRef<HTMLButtonElement>(null);
  const phoneInput = useRef<HTMLInputElement>(null);
  const request = useRef<{ id: string; fingerprint: string } | null>(null);
  const contact = action.kind === "create" ? null : action.contact;
  const deleting = action.kind === "delete";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current) return;
    if (stale) {
      onSaved("");
      return;
    }
    const form = new FormData(event.currentTarget);
    const phone = String(form.get("phone") ?? "")
      .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
      .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
      .replace(/[\s().-]/g, "");
    if (!deleting && !/^\+?[0-9]{7,15}$/.test(phone)) {
      setPhoneError("شماره رو با ۷ تا ۱۵ رقم وارد کنین. می‌تونین کد کشور رو با + بنویسین.");
      phoneInput.current?.focus();
      return;
    }
    const fields = {
      name: String(form.get("name") ?? "").trim(),
      specialty: String(form.get("specialty") ?? "").trim(),
      phone,
      note: String(form.get("note") ?? "").trim() || null,
    };
    if (!deleting && (!fields.name || !fields.specialty)) {
      setError("نام و تخصص رو وارد کنین.");
      return;
    }
    pending.current = true;
    setBusy(true);
    setError("");
    setPhoneError("");
    try {
      if (action.kind === "delete") {
        await api(path + "/" + action.contact.id + "?version=" + action.contact.version, { method: "DELETE" });
        onSaved("فرد از دفترچهٔ خانواده حذف شد.");
      } else if (action.kind === "edit") {
        await api(path + "/" + action.contact.id, { method: "PUT", body: { ...fields, version: action.contact.version } });
        onSaved("تغییرات ذخیره شد.");
      } else {
        const fingerprint = JSON.stringify(fields);
        if (request.current?.fingerprint !== fingerprint) request.current = { id: crypto.randomUUID(), fingerprint };
        await api(path, { method: "POST", body: { ...fields, request_id: request.current.id } });
        onSaved("فرد به دفترچهٔ خانواده اضافه شد.");
      }
    } catch (error) {
      setError(errorMessage(error));
      setStale(error instanceof ApiError && (error.status === 404 || error.status === 409));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return <Dialog open onOpenChange={open => { if (!open && !pending.current) onClose(); }}>
    <DialogContent dir="rtl" showCloseButton={false}
      onEscapeKeyDown={event => { if (pending.current) event.preventDefault(); }}
      onInteractOutside={event => { if (pending.current) event.preventDefault(); }}
      onOpenAutoFocus={event => {
        if (deleting) { event.preventDefault(); cancel.current?.focus(); }
      }}
      onCloseAutoFocus={event => { event.preventDefault(); onRestoreFocus(); }}>
      <DialogHeader>
        <DialogTitle>{deleting ? "حذف از دفترچه" : contact ? "ویرایش فرد" : "افزودن آدم کاربلد"}</DialogTitle>
        <DialogDescription>
          {deleting ? <>«<bdi>{contact?.name}</bdi>» از دفترچهٔ مشترک خانواده حذف می‌شه.</>
            : "اطلاعات تماس برای سازنده و همسر در همین خانواده نمایش داده می‌شه."}
        </DialogDescription>
      </DialogHeader>
      <form className="dash-form" onSubmit={submit}>
        {!deleting && <fieldset className="dash-form" disabled={busy || stale}>
          <label htmlFor="skilled-name">نام<input id="skilled-name" name="name" defaultValue={contact?.name} required maxLength={80} /></label>
          <label htmlFor="skilled-specialty">تخصص<input id="skilled-specialty" name="specialty" defaultValue={contact?.specialty} required maxLength={80} placeholder="مثلاً لوله‌کش" /></label>
          <label htmlFor="skilled-phone">شماره تماس
            <input ref={phoneInput} id="skilled-phone" name="phone" type="tel" dir="ltr" defaultValue={contact?.phone} required maxLength={40}
              aria-invalid={!!phoneError} aria-describedby={phoneError ? "skilled-phone-error" : undefined}
              onChange={() => { if (phoneError) setPhoneError(""); }} />
          </label>
          {phoneError && <p id="skilled-phone-error" className="dash-error" role="alert">{phoneError}</p>}
          <label htmlFor="skilled-note">یادداشت (اختیاری)
            <textarea id="skilled-note" className="skilled-note-input" name="note" dir="auto" defaultValue={contact?.note ?? ""} maxLength={500} rows={3} />
          </label>
        </fieldset>}
        {error && <p className="dash-error" role="alert">{error}</p>}
        <DialogFooter className="skilled-dialog-actions">
          <Button ref={cancel} type="button" variant="outline" disabled={busy} onClick={onClose}>انصراف</Button>
          <Button type="submit" className={deleting && !stale ? "management-confirm-delete" : undefined} disabled={busy}>
            {busy ? "در حال ذخیره…" : stale ? "به‌روزرسانی فهرست" : deleting ? "حذف فرد" : "ذخیره"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>;
}
