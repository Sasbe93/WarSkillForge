#!/usr/bin/env python3
"""Regression selftest: check_quest_status_label.py warns when quests are completed or failed without
ForceQuestDialogUpdate, and the shared SQ_Done / SQ_Fail helpers refresh the quest dialog.

Run from the repository root:
  python3 tools/wc3/selftest_quest_status_label.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_quest_status_label.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, j):
    p = os.path.join(td, name + ".j")
    open(p, "w").write(j)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "norefresh", 'function Done takes nothing returns nothing\n    call QuestSetTitle(udg_Q1, "Light the beacon")\n    call SQ_Done(udg_Q1, "Light the beacon")\nendfunction\n')
        need("quest_dialog_not_refreshed" in out, "quest completed without ForceQuestDialogUpdate not warned:\n" + out)
        rc, out = run(td, "refresh", 'function Done takes nothing returns nothing\n    call QuestSetCompleted(udg_Q1, true)\n    call ForceQuestDialogUpdate()\nendfunction\n')
        need("quest_dialog_not_refreshed" not in out, "refreshed quest dialog wrongly warned:\n" + out)
        rc, out = run(td, "trail", 'function Make takes nothing returns nothing\n    call QuestSetTitle(udg_Q1, "Light the beacon\\n")\nendfunction\n')
        need("quest_title_trailing_break" in out, "quest title ending with a line break not warned:\n" + out)
    lib = open(os.path.join(HERE, "jass_story.j"), encoding="utf8").read()
    for fn in ("SQ_Done", "SQ_Fail"):
        m = re.search(r"function %s takes [^\n]*\n(.*?)\nendfunction" % fn, lib, re.S)
        need(m is not None and "ForceQuestDialogUpdate()" in m.group(1), "shared helper %s does not call ForceQuestDialogUpdate" % fn)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_quest_status_label: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
