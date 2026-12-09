import { useEffect, useRef, useState, type FormEvent } from "react";
import { Pencil, Phone, Plus, Search, Trash2, Wrench } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ManagementBack } from "@/components/ManagementBack";
import { api, errorMessage } from "@/lib/http";
import { ContactDialog, type ContactAction, type SkilledContact } from "./ContactDialog";
import "./skilled-people.css";

type ContactsResponse = { contacts: SkilledContact[]; previous_offset: number | null; next_offset: number | null };
const initial = { term: "", offset: 0 };

export function SkilledPeople({ familyId, onBack }: { familyId: string; onBack: () => void }) {
  const path = "/families/" + familyId + "/skilled-people";
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState(initial);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<ContactsResponse | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [action, setAction] = useState<ContactAction | null>(null);
  const addButton = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setData(null);
    const params = new URLSearchParams({ q: query.term, offset: String(query.offset) });
    void api<ContactsResponse>(path + "?" + params, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setData(result);
    }).catch(error => {
      if (!controller.signal.aborted) setError(errorMessage(error));
    });
    return () => controller.abort();
  }, [path, query, revision]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setQuery({ term: draft.trim(), offset: 0 });
  }

  function show(next: ContactAction, trigger: HTMLButtonElement) {
    opener.current = trigger;
    setNotice("");
    setAction(next);
  }

  function saved(message: string) {
    opener.current = null;
    setNotice(message);
    setAction(null);
    if (action?.kind === "create" && message) {
      setDraft("");
      setQuery(initial);
    } else {
      setQuery(current => ({ ...current, offset: 0 }));
    }
    setRevision(value => value + 1);
  }

  return <section className="skilled-people" aria-labelledby="skilled-title">
    <div className="dash-welcome management-title-row">
      <h1 id="skilled-title" tabIndex={-1}>آدمای کاربلد</h1>
      <ManagementBack onBack={onBack} />
    </div>
    <div className="skilled-controls">
      <Button ref={addButton} onClick={event => show({ kind: "create" }, event.currentTarget)}>
        <Plus aria-hidden="true" />افزودن فرد
      </Button>
      <form className="dash-form skilled-search" role="search" aria-label="جست‌وجو در دفترچه" onSubmit={search}>
        <label className="sr-only" htmlFor="skilled-search">نام، تخصص یا شماره</label>
        <input id="skilled-search" type="search" value={draft} maxLength={80}
          placeholder="نام، تخصص یا شماره" onChange={event => setDraft(event.currentTarget.value)} />
        <Button type="submit" variant="outline" size="icon" aria-label="جست‌وجو"><Search aria-hidden="true" /></Button>
      </form>
    </div>
    <p className="skilled-notice" role="status">{notice}</p>
    {error ? <div role="alert"><p className="dash-error">{error}</p>
      <Button variant="outline" onClick={() => setRevision(value => value + 1)}>تلاش دوباره</Button>
    </div> : !data ? <p role="status">در حال دریافت فهرست…</p>
      : data.contacts.length === 0 ? <p className="dash-empty">
        {query.term ? "با این جست‌وجو کسی پیدا نشد." : "هنوز کسی توی دفترچه نیست. اولین آدم کاربلد رو اضافه کنین."}
      </p> : <ul className="skilled-list">{data.contacts.map(contact => {
        const number = contact.phone.replace(/\d/g, digit => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);
        return <li key={contact.id} className="skilled-card">
          <div className="skilled-card-body">
            <div className="skilled-card-identity">
              <span className="skilled-card-icon" aria-hidden="true"><Wrench /></span>
              <div>
                <h2><bdi>{contact.name}</bdi></h2>
                <p className="skilled-specialty"><bdi>{contact.specialty}</bdi></p>
              </div>
            </div>
            {contact.note && <p dir="auto" className="skilled-note">{contact.note}</p>}
          </div>
          <div className="skilled-card-footer">
            <Button asChild variant="outline" className="skilled-card-phone">
              <a href={"tel:" + contact.phone}>
                <Phone aria-hidden="true" /><span className="sr-only">تماس با {contact.name} </span><bdi dir="ltr">{number}</bdi>
              </a>
            </Button>
            <div className="skilled-card-actions">
              <Button variant="ghost" size="icon" aria-label={"ویرایش " + contact.name}
                onClick={event => show({ kind: "edit", contact }, event.currentTarget)}><Pencil aria-hidden="true" /></Button>
              <Button variant="ghost" size="icon" aria-label={"حذف " + contact.name}
                onClick={event => show({ kind: "delete", contact }, event.currentTarget)}><Trash2 aria-hidden="true" /></Button>
            </div>
          </div>
        </li>;
      })}</ul>}
    {data && (data.previous_offset !== null || data.next_offset !== null) && <nav className="skilled-pagination" aria-label="صفحه‌های دفترچه">
      <Button variant="outline" disabled={data.previous_offset === null}
        onClick={() => setQuery({ ...query, offset: data.previous_offset ?? query.offset })}>صفحهٔ قبل</Button>
      <Button variant="outline" disabled={data.next_offset === null}
        onClick={() => setQuery({ ...query, offset: data.next_offset ?? query.offset })}>صفحهٔ بعد</Button>
    </nav>}
    {action && <ContactDialog path={path} action={action} onClose={() => setAction(null)} onSaved={saved}
      onRestoreFocus={() => (opener.current?.isConnected ? opener.current : addButton.current)?.focus()} />}
  </section>;
}
