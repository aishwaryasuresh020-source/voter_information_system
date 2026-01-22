from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from cryptography.fernet import Fernet
import datetime
import random

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ---------------- Encryption setup ----------------
key = Fernet.generate_key()
cipher = Fernet(key)

# ---------------- USERS (Encrypted Passwords + Fields) ----------------
# Added polling_station and party_heading for each voter
users = {
    "voter1": {
        "password": generate_password_hash("pass123"),
        "role": "voter",
        "constituency": "North",
        "polling_station": "Station A",
        "registration_status": cipher.encrypt("Registered".encode()).decode(),
        "party_heading": "Party X"
    },
    "voter2": {
        "password": generate_password_hash("pass456"),
        "role": "voter",
        "constituency": "South",
        "polling_station": "Station B",
        "registration_status": cipher.encrypt("Not Registered".encode()).decode(),
        "party_heading": "Party Y"
    },
    "admin": {
        "password": generate_password_hash("admin123"),
        "role": "admin"
    }
}

# ---------------- ML-LIKE RECOMMENDATION ENGINE ----------------
def get_recommendations(user):
    status = cipher.decrypt(user["registration_status"].encode()).decode()
    recs = []
    if status != "Registered":
        recs.append("⚠ Complete voter registration before the deadline")
    else:
        recs.append("✅ You are registered and eligible to vote")
    recs.append("📈 High voter turnout predicted in your constituency")
    recs.append("🗓 Next election expected within 2 months")
    recs.append("🕒 Voting early reduces waiting time")
    recs.append(f"📍 Your polling station: {user.get('polling_station','TBD')}")
    return recs

# ---------------- AUDIT LOG ----------------
def log_action(user, action):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open("audit.log", "a") as f:
        f.write(f"{timestamp} | {user} | {action}\n")

# ---------------- ML DATA ANOMALY CHECK ----------------
def check_data_anomaly(data):
    for val in data.values():
        if val < 0 or val > 100:
            print(f"[WARNING] Anomalous data detected: {data}")
            return True
    return False

# ---------------- ROUTES ----------------
@app.route("/")
def home():
    return render_template("home.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    role = request.args.get("role", "voter")

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = users.get(username)

        if user and check_password_hash(user["password"], password):
            if user["role"] != role:
                return "Unauthorized access"

            # Simulate MFA with OTP
            session["temp_user"] = username
            session["temp_role"] = user["role"]
            otp = random.randint(100000, 999999)
            session["otp"] = str(otp)
            print(f"[DEBUG] OTP for {username}: {otp}")  # For hackathon demo
            return redirect(url_for("mfa"))

        return render_template("login.html", role=role, error="Invalid credentials")

    return render_template("login.html", role=role)

# ---------------- MFA VERIFICATION ----------------
@app.route("/mfa", methods=["GET", "POST"])
def mfa():
    if "temp_user" not in session:
        return redirect(url_for("home"))

    if request.method == "POST":
        entered_otp = request.form.get("otp")
        if entered_otp == session.get("otp"):
            session["username"] = session.pop("temp_user")
            session["role"] = session.pop("temp_role")
            session.pop("otp")
            log_action(session["username"], "Logged in (MFA verified)")
            return redirect(url_for("voter_dashboard") if session["role"]=="voter" else url_for("admin_dashboard"))
        else:
            return render_template("mfa.html", error="Invalid OTP")
    return render_template("mfa.html")

# ---------------- VOTER DASHBOARD ----------------
@app.route("/voter")
def voter_dashboard():
    if "username" not in session or session.get("role") != "voter":
        return redirect(url_for("login", role="voter"))

    username = session["username"]
    details = users[username]

    # Decrypt registration status
    registration_status = cipher.decrypt(details["registration_status"].encode()).decode()

    # Recommendations
    recommendations = get_recommendations(details)

    # Flash notifications
    flash("Reminder: Upcoming election in your constituency! 📢")
    flash("Deadline to register: 28th Feb 2026")

    # Constituency participation heatmap data
    constituency_data = {
        "North": 85,
        "South": 70,
        "East": 60,
        "West": 75
    }

    # Check for anomalies
    check_data_anomaly(constituency_data)

    log_action(username, "Viewed voter dashboard")
    return render_template(
        "voter.html",
        user=username,
        constituency=details["constituency"],
        registration_status=registration_status,
        recommendations=recommendations,
        constituency_data=constituency_data
    )

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin")
def admin_dashboard():
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login", role="admin"))

    log_action(session["username"], "Viewed all voters")

    # DECRYPT registration_status for display
    display_users = {}
    for uname, details in users.items():
        display_details = details.copy()
        if details.get("role") == "voter":
            display_details["registration_status"] = cipher.decrypt(details["registration_status"].encode()).decode()
        display_users[uname] = display_details

    # Prepare party counts
    party_counts = {}
    for uname, details in display_users.items():
        party = details.get("party_heading")
        if party:
            party_counts[party] = party_counts.get(party,0)+1

    return render_template("admin.html", users=display_users, party_counts=party_counts)

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    user = session.get("username", "Unknown")
    session.clear()
    log_action(user, "Logged out")
    return redirect(url_for("home"))

# ---------------- MAIN ----------------
if __name__ == "__main__":
    app.run(debug=True)
