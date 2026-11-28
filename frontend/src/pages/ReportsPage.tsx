import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { downloadReport, getDashboard, getReport } from "../services/api";
import type { Report } from "../types";
import { formatMoney, formatQty } from "../utils/money";

export function ReportsPage() {
  const [kind, setKind] = useState<"daily" | "weekly" | "monthly">("daily");
  const [day, setDay] = useState("");
  const [month, setMonth] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getDashboard().then((dashboard) => {
      setDay(dashboard.as_of);
      setMonth(dashboard.as_of.slice(0, 7));
    }).catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    if (kind !== "monthly" && !day) return;
    if (kind === "monthly" && !month) return;
    const query = kind === "monthly" ? `month=${month}` : `day=${day}`;
    getReport(kind, query).then(setReport).catch((err: Error) => setError(err.message));
  }, [kind, day, month]);

  const query = kind === "monthly" ? `month=${month}` : `day=${day}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Reports</h1>
          <p className="text-sm text-muted">Profit = sales − cost of goods − expenses. Stock purchases are shown separately and are not counted twice.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => void downloadReport(kind, query, "csv")}>CSV</Button>
          <Button variant="secondary" onClick={() => void downloadReport(kind, query, "pdf")}>PDF</Button>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {(["daily", "weekly", "monthly"] as const).map((item) => (
          <Button key={item} variant={kind === item ? "default" : "secondary"} onClick={() => setKind(item)}>{item}</Button>
        ))}
        {kind === "monthly" ? <Input type="month" value={month} onChange={(event) => setMonth(event.target.value)} /> : <Input type="date" value={day} onChange={(event) => setDay(event.target.value)} />}
      </div>
      <ErrorBanner message={error} />
      {report ? (
        <>
          <p className="text-sm text-muted">{report.period_start} to {report.period_end}</p>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric label="Sales" value={report.sales_paisa} />
            <Metric label="Cost of goods" value={report.cogs_paisa} />
            <Metric label="Expenses" value={report.expenses_paisa} />
            <Metric label="Estimated profit" value={report.profit_paisa} />
            <Metric label="Purchases (not an expense)" value={report.purchases_paisa} />
            <Metric label="Inventory value" value={report.inventory_valuation_paisa} />
            <Metric label="Outstanding udhaar" value={report.outstanding_paisa} />
          </div>
          {report.zero_cost_items ? <p className="text-sm text-muted">{report.zero_cost_items} sold line(s) have no purchase price, so their cost is zero in this estimate.</p> : null}
          <div className="grid gap-4 lg:grid-cols-2">
            <section className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
              <h2 className="mb-3 font-bold">Top products</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={report.top_products}>
                    <CartesianGrid stroke="#E6F4EF" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(value) => formatMoney(Number(value)).replace("Rs ", "")} />
                    <Tooltip formatter={(value) => formatMoney(Number(value))} />
                    <Bar dataKey="sales_paisa" name="Sales" fill="#176B63" radius={6} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              {!report.top_products.length ? <p className="text-sm text-muted">No sales in this period.</p> : report.top_products.map((row) => (
                <p key={row.name} className="mt-2 text-sm">{row.name} · {formatQty(row.quantity_millis)} {row.unit} · {formatMoney(row.sales_paisa)}</p>
              ))}
            </section>
            <section className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
              <h2 className="mb-3 font-bold">Customer credit</h2>
              {report.credit_summary.map((row) => (
                <div key={row.customer_id} className="flex justify-between border-t border-sea-pale py-2 text-sm"><span>{row.name}</span><span>{formatMoney(row.outstanding_paisa)}</span></div>
              ))}
              {!report.credit_summary.length ? <p className="text-sm text-muted">No open balances.</p> : null}
              <h2 className="mb-3 mt-6 font-bold">Expenses</h2>
              {report.expenses.map((row) => (
                <div key={`${row.occurred_on}-${row.description}`} className="flex justify-between border-t border-sea-pale py-2 text-sm"><span>{row.description}</span><span>{formatMoney(row.amount_paisa)}</span></div>
              ))}
              {!report.expenses.length ? <p className="text-sm text-muted">No expenses in this period.</p> : null}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft"><p className="text-sm text-muted">{label}</p><p className="mt-2 text-xl font-extrabold">{formatMoney(value)}</p></div>;
}
