#!/usr/bin/env python3
"""check_speaker_registry: every speaking character needs a registry entry tying the dialogue name to the placed unit,
post-scene fate and mission purpose; a named non-hero must carry the character name or title as unam (playtest:
speaking characters were generic stock units with no identity).

Speakers are the literal name arguments of every dialogue call in war3map.j (StorySay, StorySayType,
StoryLine, Say/SayNoWait, TransmissionFromUnitWithNameBJ, TransmissionFromUnitTypeWithNameBJ, parsed by
check_characters.dialogue_lines with the real signatures; colour codes are stripped and system labels
Hint/Quest/Narrator are ignored). The registry line must sit in this map's own Design Note.
  speaker_registry_missing  WARN: a speaker has no 'SPEAKER: <name> | unit <id> | fate <...> | purpose <...>' line in the Design Note.
  speaker_registry_incomplete WARN: a SPEAKER line lacks unit, fate or purpose.
  speaker_name_not_on_unit  FAIL: the registry's custom (non-hero) unit for a speaker does not carry the speaker name or a
                            title word of it in its unam.
Usage: check_speaker_registry.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map
from check_start_food import objs
from check_characters import dialogue_lines, GENERIC

SYSTEM = re.compile(r'^(hint|quest|tip|note|warning|objective|narrator)\b', re.I)


def check(path):
    m, names = open_map(path)
    j = m.read('war3map.j').decode('utf8', 'replace') if 'war3map.j' in names else ''
    speakers = sorted({s for s in dialogue_lines(j)
                       if s.lower() not in GENERIC and not SYSTEM.match(s)})
    d = os.path.dirname(os.path.abspath(path))
    stem = os.path.splitext(os.path.basename(path))[0]
    notes = sorted(n for n in glob.glob(os.path.join(d, 'Design_Note*.md')) if '.bak' not in n)
    pick = [n for n in notes if n.endswith('_' + stem + '.md')] or \
           [n for n in notes if os.path.basename(n) == 'Design_Note.md'] or notes
    doc = open(pick[0], encoding='utf8', errors='replace').read() if pick else ''
    reg = {}
    for ln in re.findall(r'SPEAKER\s*:\s*(.+)', doc):
        parts = [p.strip() for p in ln.split('|')]
        reg[parts[0].lower()] = parts
    U = objs(m.read('war3map.w3u')) if 'war3map.w3u' in names else {}
    fail = warn = 0
    for s in speakers:
        parts = reg.get(s.lower())
        if not parts:
            print('WARN speaker_registry_missing: speaker "%s" has no SPEAKER registry line (name | unit | fate | purpose)' % s)
            warn += 1
            continue
        txt = ' '.join(parts[1:]).lower()
        if not all(k in txt for k in ('unit', 'fate', 'purpose')):
            print('WARN speaker_registry_incomplete: SPEAKER line for "%s" lacks unit, fate or purpose' % s)
            warn += 1
        um = re.search(r'unit\s+(\w{4})', txt)
        if um and um.group(1) in U:
            base, mods = U[um.group(1)]
            if base[:1].isupper() and um.group(1)[:1].isupper():
                continue  # heroes are covered by the hero identity check
            unam = str(mods.get('unam', '')).lower()
            words = [w for w in re.findall(r'\w+', s.lower()) if len(w) > 2]
            if not any(w in unam for w in words):
                print('FAIL speaker_name_not_on_unit: speaker "%s" is unit %s whose unam "%s" does not carry the character name or title' % (s, um.group(1), mods.get('unam', '')))
                fail += 1
    print('RESULT %s: %s (%d speaker(s), %d FAIL, %d WARN)' % ('FAIL' if fail else 'PASS', path, len(speakers), fail, warn))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
