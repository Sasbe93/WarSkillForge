#!/usr/bin/env python3
"""Regression selftest: check_campaign_motifs_lore.py warns when a campaign design note does not record the motifs
considered, or places the campaign in the Warcraft universe without a lore consistency line.

Run from the repository root:
  python3 tools/wc3/selftest_campaign_motifs_lore.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_campaign_motifs_lore.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, note):
    d = os.path.join(td, name)
    os.makedirs(d)
    open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "bare", "# Campaign Design Note\nA campaign about bells and towers.\n")
        need("motifs_not_recorded" in out, "campaign note without MOTIFS_CONSIDERED not warned: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "lore", "# Campaign Design Note\nA normal campaign set in the Warcraft universe, in Lordaeron.\nMOTIFS_CONSIDERED: bells, plague, exile, harvest\n")
        need("lore_not_recorded" in out, "Warcraft-universe campaign without LORE_CONSISTENCY not warned: rc=%s\n%s" % (rc, out))
        need("motifs_not_recorded" not in out, "recorded motifs wrongly warned:\n" + out)
        rc, out = run(td, "good", "# Campaign Design Note\nA normal campaign set in the Warcraft universe.\nMOTIFS_CONSIDERED: bells, plague, exile\nLORE_CONSISTENCY: factions and magic follow the Third War; new order fits the Silver Hand.\n")
        need("WARN " not in out, "complete campaign note should not warn:\n" + out)
        rc, out = run(td, "original", "# Campaign Design Note\nCampaign in an original world.\nSETTING: original\nMOTIFS_CONSIDERED: tides, masks, debts\n")
        need("WARN " not in out, "original setting should not need the lore line:\n" + out)
        rc, out = run(td, "mission", "# Design Note\nA single mission in a village.\n")
        need("WARN " not in out, "non-campaign note must be skipped:\n" + out)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_campaign_motifs_lore: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
