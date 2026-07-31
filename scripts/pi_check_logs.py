import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmds = [
    f"cd {REMOTE_DIR} && docker compose logs --no-color --tail 100",
    "curl -s -o /dev/null -w 'kiosk http status: %{http_code}\\n' http://localhost:8000/kiosk",
    "curl -s -o /dev/null -w 'dashboard http status: %{http_code}\\n' http://localhost:8000/dashboard",
    "curl -s http://localhost:8000/api/people",
]
for cmd in cmds:
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    print(out)
    if err:
        print("[stderr]", err)

client.close()
