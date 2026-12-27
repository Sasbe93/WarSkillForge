#!/usr/bin/env python3
"""Regression selftest: check_credits_quest.py warns when a credits/help quest repeats the main objective or the mission
premise; credits/help entries with only credits and controls do not warn.

Run from the repository root:
  python3 tools/wc3/selftest_credits_quest.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_credits_quest.py")
ERRORS = []

MAIN = ('    set udg_Q1 = CreateQuest()\n    call QuestSetTitle(udg_Q1, "Reach the lighthouse")\n'
        '    call QuestSetDescription(udg_Q1, "Escort the keeper through the marsh and relight the lighthouse beacon before dawn.")\n'
        '    call QuestSetRequired(udg_Q1, true)\n')


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, credits_desc):
    p = os.path.join(td, name + ".j")
    j = ("function Quests takes nothing returns nothing\n" + MAIN +
         '    set udg_Q9 = CreateQuest()\n    call QuestSetTitle(udg_Q9, "Credits and Help")\n    call QuestSetDescription(udg_Q9, "%s")\n' % credits_desc +
         "    call QuestSetRequired(udg_Q9, false)\nendfunction\n")
    open(p, "w").write(j)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "repeat", "Escort the keeper through the marsh and relight the lighthouse beacon before dawn. Map by A. Voice by B.")
        need("credits_repeat_objective" in out, "credits quest repeating the main objective not warned:\n" + out)
        rc, out = run(td, "premise", "In this map you lead a small band of refugees. Build: A. Voices: B.")
        need("credits_repeat_premise" in out, "credits quest starting with the premise not warned:\n" + out)
        rc, out = run(td, "goal", "Your goal is explained in the main quest. Press F9 for the menu.")
        need("credits_repeat_objective" in out, "credits quest with objective wording not warned:\n" + out)
        rc, out = run(td, "good", "Map and triggers: A. Voices: B, C. Press F9 for the menu, F10 for allies. Type -cam 200 to change the camera distance.")
        need("WARN " not in out, "credits quest with only credits and controls wrongly warned:\n" + out)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_credits_quest: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
