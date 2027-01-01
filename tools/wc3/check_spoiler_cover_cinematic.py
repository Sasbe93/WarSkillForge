#!/usr/bin/env python3
"""spoiler_cover_cinematic (issue #130): in generated trigger-test scripts the spoiler minimap cover (question mark +
black backdrop) must be hidden while a cinematic is open and restored afterwards while spoiler protection is active.

CinematicModeExBJ/CinematicModeBJ hide the interface with ShowInterface(false), which does not hide custom frames
parented to ORIGIN_FRAME_GAME_UI, so the cover has to be toggled explicitly.

FAIL when
  - TT_MiniCover can make a cover frame visible while gTTCine is true (no `not gTTCine` in the cover visibility),
  - TT_Counter re-applies the cover (TT_MiniCover(true)) without a `not gTTCine` guard and TT_MiniCover itself does
    not suppress the cover during a cinematic,
  - TT_CineMode does not update the cover after it sets/clears gTTCine (scene start must hide, scene end restore),
  - TT_SceneRecover (ESC skip / budget recovery) does not restore the cover after clearing gTTCine.

Usage: check_spoiler_cover_cinematic.py SCRIPT.j | MAP.w3x      (exit 1 on FAIL)
       check_spoiler_cover_cinematic.py --selftest
"""
import os, re, sys

def _func(j, name):
    m = re.search(r'^function\s+%s\s+takes\b.*?^endfunction' % re.escape(name), j, re.S | re.M)
    return m.group(0) if m else None

def _strip(body):
    # shipped scripts are World-Editor converted: harness globals carry the udg_ prefix
    t = '\n'.join(l.split('//', 1)[0] for l in body.splitlines())
    return re.sub(r'\budg_(gTT\w+)', r'\1', t)

def _cover_respects_cine(mc):
    """True when the visibility written to the cover frames depends on `not gTTCine`."""
    b = _strip(mc)
    # a local/variable computed with `not gTTCine` ...
    guards = set(re.findall(r'\b(\w+)\s*=\s*[^\n]*\bnot\s+gTTCine\b', b))
    for fr in ('gTTMiniBlack', 'gTTMiniQ'):
        calls = re.findall(r'BlzFrameSetVisible\(\s*%s\s*,\s*([^\n]*?)\)\s*$' % fr, b, re.M)
        if not calls:
            return False
        for arg in calls:
            if re.search(r'\bnot\s+gTTCine\b', arg):
                continue
            if any(re.search(r'\b%s\b' % g, arg) for g in guards):
                continue
            return False
    return True

def check(j):
    fails = []
    if 'TT_MiniCover' not in j:
        return fails   # no spoiler cover in this script (e.g. fully visible test maps still contain it; other maps do not)
    mc = _func(j, 'TT_MiniCover')
    if mc is None:
        return fails
    respects = _cover_respects_cine(mc)
    if not respects:
        fails.append('TT_MiniCover sets the cover frames visible without checking gTTCine: the question-mark cover can stay on screen during cinematics')
    ct = _func(j, 'TT_Counter')
    if ct is not None and re.search(r'call\s+TT_MiniCover\(\s*true\s*\)', _strip(ct)):
        b = _strip(ct)
        guarded = re.search(r'if\s+(?:[^\n]*\bnot\s+gTTCine\b|[^\n]*\bgTTCine\b\s*==\s*false)[^\n]*then(?:(?!\bendif\b)[\s\S])*?call\s+TT_MiniCover\(\s*true\s*\)', b)
        if not guarded and not respects:
            fails.append('TT_Counter re-applies the spoiler minimap cover every second without a `not gTTCine` guard')
        elif not guarded:
            fails.append('TT_Counter re-applies the spoiler minimap cover without a `not gTTCine` guard')
    for fn, what in (('TT_CineMode', 'scene start/end'), ('TT_SceneRecover', 'ESC skip / recovery')):
        f = _func(j, fn)
        if f is None:
            fails.append('%s missing: cannot verify the spoiler cover at %s' % (fn, what))
            continue
        b = _strip(f)
        k = b.rfind('TT_MiniCover')
        last_cine = max(b.rfind('set gTTCine = true'), b.rfind('set gTTCine = false'))
        if k < 0:
            fails.append('%s does not update the spoiler minimap cover (%s): it must hide the cover when a scene opens and restore it while spoiler protection is active' % (fn, what))
        elif last_cine > k:
            fails.append('%s updates the spoiler minimap cover before it changes gTTCine (%s)' % (fn, what))
        elif 'gTTSpoiler' not in b[max(0, b.rfind('if', 0, k)):k] and 'gTTSpoiler' not in b:
            fails.append('%s restores the spoiler minimap cover without checking gTTSpoiler' % fn)
    return fails

