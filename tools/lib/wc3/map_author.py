"""Dynamic map author and derived-map headers from provenance (issue #136).

The author written into war3map.w3i is "<agent> (<model>)". It comes from the latest prompt
logged for the target map, or from VIBEFORGE_AGENT and VIBEFORGE_MODEL. It is never a fixed
agent or tool name. A derived map never takes the author from its source map.
"""
import copy, hashlib, json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.dirname(HERE)
for p in (HERE, LIB):
    if p not in sys.path:
        sys.path.insert(0, p)
import forge_provenance as P
import mapstrings as MS

DERIVED = 'war3mapImported\\vwf_derived_map.json'
TEST_META = 'war3mapImported\\vwf_test_meta.json'
FIELDS = ('name', 'author', 'description', 'players')
BAD = {'', 'unknown', 'other', 'other:', 'none', 'null', '?', '-', 'warskillforge', 'modskillforge',
       'vibemodforge', 'vibewarforge', 'vibe modforge', 'example', 'example author', 'author',
       'agent', 'model', 'todo', 'placeholder'}


def clean(v):
    return P.scrub(str(v or '')).strip()


def identity_problem(agent, model):
    a, m = clean(agent), clean(model)
    for label, v in (('agent', a), ('model', m)):
        if v.lower() in BAD:
            return '%s %r is missing or a placeholder' % (label, v)
        if any(ord(c) < 32 for c in v):
            return '%s contains control characters' % label
    return None


def format_author(agent, model):
    return '%s (%s)' % (clean(agent), clean(model))


def merge(a, b):
    """Union of provenance records without changing the inputs."""
    a = copy.deepcopy(a) if a else None
    b = copy.deepcopy(b) if b else None
    if not a:
        return b
    if not b:
        return a
    ids = {p.get('id') for p in a.get('prompts', [])}
    for p in b.get('prompts', []):
        if p.get('id') not in ids:
            a.setdefault('prompts', []).append(p)
            ids.add(p.get('id'))
    return a


def target_record(path):
    rec = None
    if path and os.path.isfile(path):
        rec = P.read_map(path)[0]
    return merge(rec, P.load_ledger(path) if path else None)


def author_for(path, require_prompt=False, source_record=None):
    """Author for a build of path. Scratch builds without provenance write 'unknown', which the delivery check rejects."""
    rec = target_record(path)
    prompts = (rec or {}).get('prompts', [])
    ea, em = os.environ.get('VIBEFORGE_AGENT', '').strip(), os.environ.get('VIBEFORGE_MODEL', '').strip()
    if (ea and not em) or (em and not ea):
        raise ValueError('set both VIBEFORGE_AGENT and VIBEFORGE_MODEL, or log a prompt with tools/provenance.py add-prompt')
    logged = None
    if prompts:
        last = prompts[-1]
        logged = (last.get('agent'), last.get('model'))
    env = (ea, em) if ea and em else None
    if require_prompt:
        known = {p.get('id') for p in (source_record or {}).get('prompts', [])}
        if not any(p.get('id') not in known for p in prompts):
            raise ValueError('log the new prompt for %s with tools/provenance.py add-prompt before building this derived map' % path)
        if not P.enabled():
            raise ValueError('provenance is disabled; a derived showcase map needs its provenance record')
    chosen = logged or env
    if logged and env and format_author(*logged) != format_author(*env):
        raise ValueError('current agent/model %r differs from the latest logged prompt for %s: %r; log a prompt for the current agent'
                         % (format_author(*env), path, format_author(*logged)))
    if not chosen:
        if require_prompt:
            raise ValueError('no provenance for %s' % path)
        print('WARN map author: no prompt logged and no VIBEFORGE_AGENT/VIBEFORGE_MODEL for %s; author is unknown '
              'and the delivery check will refuse this map' % path)
        return 'unknown'
    problem = identity_problem(*chosen)
    if problem:
        if require_prompt:
            raise ValueError('cannot write map author: ' + problem)
        print('WARN map author: %s; the delivery check will refuse this map' % problem)
        return 'unknown'
    return format_author(*chosen)


def parse_w3i(w):
    if not w or len(w) < 12:
        raise ValueError('war3map.w3i missing or truncated')
    v = struct.unpack_from('<i', w, 0)[0]
    if v not in (18, 25, 28, 29, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40):
        raise ValueError('unsupported war3map.w3i version %d' % v)
    start = 12 + (16 if v >= 28 else 0)
    p = start
    vals = {}
    for k in FIELDS:
        e = w.find(b'\0', p)
        if e < 0:
            raise ValueError('war3map.w3i %s is truncated' % k)
        vals[k] = w[p:e].decode('utf8', 'replace')
        p = e + 1
    if len(w) < p + 61:
        raise ValueError('war3map.w3i bounds are truncated')
    return dict(version=v, start=start, end=p, raw=vals, flags_offset=p + 56,
                flags=struct.unpack_from('<i', w, p + 56)[0], tileset=chr(w[p + 60]))


def headers(files):
    info = parse_w3i(files.get('war3map.w3i'))
    tab = MS.parse_wts(files['war3map.wts']) if files.get('war3map.wts') else {}
    out = {}
    for k, v in info['raw'].items():
        r = MS.resolve(v, tab)
        if r is None:
            raise ValueError('war3map.w3i %s %s has no wts entry' % (k, v))
        out[k] = r
    return out


def set_headers(files, values):
    w = files['war3map.w3i']
    info = parse_w3i(w)
    out = [w[:info['start']]]
    for k in FIELDS:
        v = str(values.get(k, info['raw'][k]))
        if not v.strip() or '\0' in v:
            raise ValueError('map %s must be non-empty text without NUL characters' % k)
        out.append(v.encode('utf8') + b'\0')
    out.append(w[info['end']:])
    files['war3map.w3i'] = b''.join(out)


def set_flags(files, flags):
    w = bytearray(files['war3map.w3i'])
    info = parse_w3i(bytes(w))
    struct.pack_into('<i', w, info['flags_offset'], flags)
    files['war3map.w3i'] = bytes(w)


def hm3w(prefix, name=None, flags=None):
    if prefix[:4] != b'HM3W':
        return prefix
    e = prefix.index(b'\0', 8)
    old = prefix[8:e]
    oldflags, players = struct.unpack_from('<ii', prefix, e + 1)
    nm = old if name is None else name.encode('utf8')[:300]
    fl = oldflags if flags is None else flags
    body = prefix[:8] + nm + b'\0' + struct.pack('<ii', fl, players)
    return body + bytes(max(0, len(prefix) - len(body)))
