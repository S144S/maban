import { useLayoutEffect, useRef, useState } from "react";

export function WalletBalanceAmount({ label, showCurrency = true }: { label: string; showCurrency?: boolean }) {
  const row = useRef<HTMLParagraphElement>(null);
  const amount = useRef<HTMLElement>(null);
  const currency = useRef<HTMLElement>(null);
  const [scrollable, setScrollable] = useState(false);

  useLayoutEffect(() => {
    const container = row.current;
    const text = amount.current;
    const unit = currency.current;
    if (!container || !text) return;

    const fit = () => {
      if (!container.clientWidth) return;
      const unitSpace = unit
        ? unit.getBoundingClientRect().width + parseFloat(getComputedStyle(container).columnGap)
        : 0;
      const available = container.getBoundingClientRect().width - unitSpace;
      text.style.removeProperty("font-size");
      const naturalWidth = text.getBoundingClientRect().width;
      if (naturalWidth > available) {
        const fontSize = parseFloat(getComputedStyle(text).fontSize);
        const minimum = parseFloat(getComputedStyle(document.documentElement).fontSize) * (11 / 16);
        text.style.fontSize = `${Math.max(minimum, fontSize * (available - 1) / naturalWidth)}px`;
      }
      setScrollable(text.getBoundingClientRect().width > available);
    };

    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(container);
    if (unit) observer.observe(unit);
    document.fonts.addEventListener("loadingdone", fit);
    document.fonts.addEventListener("loadingerror", fit);
    return () => {
      observer.disconnect();
      document.fonts.removeEventListener("loadingdone", fit);
      document.fonts.removeEventListener("loadingerror", fit);
    };
  }, [label, showCurrency]);

  return <p className="wallet-balance-amount" ref={row}>
    <span className="wallet-balance-digits" tabIndex={scrollable ? 0 : undefined}>
      <bdi ref={amount}>{label}</bdi>
    </span>
    {showCurrency && <small ref={currency}>تومان</small>}
  </p>;
}
