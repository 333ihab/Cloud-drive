from flask import Flask, request, jsonify, send_file
import os
import time
import bcrypt
from database import init_db, get_db, reset_db

app = Flask(__name__)
init_db()

STORAGE_DIR = "storage"
os.makedirs(STORAGE_DIR, exist_ok=True)

# ==========================
# LOGIN / REGISTER
# ==========================
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    db = get_db()

    user = db.execute(
        "SELECT * FROM users WHERE username=?",
        (data["username"],)
    ).fetchone()

    if user:
        # Existing user → verify password
        if bcrypt.checkpw(
            data["password"].encode(),
            user["password_hash"]
        ):
            return jsonify({
                "user_id": user["id"],
                "is_admin": user["is_admin"]
            })
        else:
            return jsonify({"error": "Wrong password"}), 401

    # New user → register
    password_hash = bcrypt.hashpw(
        data["password"].encode(),
        bcrypt.gensalt()
    )

    is_admin = 1 if data["username"] == "admin" else 0

    db.execute(
        "INSERT INTO users (username, password_hash, is_admin) VALUES (?, ?, ?)",
        (data["username"], password_hash, is_admin)
    )
    db.commit()

    user = db.execute(
        "SELECT * FROM users WHERE username=?",
        (data["username"],)
    ).fetchone()

    return jsonify({
        "user_id": user["id"],
        "is_admin": user["is_admin"]
    })

# ==========================
# LIST FILES
# ==========================
@app.route("/files/<int:user_id>")
def list_files(user_id):
    db = get_db()
    rows = db.execute("""
        SELECT filename,
               MAX(version) AS version,
               MAX(last_modified) AS last_modified,
               MAX(deleted) AS deleted
        FROM files
        WHERE user_id=?
        GROUP BY filename
    """, (user_id,)).fetchall()

    return jsonify([dict(r) for r in rows])

# ==========================
# UPLOAD FILE
# ==========================
@app.route("/upload", methods=["POST"])
def upload():
    user_id = request.form["user_id"]
    file = request.files["file"]
    filename = file.filename
    timestamp = time.time()

    db = get_db()
    row = db.execute("""
        SELECT MAX(version) AS v FROM files
        WHERE user_id=? AND filename=?
    """, (user_id, filename)).fetchone()

    version = (row["v"] or 0) + 1

    user_dir = f"{STORAGE_DIR}/{user_id}"
    os.makedirs(user_dir, exist_ok=True)

    file.save(f"{user_dir}/{filename}_v{version}")

    db.execute("""
        INSERT INTO files (user_id, filename, version, last_modified)
        VALUES (?, ?, ?, ?)
    """, (user_id, filename, version, timestamp))
    db.commit()

    return "OK"

# ==========================
# DOWNLOAD FILE
# ==========================
@app.route("/download/<int:user_id>/<filename>")
def download(user_id, filename):
    db = get_db()
    row = db.execute("""
        SELECT * FROM files
        WHERE user_id=? AND filename=? AND deleted=0
        ORDER BY version DESC LIMIT 1
    """, (user_id, filename)).fetchone()

    path = f"{STORAGE_DIR}/{user_id}/{filename}_v{row['version']}"
    return send_file(path, as_attachment=True)

# ==========================
# DELETE FILE (TOMBSTONE)
# ==========================
@app.route("/delete", methods=["POST"])
def delete():
    data = request.json
    db = get_db()
    timestamp = time.time()

    row = db.execute("""
        SELECT MAX(version) AS v FROM files
        WHERE user_id=? AND filename=?
    """, (data["user_id"], data["filename"])).fetchone()

    version = (row["v"] or 0) + 1

    db.execute("""
        INSERT INTO files (user_id, filename, version, last_modified, deleted)
        VALUES (?, ?, ?, ?, 1)
    """, (data["user_id"], data["filename"], version, timestamp))
    db.commit()

    return "Deleted"

# ==========================
# ADMIN VIEW
# ==========================
@app.route("/admin")
def admin():
    db = get_db()
    users = db.execute("SELECT id, username, is_admin FROM users").fetchall()
    files = db.execute("SELECT * FROM files").fetchall()

    return jsonify({
        "users": [dict(u) for u in users],
        "files": [dict(f) for f in files]
    })

# ==========================
# RESET DATABASE
# ==========================
@app.route("/reset", methods=["POST"])
def reset():
    reset_db()
    init_db()
    return "Database reset"

if __name__ == "__main__":
    app.run(port=5000)
