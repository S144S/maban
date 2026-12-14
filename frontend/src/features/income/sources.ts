export const incomeSourceLabels: Record<string, string> = {
  salary: "حقوق",
  subsidy: "یارانه",
  voucher: "کالابرگ",
  gift: "هدیه",
  other: "سایر",
  borrowing: "قرض",
  loan: "وام",
};

export const incomeSources = Object.entries(incomeSourceLabels).map(([value, label]) => ({ value, label }));
