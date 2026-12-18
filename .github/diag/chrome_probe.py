"""Temporary CI diagnostic: time headless Chrome's debug port on a cold runner."""
import os, socket, subprocess, sys, tempfile, time, urllib.request

chrome = sys.argv[1]
for i in range(int(sys.argv[2])):
    d = tempfile.mkdtemp()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        cdp = s.getsockname()[1]
    err = open(os.path.join(d, "err"), "w")
    t = time.time()
    p = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=%d" % cdp, "--user-data-dir=" + d,
                          "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-extensions",
                          "--disable-features=msImplicitSignin", "about:blank"], stdout=subprocess.DEVNULL, stderr=err)
    ok = False
    marks = []
    while time.time() - t < 90:
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/json/version" % cdp, timeout=1).close()
            ok = True
            break
        except OSError as e:
            if not marks or marks[-1][1] != type(e).__name__:
                marks.append((round(time.time() - t, 2), type(e).__name__, str(e)[:80]))
            if p.poll() is not None:
                break
            time.sleep(0.2)
    dt = time.time() - t
    print("RUN %d %.2fs ok=%s exit=%s marks=%s" % (i, dt, ok, p.poll(), marks), flush=True)
    if not ok or dt > 3:
        err.flush()
        print("STDERR:\n" + open(os.path.join(d, "err")).read()[-4000:], flush=True)
        if p.poll() is None:
            subprocess.run(["ps", "-o", "pid,etime,stat,wchan:30,cmd", "--ppid", str(p.pid)])
            subprocess.run(["timeout", "10", "sudo", "py-spy", "--version"], capture_output=True)
            subprocess.run(["bash", "-c", "ss -ltnp | grep -i chrome; cat /proc/%d/wchan; echo" % p.pid])
    p.kill()
    p.wait()
