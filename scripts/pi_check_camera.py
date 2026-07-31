import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

print("$ curl -s -X POST http://localhost:8000/api/attendance/check")
stdin, stdout, stderr = client.exec_command(
    "curl -s -w '\\nhttp_status:%{http_code}\\n' -X POST http://localhost:8000/api/attendance/check"
)
print(stdout.read().decode(errors="replace"))
print(stderr.read().decode(errors="replace"))

print(f"\n$ docker compose logs --no-color --tail 60")
stdin, stdout, stderr = client.exec_command(f"cd {REMOTE_DIR} && docker compose logs --no-color --tail 60")
print(stdout.read().decode(errors="replace"))

client.close()
