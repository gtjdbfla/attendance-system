import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

stdin, stdout, stderr = client.exec_command("curl -s http://localhost:8000/api/attendance/today")
print(stdout.read().decode())
print(stderr.read().decode())

client.close()
