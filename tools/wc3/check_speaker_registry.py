#!/usr/bin/env python3
"""check_speaker_registry: every speaking character needs a registry entry tying the dialogue name to the placed unit,
post-scene fate and mission purpose; a named non-hero must carry the character name or title as unam (playtest:
speaking characters were generic stock units with no identity).

Speakers are the name arguments of TransmissionFromUnit*WithNameBJ calls in war3map.j (system labels Hint/Quest/Tip are ignored).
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

SPEAK = re.compile(r'TransmissionFromUnit\w*WithNameBJ\s*\([^,]+,[^,]+,[^,]+,\s*"([^"]+)"')
SYSTEM = re.compile(r'^(hint|quest|tip|note|warning|objective)\b', re.I)


def check(path):
    m, names = open_map(path)
    j = m.read('war3map.j').decode('utf8', 'replace') if 'war3map.j' in names else ''
    speakers = sorted({s.strip().rstrip(':') for s in SPEAK.findall(j) if not SYSTEM.match(s.strip())})
    d = os.path.dirname(os.path.abspath(path))
    doc = '\n'.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(d, 'Design_Note*.md')))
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
