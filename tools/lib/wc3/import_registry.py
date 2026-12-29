"""war3map.imp registry shared by the map writer and the import check (issue #137).

Binary layout: int32 version (1), int32 count, then per entry one flag byte and a NUL-terminated path.
Flags 5 and 8: the path is relative to war3mapImported\\ (default directory).
Flags 10 and 13: the path is the full custom path inside the archive.
"""
import os, re, struct


def norm(p):
    return str(p).replace('/', '\\').lower()


STANDARD_FLAGS = (5, 8)
CUSTOM_FLAGS = (10, 13)
OBJECT_EXT = ('w3u', 'w3t', 'w3a', 'w3b', 'w3d', 'w3h', 'w3q')

ARCHIVE_SYSTEM = {'(listfile)', '(attributes)', '(signature)'}
STANDARD = ARCHIVE_SYSTEM | {
    'war3map.w3i', 'war3map.w3e', 'war3map.wpm', 'war3map.doo', 'war3mapunits.doo',
    'war3map.shd', 'war3map.mmp', 'war3map.wct', 'war3map.wtg', 'war3map.wts',
    'war3map.w3r', 'war3map.w3c', 'war3map.w3s', 'war3map.imp',
    'war3map.j', 'war3map.lua', 'scripts\\war3map.j', 'scripts\\war3map.lua',
    'war3mapmap.blp', 'war3mapmap.tga', 'war3mapmap.dds',
    'war3mappreview.tga', 'war3mappath.tga',
    'war3mapmisc.txt', 'war3mapskin.txt', 'war3mapextra.txt',
    'war3map.dir', 'conversation.json',
}
for _e in OBJECT_EXT:
    STANDARD.add('war3map.' + _e)
    STANDARD.add('war3mapskin.' + _e)

CAMPAIGN_STANDARD = {
    'war3campaign.w3f', 'war3campaign.wts', 'war3campaign.imp', 'war3campaign.wtg',
    'war3campaign.wct', 'war3campaignmisc.txt', 'war3campaignskin.txt', 'war3campaignextra.txt',
}
for _e in OBJECT_EXT:
    CAMPAIGN_STANDARD.add('war3campaign.' + _e)
    CAMPAIGN_STANDARD.add('war3campaignskin.' + _e)


def is_campaign(files):
    return any(norm(n) == 'war3campaign.w3f' for n in files)


def imp_name(files):
    return 'war3campaign.imp' if is_campaign(files) else 'war3map.imp'


def default_dir(files):
    return 'war3campImported\\' if is_campaign(files) else 'war3mapImported\\'


def is_standard(name, campaign=False):
    n = norm(name)
    if n in STANDARD:
        return True
    if campaign:
        # A campaign stores its chapter maps directly; each chapter has its own import registry.
        if n in CAMPAIGN_STANDARD or n.endswith(('.w3x', '.w3m')):
            return True
    return False


def parse(b):
    if b is None:
        return []
    if len(b) < 8:
        raise ValueError('import registry is shorter than its 8-byte header')
    ver, count = struct.unpack_from('<ii', b, 0)
    if ver != 1:
        raise ValueError('unsupported import registry version %d (expected 1)' % ver)
    if count < 0 or count > (len(b) - 8) // 2:
        raise ValueError('invalid import registry entry count %d' % count)
    p, out = 8, []
    for i in range(count):
        e = b.find(b'\0', p + 1)
        if p >= len(b) or e < 0:
            raise ValueError('import registry entry %d is truncated' % (i + 1))
        out.append((b[p], b[p + 1:e].decode('latin1')))
        p = e + 1
    if p != len(b):
        raise ValueError('import registry has %d trailing bytes' % (len(b) - p))
    return out


def _encode_for_writer(entries):
    # Preserve undecodable legacy bytes and encode new Unicode paths as UTF-8.
    b = bytearray(struct.pack('<ii', 1, len(entries)))
    for fl, p, raw in entries:
        if '\0' in p:
            raise ValueError('import path contains a NUL byte')
        data = raw if raw is not None else p.encode('utf8')
        b += bytes([fl]) + data + b'\0'
    return bytes(b)


def encode(entries):
    return _encode_for_writer([(fl, path, None) for fl, path in entries])


def decode_path(p):
    """Archive names written by the forge are UTF-8; older editor maps may use a legacy code page."""
    raw = p.encode('latin1')
    try:
        return raw.decode('utf8')
    except UnicodeDecodeError:
        return p


def find(files, name):
    want = norm(name)
    for n in files:
        if norm(n) == want:
            return n
    return None


def bad_path(p):
    if not p:
        return 'empty path'
    if '/' in p:
        return 'uses forward slashes; use backslashes'
    if p.startswith('\\') or re.match(r'^[A-Za-z]:', p):
        return 'is an absolute path'
    parts = p.split('\\')
    if any(x in ('', '.', '..') for x in parts):
        return 'has an empty, . or .. path component'
    if any(ord(c) < 32 for c in p):
        return 'contains a control character'
    return None


