import { z } from "zod";

export const categories = [
  "Grocery",
  "General store",
  "Wholesale",
  "Pharmacy",
  "Electronics",
  "Clothing",
  "Home business",
  "Other",
];

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email."),
  password: z.string().min(8, "Password must be at least 8 characters."),
});

export const registerSchema = loginSchema.extend({
  shop_name: z.string().trim().min(2, "Shop name is required."),
  owner_name: z.string().trim().min(2, "Owner name is required."),
  phone: z.string().trim().regex(/^\+?[0-9][0-9\s-]{9,16}$/, "Enter a valid phone number."),
  category: z.string().min(2, "Choose a category."),
});

const quantity = z.string().regex(/^\d+(\.\d{1,3})?$/, "Enter a valid quantity.");
const money = z.string().regex(/^\d+(\.\d{1,2})?$/, "Enter a valid amount.");

export const productSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(120),
  category: z.string().trim().min(1, "Category is required.").max(80),
  unit: z.string().trim().min(1, "Unit is required.").max(20),
  stock: quantity,
  purchasePrice: money,
  sellingPrice: money,
  lowStock: quantity,
});

export const customerSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(160),
  phone: z.string().trim().refine((value) => value === "" || /^\+?[0-9]{10,15}$/.test(value.replace(/[\s-]/g, "")), "Enter a valid phone number."),
  notes: z.string().max(400).optional(),
});

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
export type ProductValues = z.infer<typeof productSchema>;
export type CustomerValues = z.infer<typeof customerSchema>;
