from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3, datetime, os

app = Flask(__name__)
app.secret_key = "secret_key_change_this"

DB_NAME = "ecommerce.db"

# ---------- DB helpers ----------

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        address TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        stock INTEGER NOT NULL DEFAULT 0,
        image_url TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        order_date TEXT NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    # insert sample products if table empty
    cur.execute("SELECT COUNT(*) AS c FROM products")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            "INSERT INTO products (name, description, price, stock, image_url) VALUES (?,?,?,?,?)",
            ("Sample Product 1", "First demo product", 199.0, 10, ""),
        )
        cur.execute(
            "INSERT INTO products (name, description, price, stock, image_url) VALUES (?,?,?,?,?)",
            ("Sample Product 2", "Second demo product", 299.0, 5, ""),
        )

    conn.commit()
    conn.close()

# ---------- Routes ----------

@app.route("/")
def home():
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("home.html", products=products)

@app.route("/product/<int:pid>")
def product_detail(pid):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not product:
        return "Product not found", 404
    return render_template("product.html", product=product)

@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        address = request.form.get("address")

        try:
            conn = get_db()
            conn.execute(
                "INSERT INTO users(name,email,password,address) VALUES(?,?,?,?)",
                (name, email, password, address),
            )
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            message = "Email already registered"
    return render_template("register.html", message=message)

@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, password),
        ).fetchone()
        conn.close()
        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("home"))
        else:
            message = "Invalid email or password"
    return render_template("login.html", message=message)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/cart")
def cart():
    cart_data = session.get("cart", {})
    conn = get_db()
    items = []
    total = 0
    for pid_str, qty in cart_data.items():
        pid = int(pid_str)
        product = conn.execute(
            "SELECT * FROM products WHERE id=?", (pid,)
        ).fetchone()
        if product:
            line_total = product["price"] * qty
            total += line_total
            items.append({"product": product, "qty": qty, "line_total": line_total})
    conn.close()
    return render_template("cart.html", items=items, total=total)

@app.route("/cart/add/<int:pid>", methods=["POST"])
def add_to_cart(pid):
    cart_data = session.get("cart", {})
    key = str(pid)
    cart_data[key] = cart_data.get(key, 0) + 1
    session["cart"] = cart_data
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})
    conn = get_db()
    items = []
    total = 0
    for pid_str, qty in cart_data.items():
        pid = int(pid_str)
        product = conn.execute(
            "SELECT * FROM products WHERE id=?", (pid,)
        ).fetchone()
        if product:
            line_total = product["price"] * qty
            total += line_total
            items.append({"product": product, "qty": qty, "line_total": line_total})

    if request.method == "POST":
        if not items:
            conn.close()
            return redirect(url_for("home"))

        cur = conn.cursor()
        cur.execute(
            "INSERT INTO orders(user_id, order_date, total_amount, status) VALUES(?,?,?,?)",
            (session["user_id"], datetime.date.today().isoformat(), total, "Placed"),
        )
        order_id = cur.lastrowid
        for item in items:
            cur.execute(
                "INSERT INTO order_items(order_id, product_id, quantity, price) VALUES(?,?,?,?)",
                (order_id, item["product"]["id"], item["qty"], item["product"]["price"]),
            )
        conn.commit()
        conn.close()
        session["cart"] = {}
        return render_template("order_success.html", order_id=order_id)

    conn.close()
    return render_template("checkout.html", items=items, total=total)

@app.route("/orders")
def orders():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    orders = conn.execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("orders.html", orders=orders)

# ---------- main ----------

if __name__ == "__main__":
    if not os.path.exists(DB_NAME):
        init_db()
    else:
        init_db()
    app.run(debug=True)