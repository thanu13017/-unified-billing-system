import os
import json
import uuid
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask, request, redirect, url_for,
    session, flash, render_template_string
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("USB_SECRET_KEY", "change-this-usb-secret-key")

DATA_DIR = "usb_data"
os.makedirs(DATA_DIR, exist_ok=True)

FILES = {
    "users": "users.json",
    "customers": "customers.json",
    "items": "items.json",
    "invoices": "invoices.json",
    "payments": "payments.json",
    "settings": "settings.json"
}


# ---------------- DATA STORAGE ----------------

def read_data(name):
    path = os.path.join(DATA_DIR, FILES[name])

    if not os.path.exists(path):
        return {} if name == "settings" else []

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {} if name == "settings" else []


def save_data(name, data):
    path = os.path.join(DATA_DIR, FILES[name])
    temp_path = path + ".tmp"

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    os.replace(temp_path, path)


def make_id(prefix):
    return prefix + "-" + uuid.uuid4().hex[:7].upper()


def money(value):
    settings = read_data("settings")
    symbol = settings.get("currency", "₹")
    return f"{symbol}{float(value):,.2f}"


def get_customer(customer_id):
    return next(
        (c for c in read_data("customers") if c["id"] == customer_id),
        None
    )


def get_item(item_id):
    return next(
        (i for i in read_data("items") if i["id"] == item_id),
        None
    )


def invoice_paid(invoice_id):
    return sum(
        float(p["amount"])
        for p in read_data("payments")
        if p["invoice_id"] == invoice_id
    )


def invoice_status(invoice):
    paid = invoice_paid(invoice["id"])
    total = float(invoice["total"])

    if paid >= total:
        return "Paid"
    if paid > 0:
        return "Partial"
    return "Pending"


# Create default administrator on first run
users = read_data("users")

if not users:
    users.append({
        "id": make_id("USR"),
        "username": "admin",
        "password": generate_password_hash("Admin@12345"),
        "role": "Admin"
    })
    save_data("users", users)

if not read_data("settings"):
    save_data("settings", {
        "business_name": "Unified Billing System",
        "currency": "₹",
        "tax_rate": 18,
        "invoice_prefix": "USB"
    })


# ---------------- LOGIN SECURITY ----------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    @login_required
    def wrapper(*args, **kwargs):
        if session.get("role") != "Admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))
        return function(*args, **kwargs)
    return wrapper


# ---------------- COMMON DESIGN ----------------

