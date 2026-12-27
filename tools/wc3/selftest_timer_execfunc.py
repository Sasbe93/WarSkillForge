#!/usr/bin/env python3
"""Regression selftest: check_timer_sleep.py follows ExecuteFunc("...") targets, because ExecuteFunc runs in the same
thread and a wait in the called function still kills a timer callback thread. TriggerExecute targets run in a new thread
and are not followed.

Run from the repository root:
  python3 tools/wc3/selftest_timer_execfunc.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CHECK = os.path.join(HERE, "check_timer_sleep.py")
ERRORS = []

TIMER = """function Scene takes nothing returns nothing
    call TriggerSleepAction(2.0)
endfunction
function Tick takes nothing returns nothing
    call %s
endfunction
function main takes nothing returns nothing
    call TimerStart(CreateTimer(), 1.0, false, function Tick)
endfunction
"""


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, call):
    p = os.path.join(td, name + ".j")
    open(p, "w").write(TIMER % call)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "execfunc", 'ExecuteFunc("Scene")')
        need(rc != 0 and "Scene" in out, "sleep inside an ExecuteFunc target of a timer callback not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "trigexec", "TriggerExecute(gg_trg_Scene)")
        need(rc == 0, "TriggerExecute target wrongly followed: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_timer_execfunc: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
