import os
import sqlite3
import json
from datetime import datetime
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    g,
)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "data.db")
SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "expense-tracker-secret")

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config.update({
    "SECRET_KEY": SECRET_KEY,
    "DATABASE": DATABASE_PATH,
})


def get_db():
    db = getattr(g, "db", None)
    if db is None:
        db = sqlite3.connect(app.config["DATABASE"], detect_types=sqlite3.PARSE_DECLTYPES)
        db.row_factory = sqlite3.Row
        g.db = db
    return db


def close_db(e=None):
    db = getattr(g, "db", None)
    if db is not None:
        db.close()


app.teardown_appcontext(close_db)


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            starting_balance REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            category TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()


with app.app_context():
    init_db()


def query_db(query, args=(), one=False):
    db = get_db()
    cur = db.execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv


def get_user_by_username(username):
    return query_db("SELECT * FROM users WHERE username = ?", (username,), one=True)


def get_user_by_id(user_id):
    return query_db("SELECT * FROM users WHERE id = ?", (user_id,), one=True)


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_user_by_id(user_id)


def build_transaction_row(row):
    return {
        "id": row["id"],
        "source": row["source"],
        "amount": row["amount"],
        "date": row["date"],
        "type": row["type"],
        "category": row["category"],
    }


def get_transactions(user_id):
    rows = query_db(
        "SELECT * FROM transactions WHERE user_id = ? ORDER BY date DESC, id DESC",
        (user_id,),
    )
    return [build_transaction_row(row) for row in rows]


def get_analytics(transactions, starting_balance=0):
    total_income = sum(tx["amount"] for tx in transactions if tx["type"] == "income")
    total_expense = sum(tx["amount"] for tx in transactions if tx["type"] == "expense")
    incomes = len({tx["source"] for tx in transactions if tx["type"] == "income"})
    expenses = len({tx["source"] for tx in transactions if tx["type"] == "expense"})

    category_map = {}
    monthly_map = {}
    for tx in reversed(transactions):
        category_map[tx["category"]] = category_map.get(tx["category"], 0) + tx["amount"]
        month_key = tx["date"][:7]
        monthly_map.setdefault(month_key, {"income": 0, "expense": 0})
        monthly_map[month_key]["income" if tx["type"] == "income" else "expense"] += tx["amount"]

    dates = sorted({tx["date"] for tx in transactions})
    balance = starting_balance
    daily_balance = []
    for day in dates:
        for tx in transactions:
            if tx["date"] == day:
                balance += tx["amount"] if tx["type"] == "income" else -tx["amount"]
        daily_balance.append(round(balance, 2))

    sorted_months = sorted(monthly_map.keys())
    month_labels = sorted_months[-6:] if len(sorted_months) > 6 else sorted_months
    month_income = [monthly_map[m]["income"] for m in month_labels]
    month_expense = [monthly_map[m]["expense"] for m in month_labels]

    top_categories = sorted(category_map.items(), key=lambda x: x[1], reverse=True)[:5]

    return {
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "balance": round(starting_balance + total_income - total_expense, 2),
        "unique_income_sources": incomes,
        "unique_expense_sources": expenses,
        "category_labels": list(category_map.keys()),
        "category_values": [round(category_map[k], 2) for k in category_map.keys()],
        "daily_labels": dates,
        "daily_balance": daily_balance,
        "month_labels": month_labels,
        "month_income": month_income,
        "month_expense": month_expense,
        "top_categories": top_categories,
    }


@app.route("/")
def index():
    if get_current_user():
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/login", methods=["GET"])
def login_page():
    if get_current_user():
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET"])
def register_page():
    if get_current_user():
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/register", methods=["POST"])
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    if not username or not password:
        flash("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.", "error")
        return redirect(url_for("register_page"))
    if get_user_by_username(username):
        flash("Tên người dùng đã tồn tại.", "error")
        return redirect(url_for("register_page"))

    db = get_db()
    password_hash = generate_password_hash(password)
    db.execute(
        "INSERT INTO users (username, password, starting_balance) VALUES (?, ?, ?)"
        , (username, password_hash, 0.0)
    )
    db.commit()
    flash("Đăng ký thành công! Bạn có thể đăng nhập ngay.", "success")
    return redirect(url_for("index"))


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    user = get_user_by_username(username)
    if not user or not check_password_hash(user["password"], password):
        flash("Tên đăng nhập hoặc mật khẩu không đúng.", "error")
        return redirect(url_for("index"))

    session["user_id"] = user["id"]
    return redirect(url_for("dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    flash("Bạn đã đăng xuất.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))

    transactions = get_transactions(user["id"])
    analytics = get_analytics(transactions, starting_balance=user["starting_balance"])
    return render_template(
        "dashboard.html",
        user=user,
        transactions=transactions,
        analytics=analytics,
        current_date=datetime.now().strftime('%Y-%m-%d'),
        transactions_json=json.dumps(transactions),
    )