BASE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }} | USB</title>
<style>
:root {
    --maroon: #800000;
    --light-maroon: #a52a2a;
    --beige: #f5f0e8;
    --white: #ffffff;
    --dark: #292323;
    --muted: #777;
}
* { box-sizing: border-box; }
body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: var(--beige);
    color: var(--dark);
}
.sidebar {
    position: fixed;
    left: 0; top: 0; bottom: 0;
    width: 235px;
    background: var(--maroon);
    color: white;
    padding: 25px 15px;
}
.brand {
    font-size: 23px;
    font-weight: bold;
    padding: 12px;
    margin-bottom: 25px;
}
.brand span { color: #f1d9c4; }
.sidebar a {
    display: block;
    color: white;
    text-decoration: none;
    padding: 12px 14px;
    margin: 5px 0;
    border-radius: 7px;
}
.sidebar a:hover { background: var(--light-maroon); }
.main {
    margin-left: 235px;
    padding: 28px;
}
.topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 25px;
    gap: 12px;
}
h1 { color: var(--maroon); margin: 0 0 8px; }
h2 { color: var(--maroon); }
.muted { color: var(--muted); }
.cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 17px;
    margin: 20px 0;
}
.card, .panel {
    background: white;
    padding: 20px;
    border-radius: 12px;
    box-shadow: 0 3px 12px #0000000b;
}
.card .value {
    font-size: 26px;
    font-weight: bold;
    color: var(--maroon);
    margin-top: 10px;
}
form { margin: 0; }
.form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 15px;
}
label {
    display: block;
    font-weight: bold;
    margin-bottom: 7px;
}
input, select {
    width: 100%;
    padding: 11px;
    border: 1px solid #ddd;
    border-radius: 6px;
    background: white;
    margin-bottom: 12px;
}
button, .btn {
    background: var(--maroon);
    color: white;
    padding: 11px 17px;
    border: 0;
    border-radius: 6px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
}
button:hover, .btn:hover { background: var(--light-maroon); }
.danger { background: #a83232; }
table {
    width: 100%;
    border-collapse: collapse;
    min-width: 600px;
}
th, td {
    padding: 12px;
    border-bottom: 1px solid #eee;
    text-align: left;
}
th { color: var(--maroon); background: #faf7f2; }
.overflow { overflow-x: auto; }
.flash {
    background: #eee4d7;
    border-left: 4px solid var(--maroon);
    padding: 12px;
    margin-bottom: 15px;
    border-radius: 5px;
}
.error { border-left-color: #c62828; }
.badge {
    padding: 5px 9px;
    border-radius: 15px;
    background: #eee4d7;
    font-size: 12px;
}
.login-page {
    min-height: 100vh;
    display: grid;
    place-items: center;
    padding: 20px;
}
.login-box { width: 100%; max-width: 400px; }
@media(max-width: 750px) {
    .sidebar { position: static; width: 100%; }
    .main { margin-left: 0; padding: 17px; }
    .sidebar a { display: inline-block; }
    .brand { margin-bottom: 5px; }
}
</style>
</head>
<body>

{% if logged_in %}
<div class="sidebar">
    <div class="brand">UNIFIED <span>USB</span></div>
    <a href="{{ url_for('dashboard') }}">Dashboard</a>
    <a href="{{ url_for('customers') }}">Customers</a>
    <a href="{{ url_for('items') }}">Products & Services</a>
    <a href="{{ url_for('invoices') }}">Invoices</a>
    <a href="{{ url_for('payments') }}">Payments</a>
    <a href="{{ url_for('reports') }}">Reports</a>
    {% if role == 'Admin' %}
    <a href="{{ url_for('settings') }}">Business Settings</a>
    {% endif %}
    <a href="{{ url_for('logout') }}">Logout</a>
</div>
{% endif %}

<div class="{{ 'main' if logged_in else 'login-page' }}">
    {% if logged_in %}
    <div class="topbar">
        <div>
            <h1>{{ title }}</h1>
            <span class="muted">{{ business_name }}</span>
        </div>
        <span class="badge">{{ username }} · {{ role }}</span>
    </div>
    {% endif %}

    {% for category, message in get_flashed_messages(with_categories=true) %}
    <div class="flash {{ category }}">{{ message }}</div>
    {% endfor %}

    {{ content|safe }}
</div>
</body>
</html>
"""


def page(title, content, **context):
    settings = read_data("settings")

    return render_template_string(
        BASE,
        title=title,
        content=render_template_string(content, **context),
        logged_in="user" in session,
        username=session.get("user", ""),
        role=session.get("role", ""),
        business_name=settings.get("business_name", "Unified Billing System"),
        **context
    )


# ---------------- LOGIN ----------------

@app.route("/", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = next(
            (u for u in read_data("users")
             if u["username"].lower() == username.lower()),
            None
        )

        if user and check_password_hash(user["password"], password):
            session["user"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")

    content = """
    <div class="panel login-box">
        <h1>USB</h1>
        <p class="muted">Unified Billing System</p>
        <form method="post">
            <label>Username</label>
            <input name="username" required>
            <label>Password</label>
            <input type="password" name="password" required>
            <button style="width:100%">Login</button>
        </form>
    </div>
    """
    return page("Login", content)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
@login_required
def dashboard():
    customers = read_data("customers")
    items = read_data("items")
    invoices = read_data("invoices")
    payments = read_data("payments")

    revenue = sum(float(p["amount"]) for p in payments)
    outstanding = sum(
        max(float(i["total"]) - invoice_paid(i["id"]), 0)
        for i in invoices
    )

    content = """
    <div class="cards">
        <div class="card">Total Customers
            <div class="value">{{ customers|length }}</div>
        </div>
        <div class="card">Products & Services
            <div class="value">{{ items|length }}</div>
        </div>
        <div class="card">Total Invoices
            <div class="value">{{ invoices|length }}</div>
        </div>
        <div class="card">Revenue Collected
            <div class="value">{{ money(revenue) }}</div>
        </div>
        <div class="card">Outstanding Amount
            <div class="value">{{ money(outstanding) }}</div>
        </div>
    </div>
    <div class="panel">
        <h2>Welcome to USB</h2>
        <p>Manage customers, products, invoices and payments from one place.</p>
        <a class="btn" href="{{ url_for('invoices') }}">Create Invoice</a>
        <a class="btn" href="{{ url_for('customers') }}">Add Customer</a>
    </div>
    """

    return page(
        "Dashboard", content,
        customers=customers, items=items,
        invoices=invoices, money=money,
        revenue=revenue, outstanding=outstanding
    )


# ---------------- CUSTOMERS ----------------

@app.route("/customers", methods=["GET", "POST"])
@login_required
def customers():
    rows = read_data("customers")

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()

        if not name:
            flash("Customer name is required.", "error")
        else:
            rows.append({
                "id": make_id("CUS"),
                "name": name,
                "email": email,
                "phone": phone,
                "address": address
            })
            save_data("customers", rows)
            flash("Customer added successfully.")
            return redirect(url_for("customers"))

    content = """
    <div class="panel">
        <h2>Add Customer</h2>
        <form method="post" class="form-grid">
            <div><label>Name</label><input name="name" required></div>
            <div><label>Email</label><input type="email" name="email"></div>
            <div><label>Phone</label><input name="phone"></div>
            <div><label>Address</label><input name="address"></div>
            <div><button>Add Customer</button></div>
        </form>
    </div>
    <div class="panel overflow" style="margin-top:20px">
        <h2>Customer Directory</h2>
        <table>
        <tr><th>ID</th><th>Name</th><th>Email</th><th>Phone</th><th>Action</th></tr>
        {% for c in rows %}
        <tr>
            <td>{{ c.id }}</td><td>{{ c.name }}</td>
            <td>{{ c.email }}</td><td>{{ c.phone }}</td>
            <td>
                <form method="post" action="{{ url_for('delete_customer', ident=c.id) }}">
                    <button class="danger">Delete</button>
                </form>
            </td>
        </tr>
        {% else %}
        <tr><td colspan="5">No customers added yet.</td></tr>
        {% endfor %}
        </table>
    </div>
    """
    return page("Customers", content, rows=rows)


@app.route("/customers/delete/<ident>", methods=["POST"])
@login_required
def delete_customer(ident):
    rows = read_data("customers")
    rows = [c for c in rows if c["id"] != ident]
    save_data("customers", rows)
    flash("Customer deleted.")
    return redirect(url_for("customers"))


# ---------------- PRODUCTS AND SERVICES ----------------

@app.route("/items", methods=["GET", "POST"])
@login_required
def items():
    rows = read_data("items")

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "Product")
        try:
            price = float(request.form.get("price", "0"))
            if not name or price < 0:
                raise ValueError
        except ValueError:
            flash("Enter a valid name and price.", "error")
            return redirect(url_for("items"))

        rows.append({
            "id": make_id("ITM"),
            "name": name,
            "category": category,
            "price": price
        })
        save_data("items", rows)
        flash("Product or service added.")
        return redirect(url_for("items"))

    content = """
    <div class="panel">
        <h2>Add Product / Service</h2>
        <form method="post" class="form-grid">
            <div><label>Name</label><input name="name" required></div>
            <div><label>Category</label>
                <select name="category">
                    <option>Product</option>
                    <option>Service</option>
                    <option>Subscription</option>
                </select>
            </div>
            <div><label>Price</label><input type="number" name="price" min="0" step="0.01" required></div>
            <div><button>Add Item</button></div>
        </form>
    </div>
    <div class="panel overflow" style="margin-top:20px">
        <h2>Available Items</h2>
        <table>
        <tr><th>ID</th><th>Name</th><th>Category</th><th>Price</th><th>Action</th></tr>
        {% for i in rows %}
        <tr>
            <td>{{ i.id }}</td><td>{{ i.name }}</td>
            <td>{{ i.category }}</td><td>{{ money(i.price) }}</td>
            <td>
                <form method="post" action="{{ url_for('delete_item', ident=i.id) }}">
                    <button class="danger">Delete</button>
                </form>
            </td>
        </tr>
        {% else %}
        <tr><td colspan="5">No items added yet.</td></tr>
        {% endfor %}
        </table>
    </div>
    """
    return page("Products & Services", content, rows=rows, money=money)


@app.route("/items/delete/<ident>", methods=["POST"])
@login_required
def delete_item(ident):
    rows = read_data("items")
    rows = [i for i in rows if i["id"] != ident]
    save_data("items", rows)
    flash("Item deleted.")
    return redirect(url_for("items"))


# ---------------- INVOICES ----------------

@app.route("/invoices", methods=["GET", "POST"])
@login_required
def invoices():
    rows = read_data("invoices")

    if request.method == "POST":
        customer = get_customer(request.form.get("customer_id", ""))
        item = get_item(request.form.get("item_id", ""))

        try:
            quantity = float(request.form.get("quantity", "0"))
            discount = float(request.form.get("discount", "0"))
            tax_rate = float(request.form.get("tax_rate", "0"))

            if not customer or not item:
                raise ValueError("Select a customer and an item.")
            if quantity <= 0 or discount < 0 or tax_rate < 0 or tax_rate > 100:
                raise ValueError("Enter valid quantity, discount and tax.")

            subtotal = round(float(item["price"]) * quantity, 2)

            if discount > subtotal:
                raise ValueError("Discount cannot exceed subtotal.")

            taxable = subtotal - discount
            tax = round(taxable * tax_rate / 100, 2)
            total = round(taxable + tax, 2)

        except ValueError as exc:
            flash(str(exc) or "Invalid invoice details.", "error")
            return redirect(url_for("invoices"))

        settings = read_data("settings")
        prefix = settings.get("invoice_prefix", "USB")
        invoice_number = f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{len(rows)+1:03d}"

        invoice = {
            "id": make_id("INV"),
            "number": invoice_number,
            "customer_id": customer["id"],
            "customer_name": customer["name"],
            "item_name": item["name"],
            "quantity": quantity,
            "unit_price": float(item["price"]),
            "subtotal": subtotal,
            "discount": discount,
            "tax_rate": tax_rate,
            "tax": tax,
            "total": total,
            "date": date.today().isoformat()
        }

        rows.insert(0, invoice)
        save_data("invoices", rows)
        flash("Invoice created successfully.")
        return redirect(url_for("invoices"))

    content = """
    <div class="panel">
        <h2>Create New Invoice</h2>
        <form method="post" class="form-grid">
            <div><label>Customer</label>
                <select name="customer_id" required>
                    <option value="">Choose customer</option>
                    {% for c in customers %}
                    <option value="{{ c.id }}">{{ c.name }}</option>
                    {% endfor %}
                </select>
            </div>
            <div><label>Product / Service</label>
                <select name="item_id" required>
                    <option value="">Choose item</option>
                    {% for i in items %}
                    <option value="{{ i.id }}">{{ i.name }} - {{ money(i.price) }}</option>
                    {% endfor %}
                </select>
            </div>
            <div><label>Quantity</label><input name="quantity" type="number" min="0.01" step="0.01" value="1" required></div>
            <div><label>Discount</label><input name="discount" type="number" min="0" step="0.01" value="0"></div>
            <div><label>Tax Rate (%)</label><input name="tax_rate" type="number" min="0" max="100" step="0.01" value="{{ tax_rate }}"></div>
            <div><button>Create Invoice</button></div>
        </form>
    </div>
    <div class="panel overflow" style="margin-top:20px">
        <h2>Invoice Register</h2>
        <table>
        <tr><th>Invoice No.</th><th>Date</th><th>Customer</th><th>Total</th><th>Paid</th><th>Status</th></tr>
        {% for i in rows %}
        <tr>
            <td>{{ i.number }}</td><td>{{ i.date }}</td>
            <td>{{ i.customer_name }}</td><td>{{ money(i.total) }}</td>
            <td>{{ money(invoice_paid(i.id)) }}</td>
            <td><span class="badge">{{ invoice_status(i) }}</span></td>
        </tr>
        {% else %}
        <tr><td colspan="6">No invoices created yet.</td></tr>
        {% endfor %}
        </table>
    </div>
    """
    return page(
        "Invoices", content,
        rows=rows,
        customers=read_data("customers"),
        items=read_data("items"),
        money=money,
        tax_rate=read_data("settings").get("tax_rate", 18),
        invoice_paid=invoice_paid,
        invoice_status=invoice_status
    )


# ---------------- PAYMENTS ----------------

@app.route("/payments", methods=["GET", "POST"])
@login_required
def payments():
    rows = read_data("payments")
    invoices_list = read_data("invoices")

    if request.method == "POST":
        invoice = next(
            (i for i in invoices_list
             if i["id"] == request.form.get("invoice_id")),
            None
        )

        try:
            amount = float(request.form.get("amount", "0"))
            if not invoice or amount <= 0:
                raise ValueError("Select an invoice and enter a valid amount.")

            balance = float(invoice["total"]) - invoice_paid(invoice["id"])

            if amount > balance:
                raise ValueError("Payment cannot exceed the remaining balance.")

        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("payments"))

        rows.insert(0, {
            "id": make_id("PAY"),
            "invoice_id": invoice["id"],
            "invoice_number": invoice["number"],
            "customer_name": invoice["customer_name"],
            "amount": round(amount, 2),
            "method": request.form.get("method", "Cash"),
            "date": date.today().isoformat()
        })

        save_data("payments", rows)
        flash("Payment recorded successfully.")
        return redirect(url_for("payments"))

    content = """
    <div class="panel">
        <h2>Record Payment</h2>
        <form method="post" class="form-grid">
            <div><label>Invoice</label>
                <select name="invoice_id" required>
                    <option value="">Choose invoice</option>
                    {% for i in invoices %}
                    {% if invoice_paid(i.id) < i.total %}
                    <option value="{{ i.id }}">{{ i.number }} · {{ i.customer_name }} · Balance {{ money(i.total - invoice_paid(i.id)) }}</option>
                    {% endif %}
                    {% endfor %}
                </select>
            </div>
            <div><label>Amount</label><input type="number" name="amount" min="0.01" step="0.01" required></div>
            <div><label>Payment Method</label>
                <select name="method">
                    <option>Cash</option>
                    <option>UPI</option>
                    <option>Bank Transfer</option>
                    <option>Card</option>
                    <option>Other</option>
                </select>
            </div>
            <div><button>Save Payment</button></div>
        </form>
    </div>
    <div class="panel overflow" style="margin-top:20px">
        <h2>Payment History</h2>
        <table>
        <tr><th>Payment ID</th><th>Invoice</th><th>Customer</th><th>Date</th><th>Method</th><th>Amount</th></tr>
        {% for p in rows %}
        <tr>
            <td>{{ p.id }}</td><td>{{ p.invoice_number }}</td>
            <td>{{ p.customer_name }}</td><td>{{ p.date }}</td>
            <td>{{ p.method }}</td><td>{{ money(p.amount) }}</td>
        </tr>
        {% else %}
        <tr><td colspan="6">No payments recorded.</td></tr>
        {% endfor %}
        </table>
    </div>
    """
    return page(
        "Payments", content,
        rows=rows, invoices=invoices_list,
        money=money, invoice_paid=invoice_paid
    )


# ---------------- REPORTS ----------------

@app.route("/reports")
@login_required
def reports():
    invoices_list = read_data("invoices")
    payments_list = read_data("payments")

    revenue = sum(float(p["amount"]) for p in payments_list)
    outstanding = sum(
        max(float(i["total"]) - invoice_paid(i["id"]), 0)
        for i in invoices_list
    )

    content = """
    <div class="cards">
        <div class="card">Total Revenue
            <div class="value">{{ money(revenue) }}</div>
        </div>
        <div class="card">Outstanding
            <div class="value">{{ money(outstanding) }}</div>
        </div>
        <div class="card">Invoices
            <div class="value">{{ invoices|length }}</div>
        </div>
        <div class="card">Payments
            <div class="value">{{ payments|length }}</div>
        </div>
    </div>
    <div class="panel overflow">
        <h2>Invoice Summary</h2>
        <table>
        <tr><th>Invoice</th><th>Customer</th><th>Total</th><th>Paid</th><th>Balance</th><th>Status</th></tr>
        {% for i in invoices %}
        <tr>
            <td>{{ i.number }}</td><td>{{ i.customer_name }}</td>
            <td>{{ money(i.total) }}</td>
            <td>{{ money(invoice_paid(i.id)) }}</td>
            <td>{{ money(i.total - invoice_paid(i.id)) }}</td>
            <td>{{ invoice_status(i) }}</td>
        </tr>
        {% else %}
        <tr><td colspan="6">No invoice data available.</td></tr>
        {% endfor %}
        </table>
    </div>
    """
    return page(
        "Reports", content,
        revenue=revenue, outstanding=outstanding,
        invoices=invoices_list, payments=payments_list,
        money=money, invoice_paid=invoice_paid,
        invoice_status=invoice_status
    )


# ---------------- BUSINESS SETTINGS ----------------

@app.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    data = read_data("settings")

    if request.method == "POST":
        name = request.form.get("business_name", "").strip()
        currency = request.form.get("currency", "₹").strip()
        prefix = request.form.get("invoice_prefix", "USB").strip().upper()

        try:
            tax = float(request.form.get("tax_rate", "0"))
            if not name or not currency or not prefix or tax < 0 or tax > 100:
                raise ValueError
        except ValueError:
            flash("Enter valid business settings.", "error")
            return redirect(url_for("settings"))

        data.update({
            "business_name": name,
            "currency": currency,
            "invoice_prefix": prefix,
            "tax_rate": tax
        })
        save_data("settings", data)
        flash("Business settings updated.")
        return redirect(url_for("settings"))

    content = """
    <div class="panel">
        <h2>Organization Profile</h2>
        <form method="post">
            <label>Business Name</label>
            <input name="business_name" value="{{ data.business_name }}" required>
            <label>Currency Symbol</label>
            <input name="currency" value="{{ data.currency }}" required>
            <label>Default Tax Rate (%)</label>
            <input type="number" name="tax_rate" min="0" max="100" step="0.01" value="{{ data.tax_rate }}" required>
            <label>Invoice Prefix</label>
            <input name="invoice_prefix" value="{{ data.invoice_prefix }}" required>
            <button>Save Settings</button>
        </form>
    </div>
    """
    return page("Business Settings", content, data=data)


# ---------------- ERROR HANDLERS ----------------

@app.errorhandler(404)
def page_not_found(error):
    return "Page not found.", 404


@app.errorhandler(500)
def server_error(error):
    return "Something went wrong. Please check the application terminal.", 500


# ---------------- START APPLICATION ----------------

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )