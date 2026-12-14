import type { ReactNode } from "react";
import { Phone, Wrench } from "lucide-react";
import { Button } from "@/components/ui/button";

export type PublicContact = { name: string; specialty: string; phone: string };

export function BusinessCard({ contact, note, shareAction, actions }: {
  contact: PublicContact;
  note?: string | null;
  shareAction?: ReactNode;
  actions?: ReactNode;
}) {
  const number = contact.phone.replace(/\d/g, digit => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);
  return <>
    <div className="skilled-card-body">
      <div className="skilled-card-identity">
        <span className="skilled-card-icon" aria-hidden="true"><Wrench /></span>
        <div>
          <h2><bdi>{contact.name}</bdi></h2>
          <p className="skilled-specialty"><bdi>{contact.specialty}</bdi></p>
        </div>
        {shareAction}
      </div>
      {note && <p dir="auto" className="skilled-note">{note}</p>}
    </div>
    <div className="skilled-card-footer">
      <Button asChild variant="outline" className="skilled-card-phone">
        <a href={"tel:" + contact.phone}>
          <Phone aria-hidden="true" /><span className="sr-only">تماس با {contact.name} </span><bdi dir="ltr">{number}</bdi>
        </a>
      </Button>
      {actions}
    </div>
  </>;
}
