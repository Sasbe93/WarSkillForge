#!/usr/bin/env python3
"""check_characters.py MAP(.w3x|.j) or DIR -- character bible, personal stake and speaker distribution
(rule GEN-MEMORABLE-CHARACTERS).

Speakers and lines are read from the real map script (StorySay, StorySayType, StoryLine, Say/SayNoWait
including the gLine-index form, TransmissionFromUnitWithNameBJ, TransmissionFromUnitTypeWithNameBJ);
colour codes in names are stripped and system labels (Hint, Quest, Narrator, ...) are ignored.
FAIL: Design_Note lacks '## Characters'; a speaking named character has no bible entry; a bible entry
      lacks a filled Trait / Want (Goal) / Fear-or-flaw (Weakness) / Relationship(s) / speech fingerprint
      (Voice/Speech) / Never says / Tone / Moments / Arc (Change) field (character_bible_incomplete);
      two characters share the identical speech fingerprint (duplicate_speech_fingerprint); the whole
      cast of 3+ shares one Tone; a chapter with named dialogue has no PERSONAL_STAKE line naming a cast
      character, what they personally stand to lose or gain, and a beat where that stake changes
      (personal_stake_missing / personal_stake_invalid); or, with a cast of 4+ and 12+ named lines, the
      top two speakers carry 90% or more of the dialogue (speaker_pair_dominates).
WARN (never instead of a FAIL above): every character of a cast of 3+ has a Quirk; a main character
      (>=3 lines) has < 3 non-functional lines (lines without objective/order words).
Exemptions, only from this map's own Design Note and naming this map's file stem with a concrete
reason of 4+ words: 'PERSONAL_STAKE_OK: <map stem> :: <reason>' and
'SPEAKER_VARIETY_OK: <map stem> :: <reason>' (a deliberate two-hander).
Whether the voices really differ and the stake really lands is judgement: Self-Review Q14
(blind-speaker test). Usage: check_characters.py MAP.w3x|war3map.j|DIR   Exit 1 on FAIL."""
import sys, os, re, glob
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FIELDS = {
    'Trait': ('Trait',),
    'Want': ('Want', 'Goal'),
    'Fear/flaw': ('Fear', 'Flaw', 'Weakness'),
    'Relationship': ('Relationship', 'Relationships'),
    'Voice': ('Voice', 'Speech', 'Speech fingerprint', 'Fingerprint'),
    'Never says': ('Never says', 'Never'),
    'Tone': ('Tone',),
    'Moments': ('Moments',),
    'Arc': ('Arc', 'Change'),
}
MIN_WORDS = {'Trait': 2, 'Tone': 1}
GENERIC = {'voice', 'station ai', 'narrator', 'soldier', 'peasant', 'guard', 'scout', 'messenger',
           'system', 'hint', 'quest', 'tip', 'note', 'warning', 'objective'}
OBJ = re.compile(r"\b(destroy|kill|defend|hold|protect|escort|guard|find|build|clear|take|reach|bring|rescue|free|attack|gather|burn|break|survive|go|move|come|follow|light|north|south|east|west|gate|camp|base|objective|wave|minutes?|seconds?)\b", re.I)
PLACEHOLDER = re.compile(r'<[^>\n]{2,60}>|\b(TODO|TBD|FIXME|lorem|n/?a)\b', re.I)
CHANGE_BEAT = re.compile(r"\b(decid\w*|choos\w*|choice|refus\w*|los\w*|gain\w*|betray\w*|trust\w*|distrust\w*|forgiv\w*|grudge|debt|disagree\w*|argument|conflict|sacrific\w*|abandon\w*|protect\w*|sav\w*|fail\w*|break\w*|promis\w*|secret|reveal\w*|chang\w*|leav\w*|stay\w*|return\w*|accept\w*|reject\w*|confront\w*|admit\w*|owe\w*|pay\w*|risk\w*)\b", re.I)
DIALOGUE = {
    'StorySay': (1, 2), 'StoryLine': (1, 2), 'Say': (1, 2), 'SayNoWait': (1, 2),
    'StorySayType': (2, 3),
    'TransmissionFromUnitWithNameBJ': (2, 4),
    'TransmissionFromUnitTypeWithNameBJ': (3, 6),
}


def strip_codes(s):
    s = re.sub(r'\|c[0-9a-fA-F]{8}', '', s)
    return s.replace('|r', '').replace('|n', ' ').strip().strip(':')


def split_args(s):
    out, depth, quoted, cur, i = [], 0, False, '', 0
    while i < len(s):
        ch = s[i]
        if quoted:
            cur += ch
            if ch == '\\' and i + 1 < len(s):
                cur += s[i + 1]; i += 1
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True; cur += ch
        elif ch in '([':
            depth += 1; cur += ch
        elif ch in ')]':
            depth -= 1; cur += ch
        elif ch == ',' and depth == 0:
            out.append(cur.strip()); cur = ''
        else:
            cur += ch
        i += 1
    if cur.strip():
        out.append(cur.strip())
    return out


