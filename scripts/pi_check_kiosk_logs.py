import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmds = [
    f"cd {REMOTE_DIR} && docker compose exec -T attendance md5sum static/kiosk.js static/kiosk.html",
    f"md5sum {REMOTE_DIR}/static/kiosk.js {REMOTE_DIR}/static/kiosk.html",
    "curl -s -D - -o /dev/null http://localhost:8000/static/kiosk.js",
    f"cd {REMOTE_DIR} && docker compose logs --no-color --tail 80",
]
for cmd in cmds:
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print("[stderr]", err)

client.close()
