#!/usr/bin/env python3
"""check_quest_status_label: completed and failed quest rows must show the engine status label cleanly beneath the title
(playtest: the localized completed label overlapped the quest title and its final letter wrapped underneath; the script
completed quests without ForceQuestDialogUpdate).

  quest_dialog_not_refreshed  WARN: the script marks quests completed or failed (QuestSetCompleted / QuestSetFailed, or the
                              shared helpers SQ_Done / SQ_Fail) but never calls ForceQuestDialogUpdate.
  quest_title_trailing_break  WARN: a QuestSetTitle string ends with a line break or spaces, which pushes the status label.
Static check only: the actual dialog, including localized labels, still needs an in-game look.
Usage: check_quest_status_label.py MAP.w3x|war3map.j [...]   Exit 0 (warnings only)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def script(path):
    if path.endswith(('.w3x', '.w3m')):
        from w3common import open_map
        m, names = open_map(path)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        return (m.read(jn) or b'').decode('utf8', 'replace')
    return open(path, encoding='utf8', errors='replace').read()


def check(path):
    j = script(path)
    warn = 0
    marks = len(re.findall(r'\b(?:QuestSetCompleted|QuestSetFailed|SQ_Done|SQ_Fail)\s*\(', j))
    if marks and not re.search(r'\bForceQuestDialogUpdate\s*\(', j):
        print('WARN quest_dialog_not_refreshed: %d quest completion/failure call(s) but no ForceQuestDialogUpdate; refresh the quest dialog after changing quest state' % marks)
        warn += 1
    for m in re.finditer(r'\bQuestSetTitle\s*\(\s*[^,]+,\s*"((?:\\.|[^"\\])*)"', j):
        t = m.group(1)
        if re.search(r'(\\n|\s)$', t):
            print('WARN quest_title_trailing_break: quest title %r ends with a line break or spaces' % t)
            warn += 1
    print('RESULT PASS: %s (%d WARN)' % (path, warn))
    return 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
