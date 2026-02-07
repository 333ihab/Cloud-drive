import os
import time
import requests

# Server address
SERVER = "http://127.0.0.1:5000"

# Folder to synchronize
SYNC_FOLDER = "sync_folder"

# Ensure sync folder exists
os.makedirs(SYNC_FOLDER, exist_ok=True)

# --------------------------------
# TAKE USER INPUT
# --------------------------------
USERNAME = input("Enter username: ")
PASSWORD = input("Enter password: ")

# --------------------------------
# LOGIN FUNCTION
# --------------------------------
def login():
    response = requests.post(
        f"{SERVER}/login",
        json={"username": USERNAME, "password": PASSWORD}
    )
    return response.json()["user_id"]

# Get user ID after login
USER_ID = login()
print(f"Logged in as '{USERNAME}' (User ID: {USER_ID})")

# --------------------------------
# GET LOCAL FILES
# --------------------------------
def get_local_files():
    files = {}
    for file in os.listdir(SYNC_FOLDER):
        path = os.path.join(SYNC_FOLDER, file)
        if os.path.isfile(path):
            files[file] = os.path.getmtime(path)
    return files

# --------------------------------
# GET SERVER FILES
# --------------------------------
def get_server_files():
    response = requests.get(f"{SERVER}/files/{USER_ID}")
    return response.json()

# --------------------------------
# UPLOAD FILE
# --------------------------------
def upload_file(filename):
    with open(os.path.join(SYNC_FOLDER, filename), "rb") as f:
        requests.post(
            f"{SERVER}/upload",
            files={"file": f},
            data={"user_id": USER_ID}
        )

# --------------------------------
# DOWNLOAD FILE
# --------------------------------
def download_file(filename):
    response = requests.get(f"{SERVER}/download/{USER_ID}/{filename}")
    with open(os.path.join(SYNC_FOLDER, filename), "wb") as f:
        f.write(response.content)

# --------------------------------
# DELETE FILE ON SERVER
# --------------------------------
def delete_server_file(filename):
    requests.post(
        f"{SERVER}/delete",
        json={"user_id": USER_ID, "filename": filename}
    )

# --------------------------------
# SYNC LOGIC
# --------------------------------
def sync():
    local_files = get_local_files()
    server_files = get_server_files()

    server_map = {f["filename"]: f for f in server_files}

    # Upload new or modified local files
    for file, mtime in local_files.items():
        if file not in server_map or mtime > server_map[file]["last_modified"]:
            upload_file(file)

    # Download new or updated server files
    for file, info in server_map.items():
        if info["deleted"]:
            path = os.path.join(SYNC_FOLDER, file)
            if os.path.exists(path):
                os.remove(path)
        elif file not in local_files or info["last_modified"] > local_files.get(file, 0):
            download_file(file)

    # Propagate local deletions
    for file in server_map:
        if file not in local_files:
            delete_server_file(file)

# --------------------------------
# CONTINUOUS SYNC LOOP
# --------------------------------
while True:
    sync()
    time.sleep(5)