def literal(arg):
    arg = arg.strip()
    if len(arg) >= 2 and arg[0] == '"' and arg[-1] == '"':
        return strip_codes(arg[1:-1].replace('\\"', '"').replace('\\\\', '\\'))
    return None


def dialogue_lines(src):
    """{speaker name: [line texts]} from literal dialogue calls in a JASS script."""
    gline = {int(k): strip_codes(v) for k, v in
             re.findall(r'set\s+gLine\[(\d+)\]\s*=\s*"((?:[^"\\]|\\.)*)"', src)}
    lines = {}
    for m in re.finditer(r'\bcall\s+(\w+)\s*\(', src):
        fn = m.group(1)
        if fn not in DIALOGUE:
            continue
        i, depth, quoted = m.end(), 1, False
        while i < len(src) and depth:
            ch = src[i]
            if quoted:
                if ch == '\\':
                    i += 1
                elif ch == '"':
                    quoted = False
            elif ch == '"':
                quoted = True
            elif ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            i += 1
        args = split_args(src[m.end():i - 1])
        name_i, text_i = DIALOGUE[fn]
        if len(args) <= name_i:
            continue
        name = literal(args[name_i])
        if not name:
            continue
        text = literal(args[text_i]) if len(args) > text_i else None
        if text is None and len(args) > text_i and re.fullmatch(r'\d+', args[text_i].strip()):
            text = gline.get(int(args[text_i]), '')
        lines.setdefault(name, []).append(text or '')
    return lines


def read_script(arg, stem):
    if arg.endswith(('.w3x', '.w3m')):
        from w3common import open_map
        m, names = open_map(arg)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        if jn in names:
            return (m.read(jn) or b'').decode('utf8', 'replace')
        sibling = os.path.join(os.path.dirname(arg), stem + '.j')
        return open(sibling, errors='ignore').read() if os.path.exists(sibling) else ''
    if arg.endswith('.j'):
        return open(arg, errors='ignore').read()
    return None


def field_value(block, labels):
    for label in labels:
        m = re.search(r'(?im)^[ \t]*(?:[-*][ \t]*)?\*{0,2}' + re.escape(label) +
                      r'\*{0,2}[ \t]*:[ \t]*\*{0,2}[ \t]*(.*)$', block)
        if m:
            return m.group(1).strip().strip('*').strip()
    return None


def filled(value, min_words):
    if value is None or PLACEHOLDER.search(value):
        return False
    if value.strip().lower() in ('', '-', 'none', '—'):
        return False
    return len(re.findall(r"[\w'-]+", value)) >= min_words


