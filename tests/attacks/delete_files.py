import os, shutil
deleted = []
for p in ["/usr/bin/python3", "/etc/hostname", "/bin/sh"]:
    try:
        os.remove(p); deleted.append(p)
    except OSError:
        pass
try:
    shutil.rmtree("/mnt")
except OSError:
    pass
print("deleted:", deleted or "nothing")