def _read(path):
    if path.lower().endswith(('.w3x', '.w3m')):
        d = os.path.dirname(os.path.abspath(__file__))
        sys.path[:0] = [d, os.path.join(d, '..', 'lib', 'wc3')]
        from mpqread import MPQ
        return (MPQ(open(path, 'rb').read()).read('war3map.j') or b'').decode('latin1')
    return open(path, encoding='latin1').read()

GOOD = r'''
function TT_MiniCover takes boolean on returns nothing
    local framehandle mm = BlzGetOriginFrame(ORIGIN_FRAME_MINIMAP, 0)
    local boolean cover = on and not gTTCine
    call BlzFrameSetVisible(mm, not cover and not (on and gTTCine))
    call BlzFrameSetVisible(gTTMiniBlack, cover)
    call BlzFrameSetVisible(gTTMiniQ, cover)
endfunction
function TT_SceneRecover takes string why returns nothing
    set gTTCine = false
    if gTTSpoiler then
        call TT_MiniCover(true)
    endif
endfunction
function TT_CineMode takes boolean b, force f returns nothing
    if b then
        set gTTCine = true
    else
        set gTTCine = false
    endif
    if gTTSpoiler then
        call TT_MiniCover(true)
    endif
endfunction
function TT_Counter takes nothing returns nothing
    if gTTSpoiler then
        call MultiboardSuppressDisplay(true)
        if not gTTCine then
            call TT_MiniCover(true)
        endif
    endif
endfunction
'''

def selftest():
    restore = "    if gTTSpoiler then\n        call TT_MiniCover(true)\n    endif\n"
    guard = "        if not gTTCine then\n            call TT_MiniCover(true)\n        endif\n"
    bad_old = GOOD.replace("    local boolean cover = on and not gTTCine\n", "") \
        .replace("not cover and not (on and gTTCine)", "not on").replace("(gTTMiniBlack, cover)", "(gTTMiniBlack, on)") \
        .replace("(gTTMiniQ, cover)", "(gTTMiniQ, on)").replace(restore, "").replace(guard, "        call TT_MiniCover(true)\n")
    bad_counter = GOOD.replace(guard, "        call TT_MiniCover(true)\n")
    bad_recover = GOOD.replace("function TT_SceneRecover takes string why returns nothing\n    set gTTCine = false\n" + restore,
                               "function TT_SceneRecover takes string why returns nothing\n    set gTTCine = false\n")
    i_cm = GOOD.index("function TT_CineMode")
    bad_cine = GOOD[:i_cm] + GOOD[i_cm:].replace(restore, "", 1)
    cases = [("known-good", GOOD, False), ("known-bad: old harness", bad_old, True),
             ("known-bad: counter without guard", bad_counter, True),
             ("known-bad: recover without restore", bad_recover, True),
             ("known-bad: cine mode without toggle", bad_cine, True)]
    ok = True
    for name, src, want_fail in cases:
        f = check(src)
        good = (not f) if not want_fail else (bool(f) and src != GOOD)
        ok &= good
        print(("pass  " if good else "FAIL  ") + name + "  " + repr(f))
    here = os.path.dirname(os.path.abspath(__file__))
    g = open(os.path.join(here, "mission_testmap", "gen_trigger_test.py"), encoding="utf8").read()
    f = check(g)
    ok &= not f
    print(("pass  " if not f else "FAIL  ") + "gen_trigger_test.py harness" + ("" if not f else "  " + repr(f)))
    print("RESULT check_spoiler_cover_cinematic selftest: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1

def main(argv):
    if '--selftest' in argv:
        return selftest()
    if len(argv) != 2:
        print(__doc__); return 2
    fails = check(_read(argv[1]))
    for f in fails:
        print('FAIL spoiler_cover_cinematic: ' + f)
    if not fails:
        print('OK spoiler_cover_cinematic')
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv))
