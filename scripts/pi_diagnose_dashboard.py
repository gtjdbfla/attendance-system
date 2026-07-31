import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmds = [
    "date",
    f"cd {REMOTE_DIR} && docker compose exec -T attendance date",
    "curl -s http://localhost:8000/api/attendance",
    "curl -s http://localhost:8000/api/people",
    f"cd {REMOTE_DIR} && docker compose exec -T attendance md5sum static/dashboard.js static/dashboard.html",
    f"md5sum {REMOTE_DIR}/static/dashboard.js {REMOTE_DIR}/static/dashboard.html",
    f"cd {REMOTE_DIR} && docker compose images",
    f"cd {REMOTE_DIR} && docker compose logs --no-color --tail 40",
]
for cmd in cmds:
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print("[stderr]", err)

client.close()
