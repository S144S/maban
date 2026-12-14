import { useEffect, useState } from "react";
import { ArrowLeft, Bookmark, BriefcaseBusiness, Droplets, Hammer, PaintRoller, Phone, Scissors, Wrench, Zap } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, ApiError, errorMessage } from "@/lib/http";
import { ReferenceArtwork } from "../landing/ReferenceArtwork";
import type { PublicContact } from "./BusinessCard";
import "./shared-contact.css";

const invalidLink = "این لینک کارت ویزیت معتبر نیست.";
const tokenPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const specialtyIcons = [
  { pattern: /برق|الکترونیک|electric/i, icon: Zap },
  { pattern: /لوله|تأسیسات|تاسیسات|plumb/i, icon: Droplets },
  { pattern: /نقاش|رنگ.کار|paint/i, icon: PaintRoller },
  { pattern: /نجار|کابینت|carpenter/i, icon: Hammer },
  { pattern: /خیاط|آرایش|tailor|barber/i, icon: Scissors },
  { pattern: /تعمیر|مکانیک|سرویس|repair|mechanic/i, icon: Wrench },
];

function SharedContactBrand() {
  return <a className="shared-contact-brand" href="/" aria-label="مابان، صفحهٔ اصلی">
    <ReferenceArtwork variant="brand" />
  </a>;
}

function SharedBusinessCard({ contact }: { contact: PublicContact }) {
  const specialty = contact.specialty.replace(/ي/g, "ی").replace(/ك/g, "ک");
  const SpecialtyIcon = specialtyIcons.find(({ pattern }) => pattern.test(specialty))?.icon ?? BriefcaseBusiness;
  const phone = contact.phone.replace(/\d/g, digit => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);

  return <article className="shared-contact-card" aria-labelledby="shared-contact-name">
    <div className="shared-contact-cover" aria-hidden="true">
      <div className="shared-contact-emblem"><SpecialtyIcon strokeWidth={1.5} /></div>
    </div>
    <div className="shared-contact-details">
      <header className="shared-contact-header">
        <SharedContactBrand />
        <div className="shared-contact-identity">
          <h1 id="shared-contact-name"><bdi>{contact.name}</bdi></h1>
          <p><bdi>{contact.specialty}</bdi></p>
        </div>
      </header>
      <dl className="shared-contact-phone">
        <dt>شماره تماس</dt>
        <dd><bdi dir="ltr">{phone}</bdi></dd>
      </dl>
      <Button asChild size="lg" className="shared-contact-call">
        <a href={"tel:" + contact.phone}><Phone aria-hidden="true" /> تماس بگیرین</a>
      </Button>
    </div>
  </article>;
}

export function SharedContactPage() {
  const [token, setToken] = useState(() => window.location.hash.slice(1));
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ token: string; contact?: PublicContact; error?: string; retry?: boolean } | null>(null);
  const valid = tokenPattern.test(token);

  useEffect(() => {
    document.title = "کارت ویزیت | مابان";
    const robots = document.createElement("meta");
    robots.name = "robots";
    robots.content = "noindex, nofollow";
    document.head.append(robots);
    const updateToken = () => setToken(window.location.hash.slice(1));
    window.addEventListener("hashchange", updateToken);
    return () => {
      robots.remove();
      window.removeEventListener("hashchange", updateToken);
    };
  }, []);

  useEffect(() => {
    if (!valid) return;
    const controller = new AbortController();
    void api<{ contact: PublicContact }>("/shared-contact", {
      method: "POST", body: { token }, signal: controller.signal,
    }).then(({ contact }) => {
      if (!controller.signal.aborted) setResult({ token, contact });
    }).catch(error => {
      if (controller.signal.aborted) return;
      const invalid = error instanceof ApiError && error.status === 404;
      setResult({ token, error: invalid ? invalidLink : errorMessage(error), retry: !invalid });
    });
    return () => controller.abort();
  }, [token, valid, revision]);

  const current = result?.token === token ? result : null;
  return <main className="shared-contact-page" dir="rtl">
    {valid && current?.contact ? <>
      <SharedBusinessCard contact={current.contact} />
      <a className="shared-contact-invitation" href="/#skilled-people">
        <Bookmark aria-hidden="true" className="shared-contact-invitation-icon" />
        <strong>کلی اتفاقای خوب منتظر خونوادتونه!</strong>
        <span>با مابان تجربه کنید <ArrowLeft aria-hidden="true" /></span>
      </a>
    </> : <section className="shared-contact-status">
      <SharedContactBrand />
      <h1>کارت ویزیت</h1>
      {!valid || current?.error ? <>
        <p role="alert">{valid ? current?.error : invalidLink}</p>
        {valid && current?.retry && <Button variant="outline" onClick={() => {
          setResult(null);
          setRevision(value => value + 1);
        }}>تلاش دوباره</Button>}
      </> : <p role="status">در حال دریافت کارت ویزیت…</p>}
    </section>}
  </main>;
}
