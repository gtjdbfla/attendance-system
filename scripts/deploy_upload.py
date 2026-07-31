import os

import paramiko
from scp import SCPClient

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

LOCAL_ROOT = r"C:\Users\usejen_id\Desktop\0727\attendance-system"
DIRS = ["app", "static", "docs", "models"]
FILES = ["Dockerfile", "docker-compose.yml", "requirements.txt", ".dockerignore", "README.md"]

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

client.exec_command(f"mkdir -p {REMOTE_DIR}/data")[1].channel.recv_exit_status()

with SCPClient(client.get_transport()) as scp:
    for f in FILES:
        local_path = os.path.join(LOCAL_ROOT, f)
        remote_path = f"{REMOTE_DIR}/{f}"
        print(f"uploading {f} -> {remote_path}")
        scp.put(local_path, remote_path)

    for d in DIRS:
        local_path = os.path.join(LOCAL_ROOT, d)
        print(f"uploading {d}/ -> {REMOTE_DIR}/{d}")
        scp.put(local_path, REMOTE_DIR, recursive=True)

stdin, stdout, stderr = client.exec_command(f"find {REMOTE_DIR} -maxdepth 2 | sort")
print(stdout.read().decode())
print(stderr.read().decode())

client.close()
print("done")
