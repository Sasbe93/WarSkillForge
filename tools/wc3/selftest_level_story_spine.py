#!/usr/bin/env python3
"""Regression selftest: check_level_story_spine.py fails level maps whose design note only lists levels, without a
player-seat STORY_SPINE and a LEVEL_GOAL per level; a full retelling passes; non-level maps are skipped.

Run from the repository root:
  python3 tools/wc3/selftest_level_story_spine.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_level_story_spine.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, note, fname="war3map.j"):
    d = os.path.join(td, name)
    os.makedirs(d)
    p = os.path.join(d, fname)
    open(p, "w").write("function main takes nothing returns nothing\nendfunction\n")
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


LIST_ONLY = "# Design Note\nLEVEL_MAP\nLevel-based map.\n- Level 1: harbor\n- Level 2: lighthouse\n- Level 3: caves\n"
FULL = LIST_ONLY + (
    "STORY_SPINE: The keeper Mira wants to relight the coastal beacons before the winter fleet returns, so she sends the player "
    "from the harbor to the lighthouse and then into the caves, and each lit beacon opens the road to the next level.\n"
    "LEVEL_GOAL 1: Repair the harbor crane so the supply boat can land and bring the lamp oil for the lighthouse.\n"
    "LEVEL_GOAL 2: Carry the lamp oil up the lighthouse and light the beacon while raiders try to stop you.\n"
    "LEVEL_GOAL 3: Find the lost keeper in the caves and lead him back to the lit lighthouse before dawn.\n")


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "list_only", LIST_ONLY)
        need(rc != 0 and "story_spine_missing" in out and "level_goal_missing" in out,
             "level map whose design note only lists levels not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "no_note", "LEVEL_MAP\n", "Level_Map_war3map.j")
        need(rc != 0 and "story_spine_missing" in out, "level map without design note not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "partial", FULL.replace("LEVEL_GOAL 3:", "Goal 3:"))
        need(rc != 0 and "level 3" in out, "missing LEVEL_GOAL for level 3 not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "full", FULL)
        need(rc == 0, "level map with full player-seat retelling should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "plain", "# Design Note\nA village defence mission.\n")
        need(rc == 0, "map that is not level-based must be skipped: rc=%s\n%s" % (rc, out))
        # Naga-like race test map: a stray "level 2" (ability level) in the script must not make it a level map
        d = os.path.join(td, "naga_like")
        os.makedirs(d)
        p = os.path.join(d, "RaceTest_Naga.j")
        open(p, "w").write("// read the CURRENT ability level (research may raise it, e.g. Ash Silk -> Ash Snare level 2)\nfunction main takes nothing returns nothing\nendfunction\n")
        open(os.path.join(d, "Design_Note.md"), "w").write("# Design Note\nRace test map. Hero level 5 learns the ultimate.\n")
        r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
        need(r.returncode == 0 and "skipped" in r.stdout, "race test map with a stray 'level 2' must pass as not a level map: rc=%s\n%s" % (r.returncode, r.stdout + r.stderr))
        # several distinct level-transition functions are a clear signal
        d = os.path.join(td, "transitions")
        os.makedirs(d)
        p = os.path.join(d, "war3map.j")
        open(p, "w").write("function EnterLevel2 takes nothing returns nothing\nendfunction\nfunction EnterLevel3 takes nothing returns nothing\nendfunction\n")
        r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
        need(r.returncode != 0 and "story_spine_missing" in r.stdout, "map with several level-transition functions and no retelling not reported: rc=%s\n%s" % (r.returncode, r.stdout))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_level_story_spine: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
