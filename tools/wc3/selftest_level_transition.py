#!/usr/bin/env python3
"""Regression selftest: check_level_transition.py fails level transitions / quest setup that sleep (Shot, StoryCut,
TriggerSleepAction), DestroyQuest on registered quests, and stage drives with more stages than the trigger-test budget.

Run from the repository root:
  python3 tools/wc3/selftest_level_transition.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_level_transition.py")
ERRORS = []

LIB = """function StoryCut takes real x, real y returns nothing
    call TriggerSleepAction(0.35)
endfunction
function Shot takes real x, real y, real dur returns nothing
    if dur > 0.0 then
        call StoryCut(x, y)
    endif
endfunction
"""


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, j, drive=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    p = os.path.join(d, "war3map.j")
    open(p, "w").write(j)
    if drive is not None:
        open(os.path.join(d, "war3map.ttdrive.j"), "w").write(drive)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        bad = LIB + """function QuestSetupLevel2 takes nothing returns nothing
    set udg_Q2 = CreateQuest()
    call Shot(-4000.0, 3000.0, 1.0)
endfunction
"""
        rc, out = run(td, "shot", bad)
        need(rc != 0 and "transition_sleep" in out, "far Shot in quest setup of a level not reported: rc=%s\n%s" % (rc, out))
        good = LIB + """function QuestSetupLevel2 takes nothing returns nothing
    set udg_Q2 = CreateQuest()
    call SetCameraPosition(-4000.0, 3000.0)
endfunction
"""
        rc, out = run(td, "direct", good)
        need(rc == 0, "quest setup with direct camera should pass: rc=%s\n%s" % (rc, out))
        dq = """function EnterNextLevel takes nothing returns nothing
    call QuestSetCompleted(udg_Q1, true)
    call DestroyQuest(udg_Q1)
endfunction
function SetupQuests takes nothing returns nothing
    set udg_Q1 = CreateQuest()
endfunction
"""
        rc, out = run(td, "destroy", dq)
        need(rc != 0 and "quest_destroyed" in out, "DestroyQuest on a registered quest not reported: rc=%s\n%s" % (rc, out))
        keep = dq.replace("    call DestroyQuest(udg_Q1)\n", "")
        rc, out = run(td, "keep", keep)
        need(rc == 0, "completed quest kept should pass: rc=%s\n%s" % (rc, out))
        drive = "function TestStageDrive takes nothing returns nothing\n" + "".join(
            "    if gTTDriveStage == %d then\n        set gTTDriveStage = %d\n    endif\n" % (k, k + 1) for k in range(1, 140)
        ) + "endfunction\nfunction TestStageRead takes nothing returns integer\n    return gTTDriveStage\nendfunction\n"
        rc, out = run(td, "budget", good, drive)
        need(rc != 0 and "drive_budget" in out, "stage drive with 139 stages beyond the budget not reported: rc=%s\n%s" % (rc, out))
        drive_sleep = LIB + "function EnterLevel3 takes nothing returns nothing\n    call TriggerSleepAction(1.0)\nendfunction\n" + \
            "function TestStageDrive takes nothing returns nothing\n    call EnterLevel3()\nendfunction\nfunction TestStageRead takes nothing returns integer\n    return gTTDriveStage\nendfunction\n"
        rc, out = run(td, "drivesleep", good, drive_sleep)
        need(rc != 0 and "transition_sleep" in out, "stage drive reaching a sleeping level entry not reported: rc=%s\n%s" % (rc, out))
        # original case: 29 tasks against a hard-coded 12-step budget
        drive29 = "function TestStageDrive takes nothing returns nothing\n" + "".join(
            "    if gTTDriveStage == %d then\n        set gTTDriveStage = %d\n    endif\n" % (k, k + 1) for k in range(1, 30)
        ) + "endfunction\nfunction TestStageRead takes nothing returns integer\n    return gTTDriveStage\nendfunction\n"
        rc, out = run(td, "explicit12", good, drive29 + "// generated with --drive-steps 12\n")
        need(rc != 0 and "drive_budget" in out and "29 tasks" in out, "29 tasks against an explicit 12-step budget not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "explicit_const", good, drive29 + "constant integer TT_DRIVESTEPS = 12\n")
        need(rc != 0 and "drive_budget" in out, "29 tasks against TT_DRIVESTEPS = 12 not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "explicit_ok", good, drive29 + "// generated with --drive-steps 40\n")
        need(rc == 0, "29 tasks with an explicit 40-step budget should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "auto29", good, drive29)
        need(rc == 0, "29 tasks with the auto-sized budget should pass: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_level_transition: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
