import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmds = [
    "date",
    "timedatectl",
]
for cmd in cmds:
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print("[stderr]", err)

client.close()
