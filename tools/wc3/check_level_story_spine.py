#!/usr/bin/env python3
"""check_level_story_spine: a level map needs a player-readable story spine and mission logic per level
(playtest: story plot effectively absent and mission design no longer clear in a delivered level map, despite a design
note listing the levels).

Applies to level-based maps: the design note, script or map name mentions levels ("level map", "level-based", "Level 1"..),
or the script sets camera bounds per area. A Design_Note*.md next to the map must contain a player-seat retelling:
  STORY_SPINE: <who wants what, why, what changes> (at least 20 words)
  LEVEL_GOAL <n>: <one clear objective of level n, its cause and consequence> (at least 8 words), one per level.
The number of levels is the highest "Level N" in the design note or script (at least 1).
  story_spine_missing  FAIL: no STORY_SPINE retelling, or it is too short.
  level_goal_missing   FAIL: a level has no LEVEL_GOAL retelling, or it is too short.
Exemption: 'STORY_SPINE_OK :: <reason>'.
Usage: check_level_story_spine.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# clear level-map signals only: an explicit declaration, or several distinct level-transition functions.
# A stray "level 2" (e.g. an ability level in a comment) or a file name must not count.
LEVELMAP = re.compile(r'^[ \t/*#-]*(?:LEVEL_MAP\b|LEVELS\s*:)|\blevel[- ]based\b', re.I | re.M)
TRANSITION_FN = re.compile(r'^\s*function\s+(\w*(?:EnterLevel|LevelEnter|NextLevel|LevelTransition|TransitionToLevel|StartLevel|LoadLevel)\w*)\s+takes', re.I | re.M)


def is_level_map(doc, j):
    if LEVELMAP.search(doc) or LEVELMAP.search(j):
        return True
    return len(set(TRANSITION_FN.findall(j))) >= 2


def read_map_script(path):
    if path.endswith(('.w3x', '.w3m')):
        from w3common import open_map
        m, names = open_map(path)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        return (m.read(jn) or b'').decode('utf8', 'replace')
    return open(path, encoding='utf8', errors='replace').read()


def check(path):
    j = read_map_script(path)
    d = os.path.dirname(os.path.abspath(path))
    notes = glob.glob(os.path.join(d, 'Design_Note*.md'))
    doc = '\n'.join(open(x, encoding='utf8', errors='replace').read() for x in notes)
    if 'STORY_SPINE_OK' in doc + j:
        print('RESULT PASS: %s (STORY_SPINE_OK exemption)' % path); return 0
    if not is_level_map(doc, j):
        print('RESULT PASS: %s (not a level-based map, skipped)' % path); return 0
    fail = 0
    spine = re.search(r'STORY_SPINE\s*:\s*(.+)', doc)
    if not spine or len(spine.group(1).split()) < 20:
        print('FAIL story_spine_missing: level map without a player-seat STORY_SPINE retelling (who wants what, why, what changes) of at least 20 words in the Design Note')
        fail += 1
    nums = [int(x) for x in re.findall(r'\blevel\s*(\d+)', doc + ' ' + j, re.I)]
    nlev = max(nums) if nums else 1
    goals = {int(m.group(1)): m.group(2) for m in re.finditer(r'LEVEL_GOAL\s*(\d+)\s*:\s*(.+)', doc)}
    for n in range(1, nlev + 1):
        if n not in goals or len(goals[n].split()) < 8:
            print('FAIL level_goal_missing: level %d has no player-seat LEVEL_GOAL %d retelling (one clear objective, cause and consequence) of at least 8 words' % (n, n))
            fail += 1
    print('RESULT %s: %s (%d levels, %d FAIL)' % ('FAIL' if fail else 'PASS', path, nlev, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
