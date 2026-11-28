import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, Package, Receipt, TrendingUp, Users, Wallet } from "lucide-react";
import { Card } from "../components/ui/card";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { EmptyState, ErrorBanner } from "../components/common/States";
import { getDashboard } from "../services/api";
import type { Dashboard } from "../types";
import { formatMoney, formatQty } from "../utils/money";
import { useAuth } from "../hooks/useAuth";

export function DashboardPage() {
  const { shop } = useAuth();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [asOf, setAsOf] = useState("");

  useEffect(() => {
    let active = true;
    getDashboard(asOf || undefined)
      .then((result) => {
        if (!active) return;
        setData(result);
        if (!asOf) setAsOf(result.as_of);
      })
      .catch((err: Error) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [asOf]);

  if (!data && !error) return <p className="text-muted">Loading your shop numbers…</p>;

  const currency = data?.currency ?? shop?.currency ?? "PKR";
  const metrics = data
    ? [
        { label: "Today's sales", value: data.sales_paisa, icon: Receipt },
        { label: "Today's expenses", value: data.expenses_paisa, icon: Wallet },
        { label: "Estimated profit", value: data.profit_paisa, icon: TrendingUp },
        { label: "Outstanding udhaar", value: data.outstanding_paisa, icon: Users },
        { label: "Products", value: data.product_count, raw: true, icon: Package },
        { label: "Low stock", value: data.low_stock_count, raw: true, icon: AlertTriangle },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest">Dashboard</h1>
          <p className="text-sm text-muted">Figures below are calculated from confirmed records{data ? ` for ${data.as_of}` : ""}.</p>
        </div>
        <label className="text-sm font-semibold text-forest">
          As of
          <input className="ml-2 h-11 rounded-xl border border-sea-soft bg-white px-3" type="date" value={asOf} onChange={(event) => setAsOf(event.target.value)} />
        </label>
      </div>
      <ErrorBanner message={error} />
      {data && !data.has_any_transactions ? (
        <EmptyState
          title="Your ledger is ready"
          body="There are no confirmed transactions yet, so every total is zero. Add a product, then record a sale in the assistant."
          action={<Button asChild><Link to="/assistant">Open AI assistant</Link></Button>}
        />
      ) : null}
      <div data-testid="dashboard-metrics" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {metrics.map((metric) => (
          <Card key={metric.label} className="rise p-4">
            <div className="flex items-center justify-between text-muted">
              <span className="text-sm font-semibold">{metric.label}</span>
              <metric.icon size={18} className="text-sea" />
            </div>
            <p className="mt-3 text-2xl font-extrabold text-forest">{metric.raw ? metric.value : formatMoney(metric.value, currency)}</p>
          </Card>
        ))}
      </div>
      {data?.profit_warning ? <p className="text-sm text-muted">{data.profit_warning}</p> : null}
      {data && data.sales_count === 0 ? <p className="text-sm text-muted">No sales recorded for this day.</p> : null}
      <div className="grid gap-4 xl:grid-cols-2">
        <Card className="p-4">
          <h2 className="mb-3 font-bold">Weekly sales and expenses</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.weekly ?? []}>
                <CartesianGrid stroke="#E6F4EF" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(value) => String(value).slice(5)} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(value) => formatMoney(Number(value), currency).replace("Rs ", "")} />
                <Tooltip formatter={(value) => formatMoney(Number(value), currency)} />
                <Bar dataKey="sales_paisa" name="Sales" fill="#176B63" radius={6} />
                <Bar dataKey="expenses_paisa" name="Expenses" fill="#C9A24A" radius={6} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card className="p-4">
          <h2 className="mb-3 font-bold">Monthly sales</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.monthly ?? []}>
                <CartesianGrid stroke="#E6F4EF" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(value) => formatMoney(Number(value), currency).replace("Rs ", "")} />
                <Tooltip formatter={(value) => formatMoney(Number(value), currency)} />
                <Bar dataKey="sales_paisa" name="Sales" fill="#2E8B7F" radius={6} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-4 lg:col-span-2">
          <h2 className="mb-3 font-bold">Recent transactions</h2>
          {data?.recent.length ? data.recent.map((tx) => (
            <div key={tx.id} className="flex items-center justify-between gap-3 border-t border-sea-pale py-3 text-sm">
              <div className="min-w-0">
                <Badge tone={tx.status === "void" ? "void" : tx.type}>{tx.type}</Badge>
                <p className="mt-1 truncate font-semibold">{tx.description}</p>
                <p className="text-xs text-muted">{tx.occurred_on}{tx.customer_name ? ` · ${tx.customer_name}` : ""}</p>
              </div>
              <span className="font-bold">{formatMoney(tx.total_paisa, currency)}</span>
            </div>
          )) : <p className="text-sm text-muted">No transactions yet.</p>}
        </Card>
        <div className="space-y-4">
          <Card className="p-4">
            <h2 className="mb-3 font-bold">Top products this week</h2>
            {data?.top_products.length ? data.top_products.map((row) => (
              <div key={row.name} className="flex justify-between gap-3 border-t border-sea-pale py-2 text-sm">
                <span>{row.name}<span className="block text-xs text-muted">{formatQty(row.quantity_millis)} {row.unit}</span></span>
                <span className="font-semibold">{formatMoney(row.sales_paisa, currency)}</span>
              </div>
            )) : <p className="text-sm text-muted">No sales in the last 7 days.</p>}
          </Card>
          <Card className="p-4">
            <h2 className="mb-3 font-bold">Low stock</h2>
            {data?.low_stock.length ? data.low_stock.map((row) => (
              <div key={row.id} className="flex items-center justify-between gap-2 border-t border-sea-pale py-2 text-sm">
                <span>{row.name}</span>
                <Link className="font-semibold text-sea-deep" to="/inventory">{formatQty(row.stock_millis)} {row.unit}</Link>
              </div>
            )) : <p className="text-sm text-muted">{data?.product_count ? "All tracked products are above their alert level." : "Add products to watch stock."}</p>}
          </Card>
          <Card className="p-4">
            <h2 className="mb-3 font-bold">Customer payments</h2>
            {data?.payments.length ? data.payments.map((row) => (
              <div key={row.id} className="flex justify-between border-t border-sea-pale py-2 text-sm">
                <span>{row.customer_name}</span>
                <span>{formatMoney(row.amount_paisa, currency)}</span>
              </div>
            )) : <p className="text-sm text-muted">No repayments in the last 7 days.</p>}
          </Card>
        </div>
      </div>
    </div>
  );
}
