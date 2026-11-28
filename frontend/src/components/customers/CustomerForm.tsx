import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Field } from "../common/States";
import { customerSchema, type CustomerValues } from "../../utils/validation";

export function CustomerForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: CustomerValues;
  submitLabel: string;
  onSubmit: (values: CustomerValues) => Promise<void> | void;
}) {
  const form = useForm<CustomerValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: { name: initial?.name ?? "", phone: initial?.phone ?? "", notes: initial?.notes ?? "" },
  });
  return (
    <form data-testid="customer-form" className="space-y-3" onSubmit={form.handleSubmit(onSubmit)}>
      <Field label="Name" error={form.formState.errors.name?.message}>
        <Input {...form.register("name")} />
      </Field>
      <Field label="Phone" error={form.formState.errors.phone?.message}>
        <Input placeholder="Optional" {...form.register("phone")} />
      </Field>
      <Field label="Notes" error={form.formState.errors.notes?.message}>
        <Input {...form.register("notes")} />
      </Field>
      <Button type="submit">{submitLabel}</Button>
    </form>
  );
}
