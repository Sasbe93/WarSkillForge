#!/usr/bin/env python3
"""Regression selftest: check_characters.py enforces the character bible (want, fear/flaw, relationship,
speech fingerprint incl. never-says, arc), a per-chapter personal stake with a changing beat, distinct
speech fingerprints and a speaker distribution that is not carried by one pair while a larger cast exists.

Run from the repository root:
  python3 tools/wc3/selftest_characters.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "lib", "wc3"))
from mpq import write_mpq  # noqa: E402

CHECK = os.path.join(HERE, "check_characters.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def bible(name, trait, goal, weakness, voice, tone, moments, relationship, never, arc):
    return (f"### {name}\n- Trait: {trait}\n- Goal: {goal}\n- Weakness: {weakness}\n- Voice: {voice}\n"
            f"- Tone: {tone}\n- Moments: {moments}\n- Relationship: {relationship}\n"
            f"- Never says: {never}\n- Arc: {arc}\n")


CAST = [
    bible("Mira", "blunt warden who counts exits", "keep her brother's ferry running through winter",
          "fears owing anyone a debt she cannot repay", "short clipped orders, river words, no softening",
          "serious", "refuses the toll money at the ford", "protective of Bram, distrusts Sella's bargains",
          "never begs or explains herself twice", "learns to accept help and trust Bram with the ferry"),
    bible("Bram", "cheerful ferryman who jokes when afraid", "earn enough to buy back the family boathouse",
          "cannot refuse a wager even when the odds are bad", "long rambling sentences full of weather sayings",
          "warm", "bets his coat on the river ice holding", "teases Mira, owes Odo money from last spring",
          "never admits he is frightened out loud", "stops gambling with other people's safety"),
    bible("Sella", "precise toll keeper who records every coin", "prove the toll road can pay for its own bridge",
          "would rather be right than forgiven by anyone", "formal ledger language, exact sums, dry corrections",
          "cynical", "closes the toll book in Mira's face", "respects Odo, clashes with Mira over every toll",
          "never rounds a number or uses a nickname", "chooses the village over her perfect ledger"),
    bible("Odo", "quiet miller who listens before speaking", "keep the mill wheel turning for the harvest",
          "avoids conflict until silence itself causes harm", "few words, mill and grain metaphors, long pauses",
          "calm", "finally speaks against the toll at the mill", "old friend of Sella, lends Bram money quietly",
          "never raises his voice or gives an order", "learns that silence is also a decision"),
]
STAKE = ("PERSONAL_STAKE: Mira :: if the ferry stops she loses her brother's boat and the family's winter income "
         ":: at the ford she decides to trust Bram with the crossing and loses the toll money she needed\n")
NOTE = "# Design Note\n## Characters\n" + "\n".join(CAST) + "\n" + STAKE


def script(pairs):
    lines = ["function main takes nothing returns nothing"]
    for i, (name, text) in enumerate(pairs):
        lines.append(f'    call StorySay(gUnit{i % 4}, "{name}", "{text}", null, 3.0)')
    lines.append("endfunction")
    return ("\n".join(lines) + "\n").encode()


def distributed():
    names = ["Mira", "Bram", "Sella", "Odo"]
    texts = ["The river remembers every debt.", "Weather like this makes liars of us all.",
             "That sum does not balance, friend.", "Grain waits for no one's permission."]
    return [(names[i % 4], texts[i % 4]) for i in range(12)]


def run(td, name, pairs, note, extra_note=None, raw_script=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": raw_script if raw_script is not None else script(pairs), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note_Mission.md"), "w").write(note)
    if extra_note is not None:
        open(os.path.join(d, "Design_Note_Other.md"), "w").write(extra_note)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def fails(out):
    return [ln for ln in out.splitlines() if ln.startswith("FAIL ")]


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "good", distributed(), NOTE)
        need(rc == 0 and not fails(out), "complete bible, stake and distributed speakers should pass: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "no_relationship", distributed(), NOTE.replace("- Relationship: teases Mira, owes Odo money from last spring\n", ""))
        need(rc != 0 and len(fails(out)) == 1 and "Bram" in out and "Relationship" in out,
             "bible without Relationship not reported exactly once: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "no_never", distributed(), NOTE.replace("- Never says: never begs or explains herself twice\n", ""))
        need(rc != 0 and "Mira" in out and "Never" in out, "bible without never-says not reported: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "no_arc", distributed(), NOTE.replace("- Arc: learns to accept help and trust Bram with the ferry\n", ""))
        need(rc != 0 and "Mira" in out and "Arc" in out, "bible without arc/change not reported: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "placeholder_voice", distributed(),
                      NOTE.replace("short clipped orders, river words, no softening", "<speech fingerprint>"))
        need(rc != 0 and "Mira" in out and "Voice" in out, "placeholder speech fingerprint not reported: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "duplicate_voice", distributed(),
                      NOTE.replace("long rambling sentences full of weather sayings",
                                   "short clipped orders, river words, no softening"))
        need(rc != 0 and "duplicate_speech_fingerprint" in out,
             "identical speech fingerprints not reported: rc=%s\n%s" % (rc, out))

        raw = script(distributed()) + (
            b'function Extra takes nothing returns nothing\n'
            b'    call TransmissionFromUnitWithNameBJ(GetPlayersAll(), gUnit0, "|cffffcc00Rook|r", null, '
            b'"The road is mine now, travellers.", bj_TIMETYPE_SET, 3.0, true)\nendfunction\n')
        rc, out = run(td, "unknown_speaker", [], NOTE, raw_script=raw)
        need(rc != 0 and "Rook" in out and "no Characters entry" in out,
             "speaking character without bible entry (transmission, colour code) not reported: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "no_stake", distributed(), NOTE.replace(STAKE, ""))
        need(rc != 0 and "personal_stake_missing" in out, "chapter without personal stake not reported: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "stake_unknown", distributed(), NOTE.replace("PERSONAL_STAKE: Mira", "PERSONAL_STAKE: Rook"))
        need(rc != 0 and "personal_stake_invalid" in out, "stake for a non-cast character not reported: rc=%s\n%s" % (rc, out))

        thin = NOTE.replace(STAKE, "PERSONAL_STAKE: Mira :: the ferry :: she talks about it\n")
        rc, out = run(td, "stake_thin", distributed(), thin)
        need(rc != 0 and "personal_stake_invalid" in out, "thin stake without a changing beat not reported: rc=%s\n%s" % (rc, out))

        exempt = NOTE.replace(STAKE, "PERSONAL_STAKE_OK: Mission :: a silent scouting chapter without named characters speaking\n")
        rc, out = run(td, "stake_exempt", distributed(), exempt)
        need(rc == 0 and not fails(out), "reasoned personal-stake exemption should pass: rc=%s\n%s" % (rc, out))

        thin_exempt = NOTE.replace(STAKE, "PERSONAL_STAKE_OK: Mission :: by design\n")
        rc, out = run(td, "stake_exempt_thin", distributed(), thin_exempt)
        need(rc != 0 and "personal_stake" in out, "thin personal-stake exemption must not pass: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "stake_exempt_other_map", distributed(), NOTE.replace(STAKE, ""),
                      extra_note="# Design Note\nPERSONAL_STAKE_OK: Other :: a silent scouting chapter without named characters\n")
        need(rc != 0 and "personal_stake_missing" in out,
             "exemption in another map's design note must not silence the check: rc=%s\n%s" % (rc, out))

        pair = [("Mira" if i % 2 == 0 else "Bram", "The river remembers every debt.") for i in range(12)]
        rc, out = run(td, "pair_dominates", pair, NOTE)
        need(rc != 0 and "speaker_pair_dominates" in out,
             "same speaker pair carrying every line of a four-character cast not reported: rc=%s\n%s" % (rc, out))

        mostly_pair = pair[:10] + [("Sella", "That sum does not balance, friend."), ("Odo", "Grain waits for no one.")]
        rc, out = run(td, "pair_83pct", mostly_pair, NOTE)
        need(rc == 0 and not fails(out), "top pair at 10/12 lines should pass: rc=%s\n%s" % (rc, out))

        nearly_pair = pair[:11] + [("Sella", "That sum does not balance, friend.")]
        rc, out = run(td, "pair_92pct", nearly_pair, NOTE)
        need(rc != 0 and "speaker_pair_dominates" in out, "top pair at 11/12 lines should fail: rc=%s\n%s" % (rc, out))

        three_cast = "# Design Note\n## Characters\n" + "\n".join(CAST[:3]) + "\n" + STAKE
        rc, out = run(td, "small_cast", pair, three_cast)
        need(rc == 0 and not fails(out), "two speakers in a three-character cast should pass: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "few_lines", pair[:11], NOTE)
        need(rc == 0 and not fails(out), "eleven lines are below the distribution threshold: rc=%s\n%s" % (rc, out))

        variety_ok = NOTE + "SPEAKER_VARIETY_OK: Mission :: a two-hander ferry crossing where the others are absent by design\n"
        rc, out = run(td, "variety_exempt", pair, variety_ok)
        need(rc == 0 and not fails(out), "reasoned speaker-variety exemption should pass: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "variety_exempt_thin", pair, NOTE + "SPEAKER_VARIETY_OK: Mission :: by design\n")
        need(rc != 0 and "speaker_pair_dominates" in out, "thin speaker-variety exemption must not pass: rc=%s\n%s" % (rc, out))

        system = distributed() + [("Hint", "The ford is north."), ("Quest", "Hold the ford."), ("Narrator", "Winter came early.")]
        rc, out = run(td, "system_speakers", system, NOTE)
        need(rc == 0 and not fails(out), "system/narrator labels must not need bible entries: rc=%s\n%s" % (rc, out))

        say_lines = [b"function main takes nothing returns nothing"]
        for i in range(12):
            say_lines.append(b'    set gLine[%d] = "The river remembers every debt."' % i)
            say_lines.append(b'    call Say(gUnit0, "%s", %d)' % (b"Mira" if i % 2 == 0 else b"Bram", i))
        say_lines.append(b"endfunction")
        rc, out = run(td, "say_index_pair", [], NOTE, raw_script=b"\n".join(say_lines) + b"\n")
        need(rc != 0 and "speaker_pair_dominates" in out,
             "Say/gLine dialogue must count for speaker distribution: rc=%s\n%s" % (rc, out))

        rc, out = run(td, "no_dialogue", [], NOTE.replace(STAKE, ""))
        need(rc == 0 and not fails(out), "a map without named dialogue needs no personal stake: rc=%s\n%s" % (rc, out))

        alias = (NOTE.replace("- Goal:", "- Want:").replace("- Weakness:", "- Fear:")
                 .replace("- Voice:", "- Speech:").replace("- Relationship:", "- Relationships:")
                 .replace("- Arc:", "- Change:"))
        rc, out = run(td, "aliases", distributed(), alias)
        need(rc == 0 and not fails(out), "Want/Fear/Speech/Relationships/Change aliases should pass: rc=%s\n%s" % (rc, out))

    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_characters: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
