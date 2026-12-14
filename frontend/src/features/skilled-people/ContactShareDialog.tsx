import { useEffect, useRef, useState } from "react";
import { Copy, ExternalLink, Link, Share2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, errorMessage } from "@/lib/http";
import type { SkilledContact } from "./ContactDialog";

type ShareLink = { token: string | null };

export function ContactShareDialog({ path, contact, onClose, onRestoreFocus }: {
  path: string;
  contact: SkilledContact;
  onClose: () => void;
  onRestoreFocus: () => void;
}) {
  const endpoint = path + "/" + contact.id + "/share";
  const [link, setLink] = useState<ShareLink | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const pending = useRef(false);
  const urlField = useRef<HTMLInputElement>(null);
  const url = link?.token ? new URL("/card#" + link.token, window.location.origin).href : "";
  const canShare = typeof navigator.share === "function";

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    void api<ShareLink>(endpoint, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setLink(result);
    }).catch(error => {
      if (!controller.signal.aborted) setError(errorMessage(error));
    });
    return () => controller.abort();
  }, [endpoint, revision]);

  async function changeLink(method: "PUT" | "DELETE") {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (method === "PUT") {
        setLink(await api<ShareLink>(endpoint, { method }));
        setMessage("لینک کارت آماده‌ست.");
      } else {
        await api(endpoint, { method });
        setLink({ token: null });
        setMessage("لینک کارت غیرفعال شد.");
      }
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setMessage("لینک کارت کپی شد.");
    } catch {
      urlField.current?.focus();
      urlField.current?.select();
      setMessage("لینک انتخاب شد. می‌تونین دستی کپی‌اش کنین.");
    }
  }

  async function share() {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      await navigator.share({ url });
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) {
        setError("منوی اشتراک باز نشد. می‌تونین لینک رو کپی کنین.");
      }
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return <Dialog open onOpenChange={open => { if (!open && !pending.current) onClose(); }}>
    <DialogContent dir="rtl" showCloseButton={!busy}
      onEscapeKeyDown={event => { if (pending.current) event.preventDefault(); }}
      onInteractOutside={event => { if (pending.current) event.preventDefault(); }}
      onCloseAutoFocus={event => { event.preventDefault(); onRestoreFocus(); }}>
      <DialogHeader>
        <DialogTitle>اشتراک‌گذاری کارت ویزیت</DialogTitle>
        <DialogDescription>هر کسی لینک رو داشته باشه، می‌تونه نام، تخصص و شماره تماس رو ببینه.</DialogDescription>
      </DialogHeader>
      {url && <div className="dash-form">
        <label htmlFor="skilled-share-url">لینک کارت ویزیت</label>
        <input id="skilled-share-url" ref={urlField} dir="ltr" readOnly value={url}
          onFocus={event => event.currentTarget.select()} />
      </div>}
      {error && <p className="dash-error" role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {link === null ? error ?
        <Button type="button" variant="outline" onClick={() => setRevision(value => value + 1)}>تلاش دوباره</Button>
        : <p role="status">در حال بررسی لینک…</p> : url ? <>
          <DialogFooter className="skilled-dialog-actions">
            <Button asChild variant="outline"><a href={url} target="_blank" rel="noopener noreferrer">
              <ExternalLink aria-hidden="true" />دیدن کارت
            </a></Button>
            <Button type="button" variant={canShare ? "outline" : "default"} disabled={busy} onClick={() => void copy()}>
              <Copy aria-hidden="true" />کپی لینک
            </Button>
            {canShare && <Button type="button" disabled={busy} onClick={() => void share()}>
              <Share2 aria-hidden="true" />اشتراک‌گذاری
            </Button>}
          </DialogFooter>
          <Button type="button" variant="ghost" disabled={busy} onClick={() => void changeLink("DELETE")}>
            غیرفعال‌کردن لینک
          </Button>
        </> : <Button type="button" disabled={busy} onClick={() => void changeLink("PUT")}>
          <Link aria-hidden="true" />{busy ? "در حال ساخت لینک…" : "ساخت لینک کارت"}
        </Button>}
    </DialogContent>
  </Dialog>;
}
