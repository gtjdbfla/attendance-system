import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmd = f"cd {REMOTE_DIR} && docker compose up -d --build 2>&1"
print(f"$ {cmd}")
stdin, stdout, stderr = client.exec_command(cmd, get_pty=True)
for line in iter(stdout.readline, ""):
    print(line, end="")
exit_status = stdout.channel.recv_exit_status()
print(f"\n[exit status: {exit_status}]")

print("\n$ docker compose ps")
stdin, stdout, stderr = client.exec_command(f"cd {REMOTE_DIR} && docker compose ps")
print(stdout.read().decode())
print(stderr.read().decode())

client.close()
