import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

function loadModule(path, require) {
  const source = readFileSync(new URL(path, import.meta.url), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const context = { exports: {}, require };
  runInNewContext(code, context);
  return context.exports;
}

const { recentTransactions } = loadModule("../src/features/dashboard/recent-transactions.ts", (path) => {
  assert.equal(path, "../income/sources");
  return loadModule("../src/features/income/sources.ts");
});
const income = (id, created_at) => ({ id, created_at, source: "salary", amount_toman: "1000000000000" });
const expense = (id, created_at) => ({ id, created_at, category_name: "خرید خونه", title: "خرج", amount_toman: 100 });

test("recent transactions show the labels of the new income sources", () => {
  for (const [source, label] of Object.entries({ other: "سایر", borrowing: "قرض", loan: "وام" })) {
    const [row] = recentTransactions([{ ...income("id", "2030-01-01T12:00:00Z"), source }], []);
    assert.equal(row.label, label);
  }
});

test("last three transactions combine income and expenses by actual time across timezones", () => {
  const incomes = [{ ...income("a", "2030-01-01T12:00:00Z"), description: "حقوق این ماه" }, income("b", "2030-01-01T10:00:00Z")];
  const expenses = [{ ...expense("c", "2030-01-01T16:00:00+03:30"), description: "خرید میوه" }, { ...expense("d", "2030-01-01T11:00:00Z"), description: null }];
  const before = JSON.stringify([incomes, expenses]);
  const rows = recentTransactions(incomes, expenses);
  assert.equal(rows.map(row => row.id).join(","), "c,a,d");
  assert.equal(rows.map(row => row.kind).join(","), "expense,income,expense");
  assert.equal(rows[0].label, "خرید خونه");
  assert.equal(rows[1].label, "حقوق");
  assert.equal(rows[0].description, "خرید میوه");
  assert.equal(rows[1].description, "حقوق این ماه");
  assert.equal(rows[2].description, null);
  assert.equal(rows[1].amount_toman, "1000000000000");
  assert.equal(JSON.stringify([incomes, expenses]), before);
});

test("empty, fewer than three, one-sided and simultaneous transactions remain deterministic", () => {
  assert.equal(recentTransactions([], []).length, 0);
  const at = "2030-01-01T12:00:00Z";
  assert.equal(recentTransactions([income("a", at)], []).length, 1);
  const rows = recentTransactions([], [expense("a", at), expense("d", at), expense("c", at), expense("b", at)]);
  assert.equal(rows.map(row => row.id).join(","), "d,c,b");
  assert.ok(rows.every(row => row.kind === "expense"));
  assert.equal(recentTransactions([income("shared", at)], [expense("shared", at)]).length, 2);
});

test("backdated expenses use occurrence time without changing recording time", () => {
  const backdated = { ...expense("old", "2030-01-05T12:00:00Z"), occurred_at: "2030-01-01T00:15:00+03:30" };
  const rows = recentTransactions([income("new", "2030-01-03T12:00:00Z")], [backdated]);
  assert.equal(rows.map(row => row.id).join(","), "new,old");
  assert.equal(rows[1].created_at, backdated.created_at);
  assert.equal(rows[1].occurred_at, backdated.occurred_at);
});
