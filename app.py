import os
import re
import sqlite3
from datetime import datetime, date
from flask import Flask, jsonify, request, send_from_directory

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(APP_DIR, "data", "dukaan.db"))
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

app = Flask(__name__, static_folder="static")
app.config["JSON_SORT_KEYS"] = False

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            phone TEXT NOT NULL DEFAULT '',
            balance REAL NOT NULL DEFAULT 0 CHECK(balance >= 0),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            quantity REAL NOT NULL DEFAULT 0 CHECK(quantity >= 0),
            unit TEXT NOT NULL DEFAULT 'pcs',
            low_stock_at REAL NOT NULL DEFAULT 5
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL CHECK(kind IN ('credit','repayment','sale','expense','stock')),
            customer_id INTEGER,
            product_id INTEGER,
            description TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            created_at TEXT NOT NULL,
            FOREIGN KEY(customer_id) REFERENCES customers(id),
            FOREIGN KEY(product_id) REFERENCES products(id)
        );
        CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(created_at);
        CREATE INDEX IF NOT EXISTS idx_transactions_kind ON transactions(kind);
        """)
        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO customers(name,phone,balance) VALUES(?,?,?)",
                [("Ramesh", "", 1000), ("Suresh", "", 0)]
            )
        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO products(name,quantity,unit,low_stock_at) VALUES(?,?,?,?)",
                [("Cheeni", 20, "kg", 5), ("Chawal", 50, "kg", 10), ("Tel", 12, "L", 3)]
            )

def as_dicts(cursor):
    return [dict(row) for row in cursor.fetchall()]

def clean_text(value, limit=120):
    return str(value or "").strip()[:limit]

def parse_command(text):
    """Conservative Hindi/Hinglish command parser. It proposes; user confirms before saving."""
    raw = clean_text(text, 300)
    s = raw.lower().replace(",", "")
    if not s:
        return {"action": "help", "message": "Pehle apna command likhiye."}

    amount_match = re.search(r'(?<!\w)(\d+(?:\.\d{1,2})?)(?!\w)', s)
    amount = float(amount_match.group(1)) if amount_match else None

    with get_db() as conn:
        customers = as_dicts(conn.execute("SELECT id,name FROM customers ORDER BY LENGTH(name) DESC"))
        products = as_dicts(conn.execute("SELECT id,name FROM products ORDER BY LENGTH(name) DESC"))

    customer = next((c for c in customers if re.search(r'\b' + re.escape(c["name"].lower()) + r'\b', s)), None)
    product = next((p for p in products if re.search(r'\b' + re.escape(p["name"].lower()) + r'\b', s)), None)

    repayment_words = ("jama", "जमा", "wapas", "वापस", "chuka", "चुका", "repayment",
                       "payment received", "paise de diye", "lautaye", "लौटाए")
    credit_words = ("udhar", "udhaar", "udher", "उधार", "credit", "baad mein", "baad me")
    sale_words = ("sale", "becha", "बेचा", "biki", "bikri", "बिक्री")
    expense_words = ("kharcha", "खर्चा", "expense", "kharida", "खरीदा", "bijli bill")
    stock_words = ("stock", "स्टॉक", "maal aaya", "माल आया", "quantity")

    if any(w in s for w in repayment_words):
        if not customer or amount is None:
            return {"action":"help", "message":"Repayment ke liye likhein: Ramesh ne 500 rupaye jama kiye."}
        return {"action":"repayment", "customer_id":customer["id"], "customer_name":customer["name"],
                "amount":amount, "description":"Customer repayment",
                "message":f'{customer["name"]} se ₹{amount:g} repayment record kar doon?'}
    if any(w in s for w in credit_words):
        if not customer or amount is None:
            return {"action":"help", "message":"Udhar ke liye likhein: Ramesh ne 500 rupaye udhar liye."}
        return {"action":"credit", "customer_id":customer["id"], "customer_name":customer["name"],
                "amount":amount, "description":"Customer udhar",
                "message":f'{customer["name"]} ke naam ₹{amount:g} udhar jod doon?'}
    if any(w in s for w in sale_words):
        if amount is None:
            return {"action":"help", "message":"Sale ke liye likhein: 300 rupaye ki sale hui."}
        return {"action":"sale", "amount":amount, "description":"Daily sale",
                "message":f'₹{amount:g} ki sale record kar doon?'}
    if any(w in s for w in expense_words):
        if amount is None:
            return {"action":"help", "message":"Kharcha ke liye likhein: 200 rupaye bijli ka kharcha."}
        return {"action":"expense", "amount":amount, "description":"Business expense",
                "message":f'₹{amount:g} ka kharcha record kar doon?'}
    if any(w in s for w in stock_words):
        if not product or amount is None:
            return {"action":"help", "message":"Stock ke liye likhein: Cheeni stock 10."}
        return {"action":"stock", "product_id":product["id"], "product_name":product["name"],
                "amount":amount, "description":"Stock inward",
                "message":f'{product["name"]} ka stock {amount:g} {product.get("unit","")} badha doon?'}
    return {"action":"help",
            "message":"Main udhar, repayment, sale, kharcha aur stock samajh sakta hoon. Example: Ramesh ne 500 rupaye udhar liye."}

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

@app.get("/health")
def health():
    try:
        with get_db() as conn:
            conn.execute("SELECT 1")
        return jsonify({"status":"ok", "database":"connected"})
    except sqlite3.Error:
        app.logger.exception("Health check failed")
        return jsonify({"status":"error", "database":"unavailable"}), 503

@app.get("/api/dashboard")
def dashboard():
    today = date.today().isoformat()
    with get_db() as conn:
        sales = conn.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE kind='sale' AND date(created_at)=?", (today,)).fetchone()[0]
        expenses = conn.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE kind='expense' AND date(created_at)=?", (today,)).fetchone()[0]
        udhar = conn.execute("SELECT COALESCE(SUM(balance),0) FROM customers").fetchone()[0]
        customer_count = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        low_stock = conn.execute("SELECT COUNT(*) FROM products WHERE quantity <= low_stock_at").fetchone()[0]
    return jsonify({"sales":round(sales,2), "expenses":round(expenses,2), "udhar":round(udhar,2),
                    "customer_count":customer_count, "product_count":product_count, "low_stock":low_stock})

@app.get("/api/customers")
def customers():
    with get_db() as conn:
        data = as_dicts(conn.execute("SELECT id,name,phone,balance FROM customers ORDER BY name"))
    return jsonify(data)

@app.get("/api/products")
def products():
    with get_db() as conn:
        data = as_dicts(conn.execute("SELECT id,name,quantity,unit,low_stock_at FROM products ORDER BY name"))
    return jsonify(data)

@app.get("/api/transactions")
def transactions():
    with get_db() as conn:
        data = as_dicts(conn.execute("""
            SELECT t.id,t.kind,t.description,t.amount,t.created_at,
                   c.name AS customer_name,p.name AS product_name
            FROM transactions t
            LEFT JOIN customers c ON c.id=t.customer_id
            LEFT JOIN products p ON p.id=t.product_id
            ORDER BY t.id DESC LIMIT 100
        """))
    return jsonify(data)

@app.post("/api/command")
def command():
    data = request.get_json(silent=True) or {}
    return jsonify(parse_command(data.get("text", "")))

@app.post("/api/transaction")
def create_transaction():
    data = request.get_json(silent=True) or {}
    kind = clean_text(data.get("kind"), 20)
    if kind not in {"credit","repayment","sale","expense","stock"}:
        return jsonify({"error":"Transaction type valid nahi hai."}), 400
    try:
        amount = round(float(data.get("amount", 0)), 2)
    except (TypeError, ValueError):
        return jsonify({"error":"Amount number mein hona chahiye."}), 400
    if not (0 < amount <= 100000000):
        return jsonify({"error":"Amount ₹0 se zyada aur valid limit ke andar hona chahiye."}), 400

    customer_id = data.get("customer_id")
    product_id = data.get("product_id")
    description = clean_text(data.get("description") or kind, 120)
    now = datetime.now().isoformat(timespec="seconds")
    try:
        with get_db() as conn:
            if kind in {"credit","repayment"}:
                customer = conn.execute("SELECT id,balance FROM customers WHERE id=?", (customer_id,)).fetchone()
                if not customer:
                    return jsonify({"error":"Customer nahi mila. Customer list refresh karein."}), 404
                new_balance = customer["balance"] + amount if kind == "credit" else customer["balance"] - amount
                if new_balance < -0.00001:
                    return jsonify({"error":"Repayment, customer ke total udhar se zyada hai."}), 400
                conn.execute("UPDATE customers SET balance=? WHERE id=?", (max(0,new_balance), customer_id))
            if kind == "stock":
                product = conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
                if not product:
                    return jsonify({"error":"Product nahi mila. Product list refresh karein."}), 404
                conn.execute("UPDATE products SET quantity=quantity+? WHERE id=?", (amount, product_id))
            conn.execute("""INSERT INTO transactions(kind,customer_id,product_id,description,amount,created_at)
                            VALUES(?,?,?,?,?,?)""", (kind, customer_id if kind in {"credit","repayment"} else None,
                            product_id if kind=="stock" else None, description, amount, now))
            transaction_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return jsonify({"ok":True, "transaction_id":transaction_id, "message":"Transaction successfully save ho gaya."})
    except sqlite3.Error:
        app.logger.exception("Transaction save failed")
        return jsonify({"error":"Database mein save nahi ho paya. Dobara try karne se pehle transaction list check karein."}), 500

@app.post("/api/customers")
def add_customer():
    data = request.get_json(silent=True) or {}
    name = clean_text(data.get("name"), 60)
    phone = clean_text(data.get("phone"), 20)
    if len(name) < 2:
        return jsonify({"error":"Customer ka naam kam se kam 2 letters ka ho."}), 400
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO customers(name,phone,balance) VALUES(?,?,0)", (name,phone))
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        return jsonify({"error":"Is naam ka customer pehle se maujood hai."}), 409

@app.post("/api/products")
def add_product():
    data = request.get_json(silent=True) or {}
    name = clean_text(data.get("name"), 60)
    unit = clean_text(data.get("unit") or "pcs", 12)
    try:
        quantity = float(data.get("quantity",0))
        low_stock_at = float(data.get("low_stock_at",5))
    except (TypeError,ValueError):
        return jsonify({"error":"Quantity number mein likhein."}), 400
    if len(name)<2 or quantity<0 or low_stock_at<0:
        return jsonify({"error":"Product name aur quantity check karein."}), 400
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO products(name,quantity,unit,low_stock_at) VALUES(?,?,?,?)",
                         (name,quantity,unit,low_stock_at))
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        return jsonify({"error":"Ye product pehle se list mein hai."}), 409

@app.errorhandler(404)
def not_found(_):
    return jsonify({"error":"Requested page ya API nahi mila."}), 404

@app.errorhandler(500)
def server_error(_):
    app.logger.exception("Unhandled server error")
    return jsonify({"error":"Server par unexpected error aaya. Terminal logs check karein."}), 500

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=False)
