"""The shim and Cameo's dialogs, with real windows: run_all.sh is headless, so this needs a display of its own (token t).

    Xvnc :77 -ac -SecurityTypes None -localhost &
    DISPLAY=:77 java -Dcameo.probe.shim.token=t -cp "<groovy.jar>:classes-5.0-jdk17" groovy.ui.GroovyMain run_shim.groovy ../../cameo-probe/shim/probe_shim.groovy &
    python3 dialog_checks.py

Passed on Groovy 3.0, 4.0 and 5.0 on 2026-12-31. Takes 35 s: one check waits for the shim's time limit.
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cameo-probe"))
from cameo_probe.doctor import TOKEN_HEADER  # noqa: E402
from cameo_probe.executors import HttpExecutor  # noqa: E402

OPEN = """def f = new javax.swing.JDialog((java.awt.Frame) null, "Question", true); f.setSize(200, 100)
def t = new javax.swing.Timer(%d, { f.dispose() } as java.awt.event.ActionListener); t.setRepeats(false); t.start()
f.setVisible(true); return "answered\""""
bad = 0


def run(code, thread="edt"):
    return HttpExecutor("http://127.0.0.1:18750/probe", timeout_s=60, thread=thread, headers={TOKEN_HEADER: "t"}).execute(code)


def check(name, good, got):
    global bad
    print("ok  " if good else "FAIL", name, "" if good else got)
    bad += not good


r = run("return 'x'")
check("nothing open", r.ok and r.dialogs == (), r)
r = run(OPEN % 1500)
check("a dialog during a snippet is reported", r.ok and r.value == "answered" and r.dialogs == ("Question (JDialog)",), r)
waiting = threading.Thread(target=lambda: run(OPEN % 3000))
waiting.start()
time.sleep(1.2)
began = time.time()
r = run("System.setProperty('probe.ran', 'yes'); return 'ran'")
check("behind a dialog nothing runs, and it says so at once", not r.ok and "Question" in r.error_message and r.dialogs and time.time() - began < 1, r)
r = run("return System.getProperty('probe.ran')", "http")
check("it did not run, and the http thread still answers", r.ok and r.value is None, r)
waiting.join()
r = run("return 'x'")
check("answered: all as before", r.ok and r.dialogs == (), r)
run("def f = new javax.swing.JFrame('Plain'); f.setSize(100, 100); f.setVisible(true); return 'x'")
r = run("return 'x'")
check("an ordinary window is no dialog", r.ok and r.dialogs == (), r)
began = time.time()
r = run(OPEN % 27000)
check("no answer within 25 s: the message names the dialog", not r.ok and "still running" in r.error_message
      and "Question (JDialog)" in r.error_message and 24 < time.time() - began < 27, r)
sys.exit(bad)
