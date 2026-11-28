# Demo script (about 3 minutes)

Start the backend on port 8000 and the frontend on port 5173. Register with a new `@example.com` address so the shop is empty. Addresses ending in `.test` are rejected. The empty dashboard should show Rs 0.00 and “Your ledger is ready”, not sample charts filled with fake sales.

A shop named Noor General Store may already exist in the local database from an earlier run. Do not reuse that login if you need the empty-ledger opening. Create a new shop on camera.

1. Open http://localhost:5173/register and create a shop. Example: Noor General Store, owner Noor Ahmed, email `noor.demo@example.com` only if it is still unused, phone `03001234567`, category Grocery, password at least 8 characters. Currency is PKR and is not asked for. The app returns to Sign in with “Account created successfully. Please sign in.” It does not open the dashboard until that sign-in succeeds.
2. Open Inventory and press **Add product**. Name **Cheeni**, unit `kg`, current stock `10`, purchase price `100`, selling price `150`, low-stock alert `2`. Press **Add product** again to save.
3. Open AI Assistant. Type `Aaj 5 kilo cheeni 750 rupay ki biki.` and press **Extract transaction**.
4. Show the preview: type sale, product Cheeni, quantity 5, line total 750, unit price Rs 150.00 / kg. Change the quantity if you want the edit on camera, then press **Confirm and save**. Nothing is stored before that button.
5. Open Dashboard. Today's sales should be Rs 750.00. Estimated profit should be Rs 250.00 (sale 750 minus cost 500). The purchase price was Rs 100 per kg, so 5 kg costs Rs 500. Expenses stay Rs 0.00. The recent-transaction line is the Roman Urdu sentence.
6. Open Inventory. Cheeni stock should be 5 kg. Press **History** and show the sale movement.
7. Open Customers and add **Ali**, phone `03001112233`. Outstanding starts at Rs 0.00.
8. In the assistant, use the suggestion or type `Ali ne 2000 rupay udhaar liye.` Extract it. The preview is type credit, customer Ali, amount 2000. If the sentence has no date, the preview says today was selected. Press **Confirm and save**. This increases Ali's balance and does not increase sales.
9. Open Ali's ledger from Customers (**Ledger**) or Udhaar Ledger (**Open ledger**). Outstanding should be Rs 2,000.00. Record a repayment of Rs 500 and show the balance fall to Rs 1,500.00.
10. Open Reports on the daily view for today. Sales stay Rs 750.00, cost of goods Rs 500.00, estimated profit Rs 250.00. Purchases are labeled separately and are not expenses. Outstanding udhaar is Rs 1,500.00. Cheeni is the top product. Export CSV or PDF if you want to show the download.
11. Open Business Insights and ask `How much did I earn today?` Sales and estimated profit should match the dashboard. `Which product sold the most this week?` should name Cheeni.
12. Optional, after adding a product named **Oil**: `20 oil bottles 9000 rupay mein purchase ki.` Stock should rise and the purchase should not be added to expenses.

If the parser misses a field, it asks instead of filling one in. Do not refresh with a preloaded database; the point of the demo is that the numbers appear only after confirmation.