@app.route("/transaction/add", methods=["POST"])
def add_transaction():
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))

    source = request.form.get("source", "").strip() or "Không rõ"
    amount = request.form.get("amount", "0").strip()
    date_value = request.form.get("date", datetime.now().strftime("%Y-%m-%d"))
    tx_type = request.form.get("type", "expense")
    category = request.form.get("category", "Other").strip() or "Other"

    try:
        amount = abs(float(amount))
    except ValueError:
        flash("Số tiền không hợp lệ.", "error")
        return redirect(url_for("dashboard"))

    db = get_db()
    db.execute(
        "INSERT INTO transactions (user_id, source, amount, date, type, category) VALUES (?, ?, ?, ?, ?, ?)",
        (user["id"], source, amount, date_value, tx_type, category),
    )
    db.commit()
    flash("Đã thêm giao dịch mới.", "success")
    return redirect(url_for("dashboard"))


@app.route("/transaction/delete/<int:transaction_id>", methods=["POST"])
def delete_transaction(transaction_id):
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))

    db = get_db()
    db.execute(
        "DELETE FROM transactions WHERE id = ? AND user_id = ?",
        (transaction_id, user["id"]),
    )
    db.commit()
    flash("Đã xóa giao dịch.", "success")
    return redirect(url_for("dashboard"))


@app.route("/transaction/edit/<int:transaction_id>", methods=["GET", "POST"])
def edit_transaction(transaction_id):
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))

    db = get_db()
    transaction = query_db(
        "SELECT * FROM transactions WHERE id = ? AND user_id = ?",
        (transaction_id, user["id"]), one=True,
    )
    if not transaction:
        flash("Giao dịch không tìm thấy.", "error")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        source = request.form.get("source", "").strip() or "Không rõ"
        amount = request.form.get("amount", "0").strip()
        date_value = request.form.get("date", transaction["date"])
        tx_type = request.form.get("type", transaction["type"])
        category = request.form.get("category", transaction["category"]).strip() or "Other"
        try:
            amount = abs(float(amount))
        except ValueError:
            flash("Số tiền không hợp lệ.", "error")
            return redirect(url_for("edit_transaction", transaction_id=transaction_id))

        db.execute(
            "UPDATE transactions SET source = ?, amount = ?, date = ?, type = ?, category = ? WHERE id = ? AND user_id = ?",
            (source, amount, date_value, tx_type, category, transaction_id, user["id"]),
        )
        db.commit()
        flash("Đã cập nhật giao dịch.", "success")
        return redirect(url_for("dashboard"))

    return render_template("edit.html", transaction=transaction)


@app.route("/settings/balance", methods=["POST"])
def update_balance():
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))

    balance_value = request.form.get("starting_balance", "0").strip()
    try:
        balance_value = float(balance_value)
    except ValueError:
        flash("Số dư không hợp lệ.", "error")
        return redirect(url_for("dashboard"))

    db = get_db()
    db.execute(
        "UPDATE users SET starting_balance = ? WHERE id = ?",
        (balance_value, user["id"]),
    )
    db.commit()
    flash("Đã cập nhật số dư ban đầu.", "success")
    return redirect(url_for("dashboard"))


@app.route("/investment-simulator")
def investment_simulator():
    user = get_current_user()
    if not user:
        return redirect(url_for("index"))
    return render_template("investment_simulator.html", user=user)


