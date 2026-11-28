import { describe, expect, it } from "vitest";
import { formatMoney, formatQty, groupDigits, millisToInput, qtyToMillis, rupeesToPaisa } from "../utils/money";

describe("money", () => {
  it("groups rupees in the local style", () => {
    expect(groupDigits(750)).toBe("750");
    expect(groupDigits(1000)).toBe("1,000");
    expect(groupDigits(100000)).toBe("1,00,000");
  });

  it("formats paisa without floating-point arithmetic", () => {
    expect(formatMoney(0)).toBe("Rs 0.00");
    expect(formatMoney(1)).toBe("Rs 0.01");
    expect(formatMoney(75000)).toBe("Rs 750.00");
    expect(formatMoney(-3250)).toBe("-Rs 32.50");
    expect(rupeesToPaisa("750.50")).toBe(75050);
    expect(rupeesToPaisa("12.345")).toBeNull();
  });

  it("converts quantities in millis", () => {
    expect(qtyToMillis("5")).toBe(5000);
    expect(qtyToMillis("5.25")).toBe(5250);
    expect(formatQty(5250)).toBe("5.25");
    expect(millisToInput(5000)).toBe("5");
  });
});
