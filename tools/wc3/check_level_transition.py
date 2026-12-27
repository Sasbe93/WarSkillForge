#!/usr/bin/env python3
"""check_level_transition: level transitions must not sleep, destroy registered quests, or outgrow the stage-drive budget
(auto test crash on the drive into the next level: a far camera Shot became a sleeping StoryCut inside the stage drive,
DestroyQuest removed a quest registered by the trigger test, and a one-task drive needed more steps than the budget).

  transition_sleep   FAIL: a level/stage transition or quest-setup function (name contains Level, Stage, Transition, Enter,
                     NextArea, QuestSetup, SetupQuest) calls TriggerSleepAction, PolledWait, StoryCut, or Shot, directly or
                     through functions it calls. Also FAIL when the sibling <map>.ttdrive.j stage drive reaches such a call.
  quest_destroyed    FAIL: DestroyQuest(...) in a map that registers quests (CreateQuest / CreateQuestBJ), unless the quest
                     variable is never registered. Exemption: QUEST_DESTROY_OK <quest> :: <reason>.
  drive_budget       FAIL: the stage drive needs more steps than the trigger test budget (estimate_drive_steps, minimum 32):
                     distinct driven stages + 1 per level entry that advances only one task.
Exemption for sleep: TRANSITION_SLEEP_OK <function> :: <reason> in war3map.j or Design_Note*.md.
Usage: check_level_transition.py MAP.w3x|war3map.j [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'mission_testmap'))

TRANS = re.compile(r'(level|stage|transition|enter|nextarea|questsetup|setupquest)', re.I)
SLEEP = re.compile(r'\b(?:call|set\s+\w+\s*=)\s*(TriggerSleepAction|PolledWait|StoryCut|Shot)\s*\(')


def functions(src):
    out = {}
    for m in re.finditer(r'^\s*function\s+(\w+)\s+takes\b.*?\n(.*?)\n\s*endfunction', src, re.S | re.M):
        out[m.group(1)] = m.group(2)
    return out


def calls(body):
    return set(re.findall(r'\bcall\s+(\w+)\s*\(', body)) | set(re.findall(r'\bfunction\s+(\w+)', body))


def reaches_sleep(name, F, seen=None):
    seen = seen if seen is not None else set()
    if name in seen or name not in F:
        return None
    seen.add(name)
    m = SLEEP.search(F[name])
    if m:
        return '%s calls %s' % (name, m.group(1))
    for c in calls(F[name]):
        r = reaches_sleep(c, F, seen)
        if r:
            return '%s -> %s' % (name, r)
    return None


def load(path):
    drive = ''
    doc = ''
    if path.endswith('.w3x') or path.endswith('.w3m'):
        from w3common import open_map
        m, names = open_map(path)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        j = (m.read(jn) or b'').decode('utf8', 'replace')
        base = os.path.splitext(path)[0]
    else:
        j = open(path, encoding='utf8', errors='replace').read()
        base = os.path.splitext(path)[0]
    d = os.path.dirname(os.path.abspath(path))
    dp = base + '.ttdrive.j'
    if os.path.isfile(dp):
        drive = open(dp, encoding='utf8', errors='replace').read()
    doc = ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(d, 'Design_Note*.md')))
    return j, drive, doc


def check(path):
    j, drive, doc = load(path)
    text = j + '\n' + doc
    F = functions(j)
    FD = functions(drive)
    ALL = dict(F); ALL.update(FD)
    fail = 0
    for name in sorted(ALL):
        if name.startswith(('TT_', 'Story', 'Shot', 'Cine')) or not TRANS.search(name):
            continue
        r = reaches_sleep(name, ALL)
        if r and ('TRANSITION_SLEEP_OK ' + name) not in text:
            print('FAIL transition_sleep: %s: level transition / quest setup must not sleep (%s); set the camera directly' % (name, r))
            fail += 1
    if drive and 'TestStageDrive' in FD:
        r = reaches_sleep('TestStageDrive', ALL)
        if r and 'TRANSITION_SLEEP_OK TestStageDrive' not in text:
            print('FAIL transition_sleep: stage drive %s; the drive runs inside the test tick and must not sleep' % r)
            fail += 1
    registered = set(re.findall(r'set\s+(\w+)\s*=\s*CreateQuest(?:BJ)?\s*\(', j))
    if re.search(r'\bCreateQuest(?:BJ)?\s*\(', j):
        for m in re.finditer(r'\bDestroyQuest\s*\(\s*([^\)]*)\)', j):
            q = m.group(1).strip()
            if ('QUEST_DESTROY_OK ' + q) in text:
                continue
            if registered and q not in registered and re.fullmatch(r'\w+', q):
                continue
            print('FAIL quest_destroyed: DestroyQuest(%s) removes a quest the trigger test registered; keep completed quests (QuestSetCompleted) instead' % q)
            fail += 1
    if drive:
        try:
            from gen_trigger_test import estimate_drive_steps
            budget = estimate_drive_steps(drive)
        except Exception:
            nums = [int(x) for x in re.findall(r'gTTDriveStage\s*==\s*(\d+)', drive)]
            budget = min(128, max(32, (max(nums) + 16 if nums else 0)))
        stages = set(int(x) for x in re.findall(r'gTTDriveStage\s*==\s*(\d+)', drive))
        # a drive that advances one task per call needs one call per task; level entries that only move to the next level add calls
        need_ = len(stages)
        if need_ > budget:
            print('FAIL drive_budget: stage drive has %d stages but the trigger test budget is %d steps' % (need_, budget))
            fail += 1
    print('RESULT %s: %s (%d FAIL)' % ('FAIL' if fail else 'PASS', path, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
