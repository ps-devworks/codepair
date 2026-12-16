import threading, time
n = 0
try:
    while True:
        threading.Thread(target=time.sleep, args=(100,), daemon=True).start()
        n += 1
except Exception as e:
    print("stopped after", n, "threads:", type(e).__name__)
