import os

import paramiko
from scp import SCPClient

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"
REMOTE_DIR = "/home/willtek/attendance-system"
LOCAL_SCRIPT = os.path.join(os.path.dirname(__file__), "_fix_timezone_tmp.py")

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

with SCPClient(client.get_transport()) as scp:
    scp.put(LOCAL_SCRIPT, f"{REMOTE_DIR}/data/_fix_timezone_tmp.py")

cmd = f"cd {REMOTE_DIR} && docker compose exec -T attendance python3 data/_fix_timezone_tmp.py"
stdin, stdout, stderr = client.exec_command(cmd)
print(stdout.read().decode())
print(stderr.read().decode())

client.exec_command(f"rm -f {REMOTE_DIR}/data/_fix_timezone_tmp.py")

stdin, stdout, stderr = client.exec_command("curl -s http://localhost:8000/api/attendance/today")
print("\nafter fix:")
print(stdout.read().decode())

client.close()