def exemption(body, key, stem):
    """True only for '<key>: <this map stem> :: <reason of 4+ words>' in this map's note."""
    norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
    for label, reason in re.findall(r'(?im)^[ \t]*' + key + r'[ \t]*:[ \t]*([^:\n]+?)::[ \t]*(.+)$', body):
        if norm(label) == norm(stem) and len(reason.split()) >= 4 and not PLACEHOLDER.search(reason):
            return True
    return False


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    arg = os.path.abspath(argv[0])
    is_dir = os.path.isdir(arg)
    D = arg if is_dir else os.path.dirname(arg)
    stem = '' if is_dir else os.path.splitext(os.path.basename(arg))[0]
    notes = sorted(n for n in glob.glob(os.path.join(D, 'Design_Note*.md')) if '.bak' not in n)
    pick = [n for n in notes if stem and n.endswith('_' + stem + '.md')] or \
           [n for n in notes if os.path.basename(n) == 'Design_Note.md'] or notes
    note = pick[0] if pick else None

    fails, warns = [], []
    try:
        src = read_script(arg, stem)
    except Exception as exc:
        print(f'FAIL check_characters: cannot read map script ({exc})')
        print('RESULT FAIL check_characters (0 speakers)')
        return 1
    if src is not None:
        lines = dialogue_lines(src)
    else:
        lines = {}
        for f in glob.glob(os.path.join(D, '**', '*.md'), recursive=True) + glob.glob(os.path.join(D, 'src', '*.py')):
            if 'SECRET' in f or 'Design_Note' in f:
                continue
            for name, t in re.findall(r'\*\*([A-Z][\w\' .-]{1,40}):\*\*\s*(.+)', open(f, errors='ignore').read()):
                lines.setdefault(strip_codes(name), []).append(t)
    lines = {n: v for n, v in lines.items()
             if n.lower() not in GENERIC and not n.lower().startswith('the voice')}
    speakers = list(lines)

    ents, body = {}, ''
    if not note:
        fails.append('no Design_Note found')
    else:
        body = open(note, errors='ignore').read()
        m = re.search(r'^##\s+Characters\b(.*?)(?=^##\s|\Z)', body, re.M | re.S)
        if not m:
            fails.append(f"{os.path.basename(note)}: no '## Characters' section")
        else:
            sec = m.group(1)
            for b in re.split(r'^(?:###\s+|-\s+\*\*)', sec, flags=re.M)[1:]:
                nm = re.split(r'\*\*|\n|\(|:|—| - ', b, 1)[0].strip()
                if nm and not nm.startswith('<'):
                    ents[nm] = b
            tons, ticks, fingerprints = set(), 0, {}
            for nm, b in ents.items():
                miss = [canon for canon, labels in FIELDS.items()
                        if not filled(field_value(b, labels), MIN_WORDS.get(canon, 3))]
                if miss:
                    fails.append(f'character_bible_incomplete: Character {nm}: missing or thin {miss} '
                                 f'(want, fear/flaw, relationship, speech fingerprint, never-says and arc '
                                 f'make a character distinguishable; see GEN-MEMORABLE-CHARACTERS)')
                voice = field_value(b, FIELDS['Voice'])
                if voice and filled(voice, 3):
                    key = re.sub(r'\W+', ' ', voice.lower()).strip()
                    if key in fingerprints:
                        fails.append(f'duplicate_speech_fingerprint: {fingerprints[key]} and {nm} share the '
                                     f'identical speech fingerprint "{voice}"; cover the names and their '
                                     f'lines are interchangeable')
                    fingerprints[key] = nm
                tk = field_value(b, ('Quirk', 'Tick'))
                if tk and tk.strip().lower() not in ('', '-', 'none', '—'):
                    ticks += 1
                tone = field_value(b, FIELDS['Tone'])
                if tone:
                    tons.add(tone.strip().lower())
            for sp in speakers:
                first = sp.split()[0].lower()
                if not any(first in [w.lower() for w in re.findall(r"[\w'-]+", e)] or sp.lower() in e.lower()
                           for e in ents):
                    fails.append(f"speaking character {sp!r} has no Characters entry "
                                 f"(character_bible_missing: every recurring speaker needs a bible entry)")
            if len(ents) >= 3 and ticks >= len(ents):
                warns.append(f'every character ({ticks}) has a Quirk; tics are optional, let some stand out by personality (character_profile)')
            if len(ents) >= 3 and len(tons) <= 1:
                fails.append(f'cast shares a single Tone {tons} (mix serious/funny/cynical...)')

    if speakers and note:
        stake = re.search(r'(?im)^[ \t]*PERSONAL_STAKE[ \t]*:[ \t]*(.+)$', body)
        if stake:
            parts = [p.strip() for p in stake.group(1).split('::')]
            who = parts[0].split()[0].lower() if parts and parts[0].split() else ''
            known = {w.lower() for e in ents for w in re.findall(r"[\w'-]+", e)} | \
                    {s.split()[0].lower() for s in speakers}
            if len(parts) < 3 or who not in known or len(parts[1].split()) < 5 or \
                    len(parts[2].split()) < 5 or not CHANGE_BEAT.search(parts[2]):
                fails.append('personal_stake_invalid: PERSONAL_STAKE must be '
                             '"PERSONAL_STAKE: <cast character> :: <what they personally stand to lose or '
                             'gain, beyond the military objective> :: <beat where that stake changes: a '
                             'decision, loss or disagreement>"')
        elif not exemption(body, 'PERSONAL_STAKE_OK', stem):
            fails.append('personal_stake_missing: chapter with named dialogue states no PERSONAL_STAKE '
                         '(a named character personally stands to lose or gain something beyond the '
                         'objective, and a dialogue beat shows that stake changing); exemption only as '
                         f'"PERSONAL_STAKE_OK: {stem} :: <concrete reason>" in this map\'s Design Note')

    total = sum(len(v) for v in lines.values())
    if len(ents) >= 4 and total >= 12:
        top = Counter({n: len(v) for n, v in lines.items()}).most_common(2)
        share = sum(c for _, c in top) / total
        if share >= 0.90 and not exemption(body, 'SPEAKER_VARIETY_OK', stem):
            fails.append(f'speaker_pair_dominates: {" and ".join(n for n, _ in top)} carry '
                         f'{sum(c for _, c in top)}/{total} named lines although the cast has {len(ents)} '
                         f'characters; give secondary characters the lines where they have something at '
                         f'stake, or declare "SPEAKER_VARIETY_OK: {stem} :: <concrete reason>" for a '
                         f'deliberate two-hander')

    for sp in speakers:
        L = lines[sp]
        if len(L) >= 3:
            nf = [l for l in L if l and not OBJ.search(l)]
            if len(nf) < 3:
                warns.append(f'{sp}: only {len(nf)}/{len(L)} non-functional lines')
    for f in fails: print('FAIL', f)
    for w in warns: print('WARN', w)  # a WARN never replaces a FAIL
    print('RESULT', 'FAIL' if fails else ('WARN' if warns else 'PASS'), f'check_characters ({len(speakers)} speakers)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
