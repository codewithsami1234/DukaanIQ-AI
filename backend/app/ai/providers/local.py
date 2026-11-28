from datetime import date

from app.ai.parser import Draft, parse_text


class LocalAIProvider:
    """Offline parser and explanation templates. No network calls."""

    name = "local"

    def parse(self, text: str, today: date) -> Draft:
        draft = parse_text(text, today)
        draft.provider = self.name
        return draft

    def explain(self, template_key: str, values: dict[str, str], language: str) -> str:
        roman = language != "english"
        templates = _ROMAN if roman else _ENGLISH
        template = templates.get(template_key) or templates["unknown"]
        return template.format(**values)


_ENGLISH = {
    "earned_today": "On {date}, sales are {sales}, cost of goods is {cogs}, and expenses are {expenses}. Estimated profit is {profit}.",
    "earned_today_with_purchases": "On {date}, sales are {sales}, cost of goods is {cogs}, and expenses are {expenses}. Estimated profit is {profit}. Stock purchases of {purchases} are kept in inventory and are not counted again as expenses.",
    "top_product": "From {start} to {end}, {name} sold the most: {qty} units for {sales}.",
    "top_product_empty": "I have no sales from {start} to {end}, so I cannot name a top-selling product.",
    "restock": "These products are at or below their low-stock level: {names}.",
    "restock_ok": "No tracked product is at or below its low-stock level.",
    "restock_empty": "There are no products yet, so I cannot check stock.",
    "outstanding": "Total outstanding udhaar is {total}.",
    "outstanding_zero": "Outstanding udhaar is {total}. No customer has an open balance.",
    "expenses": "Highest expenses in {month} are listed from your records. The largest is {top} for {amount}.",
    "expenses_empty": "No expenses are recorded in {month}.",
    "compare": "Sales were {current_sales} this month and {previous_sales} last month. The difference is {difference}.",
    "unknown": "I can answer from your records about today's earnings, this week's top product, low stock, outstanding udhaar, highest expenses, and this month versus last month. I will not guess a figure.",
}

_ROMAN = {
    "earned_today": "{date} ko sale {sales} hai, saman ki lagat {cogs} hai, aur kharcha {expenses} hai. Andazan munafa {profit} hai.",
    "earned_today_with_purchases": "{date} ko sale {sales} hai, saman ki lagat {cogs} hai, aur kharcha {expenses} hai. Andazan munafa {profit} hai. Stock purchase {purchases} inventory mein hai aur kharche mein dobara shamil nahi.",
    "top_product": "{start} se {end} tak sab se zyada {name} bika: {qty} quantity, sale {sales}.",
    "top_product_empty": "{start} se {end} tak koi sale record nahi, is liye top product nahi bataya ja sakta.",
    "restock": "Ye products low stock par hain: {names}.",
    "restock_ok": "Koi product low stock ki had par nahi hai.",
    "restock_empty": "Abhi koi product save nahi, is liye stock check nahi ho sakta.",
    "outstanding": "Kul outstanding udhaar {total} hai.",
    "outstanding_zero": "Outstanding udhaar {total} hai. Kisi customer ka baqi balance nahi.",
    "expenses": "{month} ke sab se bare kharche records se nikale gaye. Sab se bara {top} hai, raqam {amount}.",
    "expenses_empty": "{month} mein koi kharcha record nahi.",
    "compare": "Is mahine sale {current_sales} hai aur pichle mahine {previous_sales} thi. Farq {difference} hai.",
    "unknown": "Main aapke records se aaj ki kamai, is haftay ka top product, low stock, udhaar, bare kharche, aur is mahine ka pichle mahine se muqabla bata sakta hoon. Andaza nahi lagata.",
}
