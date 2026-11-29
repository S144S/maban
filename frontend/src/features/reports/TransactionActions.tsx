import { useRef } from "react";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Ellipsis, Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";

export function TransactionActions({ name, disabled, onSelect }: {
  name?: string;
  disabled: boolean;
  onSelect: (action: "edit" | "delete", trigger: HTMLButtonElement) => void;
}) {
  const trigger = useRef<HTMLButtonElement>(null);
  const opensDialog = useRef(false);

  function select(action: "edit" | "delete") {
    if (!trigger.current) return;
    opensDialog.current = true;
    onSelect(action, trigger.current);
  }

  return <DropdownMenu.Root dir="rtl" modal={false}>
    <DropdownMenu.Trigger asChild>
      <Button ref={trigger} type="button" variant="ghost" size="icon" disabled={disabled}
        aria-label={name ? `گزینه‌های تراکنش ${name}` : "گزینه‌های تراکنش"}>
        <Ellipsis aria-hidden="true" />
      </Button>
    </DropdownMenu.Trigger>
    <DropdownMenu.Portal>
      <DropdownMenu.Content className="report-transaction-menu" align="end" sideOffset={4} collisionPadding={12}
        onCloseAutoFocus={event => {
          if (opensDialog.current) event.preventDefault();
          opensDialog.current = false;
        }}>
        <DropdownMenu.Item className="report-transaction-menu-item" onSelect={() => select("edit")}>
          <Pencil size={16} aria-hidden="true" />ویرایش
        </DropdownMenu.Item>
        <DropdownMenu.Item className="report-transaction-menu-item report-transaction-delete" onSelect={() => select("delete")}>
          <Trash2 size={16} aria-hidden="true" />حذف
        </DropdownMenu.Item>
      </DropdownMenu.Content>
    </DropdownMenu.Portal>
  </DropdownMenu.Root>;
}
