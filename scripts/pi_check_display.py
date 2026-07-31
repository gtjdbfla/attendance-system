import paramiko

HOST = "10.243.176.142"
USER = "willtek"
PASS = "1234"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USER, password=PASS, timeout=10)

cmds = [
    "for f in /sys/class/drm/*/status; do echo \"$f: $(cat $f)\"; done",
    "ls /sys/class/backlight/ 2>/dev/null || echo 'no backlight class found'",
    "tvservice -s 2>/dev/null || echo 'tvservice not available'",
    "DISPLAY=:0 xrandr 2>/dev/null || echo 'xrandr not available (probably Wayland)'",
    "wlr-randr 2>/dev/null || echo 'wlr-randr not available'",
]
for cmd in cmds:
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print("[stderr]", err)

client.close()