def resolve(flag, path, default):
    """Full archive path named by an entry, or None for an unknown flag."""
    if flag in CUSTOM_FLAGS:
        return path
    if flag in STANDARD_FLAGS:
        return default + path
    return None


def analyze(files):
    """-> (errors, registered set of normalized archive paths)."""
    errors, registered = [], {}
    campaign = is_campaign(files)
    iname = imp_name(files)
    default = default_dir(files)
    keys = {}
    for n in files:
        k = norm(n)
        if k in keys:
            errors.append('duplicate archive file names: %s and %s' % (keys[k], n))
        keys[k] = n
    actual_imp = find(files, iname)
    entries = []
    broken = False
    if actual_imp is not None:
        try:
            entries = [(fl, decode_path(p)) for fl, p in parse(files[actual_imp])]
        except ValueError as e:
            errors.append('%s: %s' % (iname, e))
            broken = True
    for fl, p in entries:
        # MPQ manages these files itself; maps converted from folders may list them
        # even when the corresponding archive-system file is absent.
        if norm(p) in ARCHIVE_SYSTEM:
            continue
        why = bad_path(p)
        if why:
            errors.append('%s entry %r %s' % (iname, p, why))
        full = resolve(fl, p, default)
        if full is None:
            errors.append('%s entry %r has unknown path flag %d (use 13 for a full path or 8/5 for a path relative to %s)'
                          % (iname, p, fl, default))
            continue
        k = norm(full)
        if k not in keys:
            hint = ''
            if fl in CUSTOM_FLAGS and norm(default + p) in keys:
                hint = '; the file is under %s, so use flag 8 or list the full path with flag 13' % default
            elif fl in STANDARD_FLAGS and norm(p) in keys:
                hint = '; flag %d prepends %s; use flag 13 for this full path' % (fl, default)
            errors.append('%s lists %s (flag %d) but the archive has no such file%s' % (iname, full, fl, hint))
            continue
        if k in registered:
            errors.append('%s lists %s more than once' % (iname, keys[k]))
            continue
        registered[k] = keys[k]
    if not broken:
        for n in files:
            k = norm(n)
            if k in registered:
                continue
            if is_standard(n, campaign):
                continue
            errors.append('imported file %s is not listed in %s' % (n, iname))
    for n in files:
        if not is_standard(n, campaign):
            why = bad_path(n)
            if why:
                errors.append('archive file %r %s' % (n, why))
    return errors, set(registered)


def register(files):
    """Register every imported file that is missing from the registry and repair mismatched entries.

    Preserves valid existing entries and their flags. Dangling entries for files that do not exist
    stay in the registry so the delivery check still reports the missing asset.
    Returns the list of file names that were added or repaired.
    """
    campaign = is_campaign(files)
    iname = imp_name(files)
    actual = find(files, iname)
    default = default_dir(files)
    old = parse(files[actual]) if actual is not None else []
    keys = {norm(n): n for n in files}
    out, seen, changed = [], set(), []

    for fl, rawp in old:
        p = decode_path(rawp)
        raw = rawp.encode('latin1')
        if norm(p) in ARCHIVE_SYSTEM:
            out.append((fl, p, raw))
            continue
        full = resolve(fl, p, default)
        if full is not None and '/' not in p and norm(full) in keys:
            k = norm(full)
            if k in seen:
                changed.append(keys[k])
                continue
            out.append((fl, p, raw))
            seen.add(k)
            continue
        # Try to repair an entry whose flag does not match its stored path.
        fixed = None
        clean = p.replace('/', '\\')
        for cand in (clean, default + clean):
            ck = norm(cand)
            if ck in keys and not is_standard(keys[ck], campaign):
                fixed = keys[ck]
                break
        if fixed is not None:
            ck = norm(fixed)
            if ck not in seen:
                out.append((13, fixed, None))
                seen.add(ck)
            changed.append(fixed)
            continue
        out.append((fl, p, raw))

    for n in list(files):
        k = norm(n)
        if is_standard(n, campaign) or k in seen:
            continue
        out.append((13, n, None))
        seen.add(k)
        changed.append(n)

    if changed:
        files[actual if actual is not None else iname] = _encode_for_writer(out)
    return list(dict.fromkeys(changed))


def register_on_write(path, files):
    """Called by the central map writer before packing a non-raw archive."""
    ext = os.path.splitext(os.fspath(path))[1].lower() if isinstance(path, (str, os.PathLike)) else ''
    names = {norm(n) for n in files}
    if ext not in ('.w3x', '.w3m', '.w3n') and not (names & {'war3map.w3i', 'war3map.w3e', 'war3campaign.w3f'}):
        return []
    try:
        return register(files)
    except ValueError as e:
        # Keep the broken registry unchanged; check_imports_registered.py blocks delivery.
        print('WARNING imports not registered: %s' % e)
        return []