@app.route("/api/investment-calc", methods=["POST"])
def calculate_investment():
    user = get_current_user()
    if not user:
        return {"error": "Unauthorized"}, 401

    data = request.get_json()
    try:
        initial_amount = float(data.get("initial_amount", 0))
        annual_rate = float(data.get("annual_rate", 0)) / 100
        years = int(data.get("years", 1))
        compound_frequency = int(data.get("compound_frequency", 12))
        investment_type = data.get("investment_type", "Stock")
        
        # Portfolio-specific parameters
        portfolio_ratio = int(data.get("portfolio_ratio", 40)) if investment_type == "Danh mục cổ phiếu" else None

        if initial_amount <= 0 or years <= 0 or annual_rate < 0:
            return {"error": "Dữ liệu không hợp lệ"}, 400

        # Standard compound interest calculation
        if investment_type != "Danh mục cổ phiếu":
            months_data = []
            yearly_data = []

            for month in range(years * 12 + 1):
                amount = initial_amount * ((1 + annual_rate / compound_frequency) ** (compound_frequency * month / 12))
                months_data.append({"month": month, "amount": round(amount, 2)})

            for year in range(years + 1):
                amount = initial_amount * ((1 + annual_rate / compound_frequency) ** (compound_frequency * year))
                yearly_data.append({"year": year, "amount": round(amount, 2)})

            final_amount = initial_amount * ((1 + annual_rate / compound_frequency) ** (compound_frequency * years))
            profit = final_amount - initial_amount
            roi_percent = (profit / initial_amount * 100) if initial_amount > 0 else 0

            return {
                "initial_amount": round(initial_amount, 2),
                "final_amount": round(final_amount, 2),
                "profit": round(profit, 2),
                "roi_percent": round(roi_percent, 2),
                "annual_rate": float(data.get("annual_rate", 0)),
                "years": years,
                "investment_type": investment_type,
                "months_data": months_data,
                "yearly_data": yearly_data,
            }
        
        # Portfolio calculation: 30-50% monthly investment into 5 stocks
        else:
            import random
            random.seed(hash(user["id"]) % (10**8))  # Consistent randomization per user
            
            # Stock portfolio with 5 different stocks
            stocks = [
                {"name": "Tech Stock", "growth": random.uniform(0.15, 0.20)},
                {"name": "Finance Stock", "growth": random.uniform(0.15, 0.20)},
                {"name": "Energy Stock", "growth": random.uniform(0.15, 0.20)},
                {"name": "Healthcare Stock", "growth": random.uniform(0.15, 0.20)},
                {"name": "Consumer Stock", "growth": random.uniform(0.15, 0.20)},
            ]
            
            # Calculate total investment over the first 5 years
            monthly_investment = initial_amount / 60  # Spread over 5 years (60 months)
            monthly_contribution = initial_amount * (portfolio_ratio / 100)
            
            portfolio_values = {stock["name"]: 0 for stock in stocks}
            months_data = []
            yearly_data = []
            
            total_months = max(years, 5) * 12  # At least calculate for years requested or 5 years min
            
            for month in range(total_months + 1):
                # During first 5 years, add monthly contributions
                if month <= 60:
                    monthly_add = monthly_contribution / 5  # Divide equally among 5 stocks
                    for stock in stocks:
                        portfolio_values[stock["name"]] += monthly_add
                
                # Apply monthly growth (annual growth / 12)
                total_value = 0
                for stock in stocks:
                    monthly_growth = (1 + stock["growth"]) ** (1/12)
                    portfolio_values[stock["name"]] *= monthly_growth
                    total_value += portfolio_values[stock["name"]]
                
                months_data.append({"month": month, "amount": round(total_value, 2)})
                
                # Record yearly data
                if month % 12 == 0:
                    yearly_data.append({"year": month // 12, "amount": round(total_value, 2)})
            
            # Calculate final amount at requested years
            final_month = min(years * 12, len(months_data) - 1)
            final_amount = months_data[final_month]["amount"]
            
            profit = final_amount - (initial_amount * (portfolio_ratio / 100) * min(years, 5))
            roi_percent = (profit / (initial_amount * (portfolio_ratio / 100) * min(years, 5)) * 100) if initial_amount > 0 else 0

            return {
                "initial_amount": round(initial_amount, 2),
                "final_amount": round(final_amount, 2),
                "profit": round(profit, 2),
                "roi_percent": round(roi_percent, 2),
                "annual_rate": float(data.get("annual_rate", 0)),
                "years": years,
                "investment_type": investment_type,
                "portfolio_ratio": portfolio_ratio,
                "stocks": [{"name": s["name"], "growth": round(s["growth"] * 100, 2)} for s in stocks],
                "months_data": months_data[:years*12+1] if years <= 30 else months_data,
                "yearly_data": yearly_data[:years+1] if years <= 30 else yearly_data,
            }
    except (ValueError, TypeError) as e:
        return {"error": "Dữ liệu không hợp lệ"}, 400


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"}
    app.run(host="0.0.0.0", port=port, debug=debug)
