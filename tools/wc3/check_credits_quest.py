#!/usr/bin/env python3
"""check_credits_quest: credits and help quest entries contain only credits, controls, commands and useful help
(playtest: a credits/help quest repeated what the map is about and restated the main objective).

Finds quests created in war3map.j whose QuestSetTitle is a credits/help entry (Credits, Help, Info, About).
  credits_repeat_objective  WARN: the entry's description (QuestSetDescription) repeats the mission premise or an objective:
                            it shares a long phrase (6+ consecutive words) with a required quest's title or description, or
                            contains objective wording such as 'your goal', 'objective', 'you must', 'your task', 'mission:'.
  credits_repeat_premise    WARN: the description starts with a premise sentence ('In this map', 'This map is about',
                            'The story', 'You play').
Objective summaries belong in the required quest or a clearly named How to Play entry.
Usage: check_credits_quest.py MAP.w3x|war3map.j [...]   Exit 0 (warnings only)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

INFO_TITLE = re.compile(r'\b(credits?|help|info|about)\b', re.I)
OBJECTIVE = re.compile(r'\b(your goal|objective|you must|your task|mission:|goal:)\b', re.I)
PREMISE = re.compile(r'^\s*(in this map|this map is about|the story|you play|in this mission|this mission)\b', re.I)


def script(path):
    if path.endswith(('.w3x', '.w3m')):
        from w3common import open_map
        m, names = open_map(path)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        return (m.read(jn) or b'').decode('utf8', 'replace')
    return open(path, encoding='utf8', errors='replace').read()


def clean(s):
    s = s.replace('\\n', ' ').replace('|n', ' ')
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', s)


def words(s):
    return re.findall(r"[\w']+", clean(s).lower())


def grams(ws, n=6):
    return {' '.join(ws[i:i + n]) for i in range(len(ws) - n + 1)}


def check(path):
    j = script(path)
    titles, descs = {}, {}
    for m in re.finditer(r'\bQuestSetTitle\s*\(\s*(\w+)\s*,\s*"((?:\\.|[^"\\])*)"', j):
        titles[m.group(1)] = m.group(2)
    for m in re.finditer(r'\bQuestSetDescription\s*\(\s*(\w+)\s*,\s*"((?:\\.|[^"\\])*)"', j):
        descs[m.group(1)] = m.group(2)
    required = set(re.findall(r'\bQuestSetRequired\s*\(\s*(\w+)\s*,\s*true\s*\)', j))
    info = [q for q, t in titles.items() if INFO_TITLE.search(clean(t)) and q not in required]
    ref = set()
    for q in required:
        ref |= grams(words(titles.get(q, ''))) | grams(words(descs.get(q, '')))
    warn = 0
    for q in info:
        d = clean(descs.get(q, ''))
        shared = grams(words(d)) & ref
        if shared or OBJECTIVE.search(d):
            why = ('repeats "%s" from a required quest' % sorted(shared)[0]) if shared else ('objective wording "%s"' % OBJECTIVE.search(d).group(1))
            print('WARN credits_repeat_objective: credits/help quest %s (%s) %s; credits/help should only contain credits, controls, commands and help' % (q, clean(titles[q]), why))
            warn += 1
        if PREMISE.search(d):
            print('WARN credits_repeat_premise: credits/help quest %s (%s) starts with a premise sentence "%s"' % (q, clean(titles[q]), PREMISE.search(d).group(1)))
            warn += 1
    print('RESULT PASS: %s (%d credits/help quest(s), %d WARN)' % (path, len(info), warn))
    return 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
