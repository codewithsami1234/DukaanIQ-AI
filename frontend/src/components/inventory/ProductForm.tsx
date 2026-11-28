import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Field } from "../common/States";
import { productSchema, type ProductValues } from "../../utils/validation";
import { millisToInput, paisaToInput, qtyToMillis, rupeesToPaisa } from "../../utils/money";

export type ProductPayload = {
  name: string;
  category: string;
  unit: string;
  stock_millis: number;
  purchase_price_paisa: number;
  selling_price_paisa: number;
  low_stock_millis: number;
};

export function ProductForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: Partial<ProductPayload>;
  submitLabel: string;
  onSubmit: (values: ProductPayload) => Promise<void> | void;
}) {
  const form = useForm<ProductValues>({
    resolver: zodResolver(productSchema),
    defaultValues: {
      name: initial?.name ?? "",
      category: initial?.category ?? "Grocery",
      unit: initial?.unit ?? "piece",
      stock: initial?.stock_millis != null ? millisToInput(initial.stock_millis) : "",
      purchasePrice: initial?.purchase_price_paisa != null ? paisaToInput(initial.purchase_price_paisa) : "",
      sellingPrice: initial?.selling_price_paisa != null ? paisaToInput(initial.selling_price_paisa) : "",
      lowStock: initial?.low_stock_millis != null ? millisToInput(initial.low_stock_millis) : "1",
    },
  });

  return (
    <form
      data-testid="product-form"
      className="space-y-3"
      onSubmit={form.handleSubmit(async (values) => {
        const stock = qtyToMillis(values.stock);
        const purchase = rupeesToPaisa(values.purchasePrice);
        const selling = rupeesToPaisa(values.sellingPrice);
        const low = qtyToMillis(values.lowStock);
        if (stock == null || purchase == null || selling == null || low == null) return;
        await onSubmit({
          name: values.name.trim(),
          category: values.category.trim(),
          unit: values.unit.trim(),
          stock_millis: stock,
          purchase_price_paisa: purchase,
          selling_price_paisa: selling,
          low_stock_millis: low,
        });
      })}
    >
      <Field label="Name" error={form.formState.errors.name?.message}>
        <Input {...form.register("name")} />
      </Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Category" error={form.formState.errors.category?.message}>
          <Input {...form.register("category")} />
        </Field>
        <Field label="Unit" error={form.formState.errors.unit?.message}>
          <Input {...form.register("unit")} />
        </Field>
        <Field label="Current stock" error={form.formState.errors.stock?.message}>
          <Input {...form.register("stock")} />
        </Field>
        <Field label="Low-stock alert" error={form.formState.errors.lowStock?.message}>
          <Input {...form.register("lowStock")} />
        </Field>
        <Field label="Purchase price (Rs)" error={form.formState.errors.purchasePrice?.message}>
          <Input {...form.register("purchasePrice")} />
        </Field>
        <Field label="Selling price (Rs)" error={form.formState.errors.sellingPrice?.message}>
          <Input {...form.register("sellingPrice")} />
        </Field>
      </div>
      <Button type="submit">{submitLabel}</Button>
    </form>
  );
}
