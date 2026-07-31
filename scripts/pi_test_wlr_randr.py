import time

import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)


def run(cmd):
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    out = stdout.read().decode()
    err = stderr.read().decode()
    print(out)
    if err:
        print("[stderr]", err)
    return out, err


run("echo $XDG_RUNTIME_DIR")
run("ls /run/user/*/wayland* 2>/dev/null || echo 'no wayland socket found under /run/user'")
_, err_off = run("wlr-randr --output HDMI-A-1 --off")
time.sleep(3)
_, err_on = run("wlr-randr --output HDMI-A-1 --on")
print("\noff_error:", err_off.strip() or "(none)")
print("on_error:", err_on.strip() or "(none)")

client.close()
