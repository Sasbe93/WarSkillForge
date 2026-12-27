#!/usr/bin/env python3
"""check_campaign_motifs_lore: campaign design notes record a broad motif choice and, for campaigns set in the
Warcraft universe, how the campaign stays consistent with Warcraft lore.

Applies to campaign design notes: Design_Note*.md / *Campaign*.md files in the given folder (or the folder of a given map)
that describe a campaign ("campaign" in the text or file name).
  motifs_not_recorded  WARN: no 'MOTIFS_CONSIDERED: <motifs weighed before choosing the central motifs>' line listing at
                       least 3 candidate motifs (comma separated).
  lore_not_recorded    WARN: the note places the campaign in the Warcraft universe ('Warcraft universe', 'Warcraft lore',
                       'Azeroth', 'Lordaeron', ...) but has no 'LORE_CONSISTENCY: <how factions, places, magic, creatures,
                       technology, history and motivations follow established lore>' line.
Franchise or wholly original settings ('SETTING: original' / 'SETTING: franchise') skip the lore line.
Usage: check_campaign_motifs_lore.py FOLDER|MAP.w3x [...]   Exit 0 (warnings only)."""
import sys, os, re, glob

CAMPAIGN = re.compile(r'\bcampaign\b', re.I)
WARCRAFT = re.compile(r'warcraft universe|warcraft lore|\bazeroth\b|\blordaeron\b|\bkalimdor\b|\bnorthrend\b|set in (?:the )?warcraft', re.I)
OTHER = re.compile(r'SETTING\s*:\s*(original|franchise|own)', re.I)


def notes(target):
    d = target if os.path.isdir(target) else os.path.dirname(os.path.abspath(target))
    fs = sorted(set(glob.glob(os.path.join(d, 'Design_Note*.md')) + glob.glob(os.path.join(d, '*Campaign*.md')) + glob.glob(os.path.join(d, '*campaign*.md'))))
    return fs


def check(target):
    warn = 0
    seen = 0
    for f in notes(target):
        t = open(f, encoding='utf8', errors='replace').read()
        if not (CAMPAIGN.search(t) or CAMPAIGN.search(os.path.basename(f))):
            continue
        seen += 1
        m = re.search(r'MOTIFS_CONSIDERED\s*:\s*(.+)', t)
        cands = [x for x in re.split(r'[,;]', m.group(1)) if x.strip()] if m else []
        if len(cands) < 3:
            print('WARN motifs_not_recorded: %s: campaign note does not record MOTIFS_CONSIDERED with at least 3 candidate motifs weighed before choosing the central motifs' % os.path.basename(f))
            warn += 1
        if WARCRAFT.search(t) and not OTHER.search(t) and not re.search(r'LORE_CONSISTENCY\s*:\s*\S', t):
            print('WARN lore_not_recorded: %s: campaign set in the Warcraft universe without a LORE_CONSISTENCY line (factions, places, magic, creatures, technology, history, motivations)' % os.path.basename(f))
            warn += 1
    print('RESULT PASS: %s (%d campaign note(s), %d WARN)' % (target, seen, warn))
    return 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:] or ['.']:
        rc |= check(p)
    sys.exit(rc)
