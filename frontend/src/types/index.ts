export type Shop = {
  id: number;
  name: string;
  owner_name: string;
  phone: string;
  category: string;
  currency: string;
};

export type User = {
  id: number;
  email: string;
  created_at: string;
};

export type AuthResponse = {
  access_token: string;
  token_type: string;
  user: User;
  shop: Shop;
};

export type Product = {
  id: number;
  name: string;
  category: string;
  unit: string;
  stock_millis: number;
  purchase_price_paisa: number;
  selling_price_paisa: number;
  low_stock_millis: number;
  low_stock: boolean;
  created_at: string;
};

export type Movement = {
  id: number;
  delta_millis: number;
  reason: string;
  effective: boolean;
  transaction_id: number | null;
  created_at: string;
};

export type Customer = {
  id: number;
  name: string;
  phone: string;
  notes: string;
  outstanding_paisa: number;
  created_at: string;
};

export type TxItem = {
  id?: number;
  product_id: number | null;
  product_name: string;
  unit: string;
  quantity_millis: number;
  unit_price_paisa?: number;
  line_total_paisa: number;
  cost_paisa?: number;
};

export type Transaction = {
  id: number;
  type: string;
  status: string;
  customer_id: number | null;
  customer_name: string | null;
  occurred_on: string;
  description: string;
  total_paisa: number;
  items: TxItem[];
  created_at: string;
};

export type TransactionInput = {
  type: string;
  customer_id?: number | null;
  occurred_on: string;
  description?: string;
  items?: TxItem[];
  amount_paisa?: number;
  suggestion_id?: number | null;
};

export type DraftItem = {
  product_name: string;
  product_id: number | null;
  matched: boolean;
  quantity_millis: number;
  unit: string;
  line_total_paisa: number;
};

export type Draft = {
  recognized: boolean;
  needs_clarification: boolean;
  clarification: string | null;
  type: string | null;
  customer_name: string | null;
  customer_id: number | null;
  occurred_on: string | null;
  date_assumed: boolean;
  description: string;
  items: DraftItem[];
  amount_paisa: number | null;
  notes: string[];
  language: string;
};

export type ParseResult = {
  conversation_id: number;
  suggestion_id: number | null;
  message: string;
  draft: Draft;
};

export type Fact = { label: string; paisa?: number | null; text?: string | null };
export type InsightRow = { name: string; detail: string; paisa: number | null };

export type Insight = {
  answer: string;
  language: string;
  data_available: boolean;
  intent: string;
  period_start: string | null;
  period_end: string | null;
  facts: Fact[];
  rows: InsightRow[];
  conversation_id?: number;
};

export type Dashboard = {
  as_of: string;
  currency: string;
  sales_paisa: number;
  expenses_paisa: number;
  cogs_paisa: number;
  profit_paisa: number;
  purchases_paisa: number;
  outstanding_paisa: number;
  product_count: number;
  low_stock_count: number;
  sales_count: number;
  profit_warning: string | null;
  has_any_transactions: boolean;
  weekly: { date: string; sales_paisa: number; expenses_paisa: number }[];
  monthly: { month: string; sales_paisa: number; expenses_paisa: number }[];
  recent: { id: number; type: string; status: string; occurred_on: string; description: string; total_paisa: number; customer_name: string | null }[];
  top_products: { name: string; quantity_millis: number; sales_paisa: number; unit: string }[];
  low_stock: { id: number; name: string; stock_millis: number; low_stock_millis: number; unit: string }[];
  payments: { id: number; customer_name: string; amount_paisa: number; occurred_on: string }[];
  credit_customers: { name: string; outstanding_paisa: number }[];
};

export type Report = {
  label: string;
  period_start: string;
  period_end: string;
  currency: string;
  sales_paisa: number;
  cogs_paisa: number;
  expenses_paisa: number;
  purchases_paisa: number;
  profit_paisa: number;
  inventory_valuation_paisa: number;
  outstanding_paisa: number;
  zero_cost_items: number;
  top_products: { name: string; quantity_millis: number; sales_paisa: number; unit: string }[];
  expenses: { description: string; occurred_on: string; amount_paisa: number }[];
  credit_summary: { customer_id: number; name: string; outstanding_paisa: number }[];
};

export type LedgerEntry = {
  id: number;
  direction: string;
  amount_paisa: number;
  note: string;
  occurred_on: string;
  transaction_id: number;
  voided: boolean;
  balance_paisa: number;
};
