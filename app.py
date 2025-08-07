from flask import Flask, render_template, request, redirect, url_for, session
import json, os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret123"  # Change this in production

DATA_FILE = "data.json"

# Load JSON data
def load_data():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w") as f:
            json.dump({"users": [], "expenses": []}, f)

    with open(DATA_FILE, "r") as f:
        data = json.load(f)

    # Normalize old timestamp to 'date'
    for e in data.get("expenses", []):
        if "timestamp" in e and "date" not in e:
            try:
                dt = datetime.fromisoformat(e["timestamp"])
                e["date"] = dt.strftime("%d-%b-%y %H:%M")
            except ValueError:
                e["date"] = e["timestamp"]
            del e["timestamp"]

    save_data(data)
    return data

# Save JSON data
def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        data = load_data()
        for user in data["users"]:
            if user["email"] == email and user["password"] == password:
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))

        return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    data = load_data()
    user = next(u for u in data["users"] if u["id"] == session["user_id"])
    expenses = [e for e in data["expenses"] if e["user_id"] == user["id"]]

    total_spent = sum(e["amount"] for e in expenses)

    # Get recent 5 by date
    recent = sorted(
        [e for e in data["expenses"] if "date" in e],
        key=lambda x: x["date"],
        reverse=True
    )[:5]

    return render_template("dashboard.html", user=user, total_spent=total_spent, recent=recent, users=data["users"])

@app.route("/add_expense", methods=["GET", "POST"])
def add_expense():
    if "user_id" not in session:
        return redirect(url_for("login"))

    data = load_data()
    user_id = session["user_id"]

    if request.method == "POST":
        amount = float(request.form["amount"])
        description = request.form["description"]
        split_with = request.form.getlist("split_with")
        split_with = [int(x) for x in split_with]

        now = datetime.now().strftime("%d-%b-%y %H:%M")

        expense = {
            "user_id": user_id,
            "amount": amount,
            "description": description,
            "split_with": split_with,
            "date": now
        }

        data["expenses"].append(expense)
        save_data(data)

        return redirect(url_for("dashboard"))

    return render_template("add_expense.html", users=data["users"], user=next(u for u in data["users"] if u["id"] == user_id))

@app.route("/summary")
def summary():
    if "user_id" not in session:
        return redirect(url_for("login"))

    data = load_data()
    balances = {u["id"]: 0 for u in data["users"]}

    for exp in data["expenses"]:
        payer = exp["user_id"]
        split_group = exp["split_with"] + [payer]
        share = exp["amount"] / len(split_group)

        for uid in split_group:
            balances[uid] -= share
        balances[payer] += exp["amount"]

    settlements = []
    creditors = [{"id": uid, "bal": bal} for uid, bal in balances.items() if bal > 0]
    debtors = [{"id": uid, "bal": -bal} for uid, bal in balances.items() if bal < 0]

    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i]["bal"], creditors[j]["bal"])
        settlements.append({
            "giver": next(u for u in data["users"] if u["id"] == debtors[i]["id"]),
            "receiver": next(u for u in data["users"] if u["id"] == creditors[j]["id"]),
            "amount": amount,
            "timestamp": None
        })
        debtors[i]["bal"] -= amount
        creditors[j]["bal"] -= amount
        if debtors[i]["bal"] == 0: i += 1
        if creditors[j]["bal"] == 0: j += 1

    return render_template("summary.html", users=data["users"], balances=balances, settlements=settlements)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5050)
