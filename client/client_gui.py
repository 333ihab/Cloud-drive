import os
import time
import threading
import requests
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import webbrowser
import shutil

# =============================
# CONFIGURATION
# =============================
SERVER = "http://127.0.0.1:5000"
SYNC_FOLDER = "sync_folder"
SYNC_INTERVAL = 5

os.makedirs(SYNC_FOLDER, exist_ok=True)

USER_ID = None
IS_ADMIN = False
sync_running = False

# =============================
# API FUNCTIONS
# =============================
def api_login(username, password):
    r = requests.post(
        f"{SERVER}/login",
        json={"username": username, "password": password},
        timeout=5
    )
    r.raise_for_status()
    return r.json()

def api_files():
    r = requests.get(f"{SERVER}/files/{USER_ID}", timeout=5)
    return r.json()

def upload_file(filename):
    with open(os.path.join(SYNC_FOLDER, filename), "rb") as f:
        requests.post(
            f"{SERVER}/upload",
            files={"file": f},
            data={"user_id": USER_ID}
        )

def download_file(filename):
    r = requests.get(f"{SERVER}/download/{USER_ID}/{filename}")
    with open(os.path.join(SYNC_FOLDER, filename), "wb") as f:
        f.write(r.content)

def delete_file(filename):
    requests.post(
        f"{SERVER}/delete",
        json={"user_id": USER_ID, "filename": filename}
    )

# =============================
# SYNC ENGINE
# =============================
def local_files():
    return {
        f: os.path.getmtime(os.path.join(SYNC_FOLDER, f))
        for f in os.listdir(SYNC_FOLDER)
        if os.path.isfile(os.path.join(SYNC_FOLDER, f))
    }

def sync_once():
    try:
        local = local_files()
        server = api_files()
        server_map = {f["filename"]: f for f in server}

        # Upload new/modified files
        for f, t in local.items():
            if f not in server_map or t > server_map[f]["last_modified"]:
                upload_file(f)

        # Download server updates
        for f, info in server_map.items():
            path = os.path.join(SYNC_FOLDER, f)
            if info["deleted"]:
                if os.path.exists(path):
                    os.remove(path)
            elif f not in local or info["last_modified"] > local.get(f, 0):
                download_file(f)

        # Propagate deletions
        for f in server_map:
            if f not in local:
                delete_file(f)

        root.after(0, lambda: status_var.set("✔ Synced"))

    except Exception:
        root.after(0, lambda: status_var.set("✖ Sync Error"))

def auto_sync():
    global sync_running
    sync_running = True
    while sync_running:
        root.after(0, lambda: status_var.set("⟳ Syncing"))
        sync_once()
        time.sleep(SYNC_INTERVAL)

# =============================
# UI CALLBACKS
# =============================
def login_action():
    global USER_ID, IS_ADMIN

    username = user_entry.get()
    password = pass_entry.get()

    try:
        result = api_login(username, password)
        USER_ID = result["user_id"]
        IS_ADMIN = result["is_admin"] == 1

        login_card.pack_forget()
        dashboard.pack(fill="both", expand=True)

        status_var.set(
            f"Logged in as {username}" + (" (Admin)" if IS_ADMIN else "")
        )

        threading.Thread(target=auto_sync, daemon=True).start()

    except requests.exceptions.HTTPError:
        messagebox.showerror("Login Failed", "Invalid username or password")
    except Exception:
        messagebox.showerror("Error", "Server not reachable")

def manual_sync():
    threading.Thread(target=sync_once, daemon=True).start()

def pause_sync():
    global sync_running
    sync_running = False
    status_var.set("⏸ Paused")

def open_folder():
    webbrowser.open(os.path.abspath(SYNC_FOLDER))

# =============================
# UPLOAD FILE BUTTON (FILE PICKER)
# =============================
def manual_upload():
    file_path = filedialog.askopenfilename(
        title="Select a file to upload"
    )
    if not file_path:
        return

    filename = os.path.basename(file_path)
    destination = os.path.join(SYNC_FOLDER, filename)

    try:
        shutil.copy2(file_path, destination)
        messagebox.showinfo(
            "Upload",
            f"'{filename}' added to sync folder.\nUploading automatically."
        )
    except Exception as e:
        messagebox.showerror("Upload Failed", str(e))

# =============================
# FILE LIST AUTO REFRESH
# =============================
def refresh_file_list():
    file_list.delete(0, tk.END)
    for f in os.listdir(SYNC_FOLDER):
        file_list.insert(tk.END, f)
    root.after(1000, refresh_file_list)

# =============================
# UI SETUP (AESTHETIC)
# =============================
root = tk.Tk()
root.title("Cloud Drive")
root.geometry("650x500")
root.configure(bg="#0f172a")

style = ttk.Style()
style.theme_use("default")

style.configure("Card.TFrame", background="#1e293b")
style.configure(
    "Title.TLabel",
    font=("Segoe UI", 20, "bold"),
    background="#1e293b",
    foreground="white"
)
style.configure(
    "Text.TLabel",
    background="#1e293b",
    foreground="#cbd5f5"
)
style.configure(
    "Status.TLabel",
    background="#0f172a",
    foreground="#38bdf8",
    font=("Segoe UI", 10, "bold")
)
style.configure("TButton", font=("Segoe UI", 10), padding=6)

# =============================
# LOGIN CARD
# =============================
login_card = ttk.Frame(root, style="Card.TFrame", padding=40)
login_card.pack(expand=True)

ttk.Label(login_card, text="☁ Cloud Drive", style="Title.TLabel").pack(pady=(0, 10))
ttk.Label(
    login_card,
    text="Sign in to your cloud storage",
    style="Text.TLabel"
).pack(pady=(0, 20))

user_entry = ttk.Entry(login_card, width=32)
user_entry.pack(pady=6)
user_entry.insert(0, "Username")

pass_entry = ttk.Entry(login_card, width=32, show="*")
pass_entry.pack(pady=6)

ttk.Button(login_card, text="Login", command=login_action).pack(pady=20)

# =============================
# DASHBOARD
# =============================
dashboard = ttk.Frame(root, padding=10)

status_var = tk.StringVar(value="Idle")
ttk.Label(
    dashboard,
    textvariable=status_var,
    style="Status.TLabel"
).pack(anchor="w", pady=(0, 10))

controls = ttk.Frame(dashboard)
controls.pack(fill="x")

ttk.Button(controls, text="Upload File", command=manual_upload).pack(side="left")
ttk.Button(controls, text="Sync Now", command=manual_sync).pack(side="right", padx=5)
ttk.Button(controls, text="Pause", command=pause_sync).pack(side="right")

file_list = tk.Listbox(
    dashboard,
    bg="#020617",
    fg="#e5e7eb",
    selectbackground="#2563eb",
    borderwidth=0,
    font=("Segoe UI", 11),
    height=14
)
file_list.pack(fill="both", expand=True, pady=15)

ttk.Button(
    dashboard,
    text="Open Sync Folder",
    command=open_folder
).pack(anchor="w")

# =============================
# START APP
# =============================
refresh_file_list()
root.mainloop()
