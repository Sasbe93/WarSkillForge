/* Tech-Tree Maker - core engine (schema, presets, layout, routing, SVG rendering).
 * One shared engine for the web app, the embeddable widget, the desktop app and the CLI exporter.
 * MIT License. */
(function (root, factory) {
  var api = factory(root);
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.TechTreeMaker = Object.assign(root.TechTreeMaker || {}, api);
})(typeof window !== 'undefined' ? window : globalThis, function (root) {
  'use strict';
  var VERSION = '1.0.0';
  var SVGNS = 'http://www.w3.org/2000/svg';
  var XLINK = 'http://www.w3.org/1999/xlink';

  // ------------------------------------------------------------------ utilities
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function isObj(o) { return o && typeof o === 'object' && !Array.isArray(o); }
  function merge(a, b) {
    var out = clone(a || {});
    Object.keys(b || {}).forEach(function (k) {
      if (isObj(b[k]) && isObj(out[k])) out[k] = merge(out[k], b[k]);
      else if (b[k] !== undefined) out[k] = clone(b[k]);
    });
    return out;
  }
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function num(v, d) { return typeof v === 'number' && isFinite(v) ? v : d; }
  function uid(prefix, taken) {
    var i = 1; while (taken[prefix + i]) i++; return prefix + i;
  }
  function round2(v) { return Math.round(v * 100) / 100; }

  // ------------------------------------------------------------------ presets
  var RESOURCE_COLORS = {
    gold: '#f2c14e', lumber: '#5fae4c', wood: '#5fae4c', food: '#e08a4f', upkeep: '#e08a4f',
    minerals: '#5fb4ef', gas: '#57d17a', vespene: '#57d17a', supply: '#d6d6d6', psi: '#d6d6d6',
    mana: '#6a8cff', energy: '#c57cff', time: '#bdbdbd', larva: '#a8c95a', life: '#e05a5a', hp: '#e05a5a', armor: '#b0b8c0'
  };
  var RESOURCE_LABELS = { time: 's' };

  var PRESETS = {
    medieval: {
      label: 'Medieval', frame: 'medieval', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'shield', bgPattern: 'medieval', badgeStyle: 'coin', bannerStyle: 'medieval', edgeTheme: { arrow: 'spear', glow: false }, 
      fonts: { title: 'Cinzel Decorative', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#1e160f', bgBottom: '#2e2216', vignette: 'rgba(0,0,0,0.45)', text: '#f4e8cf', muted: '#cdb994', title: '#f7d687', subtitle: '#e9d4a8',
        nodeFill: '#2b1e13', boxFill: '#261a10', titleFill: '#24180e', levelFill: '#2f2215', levelText: '#f7d687',
        band: 'rgba(255,214,150,0.045)', bandLine: 'rgba(247,214,135,0.28)',
        building: '#e0ab45', unit: '#9fcf6c', ability: '#85b7e8', hero: '#ffd76a',
        labelFill: '#1b130b', labelText: '#f4e8cf',
        edges: { casts: '#7fe0c0', requires: '#d7b16a', trains: '#9fcf6c', morphs: '#f0a23c', researches: '#85b7e8', unlocks: '#e0785a', custom: '#cdb994' }
      }
    },
    temple: {
      label: 'Temple', frame: 'temple', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'arch', bgPattern: 'temple', badgeStyle: 'tablet', bannerStyle: 'temple', edgeTheme: { arrow: 'dart', glow: false }, 
      fonts: { title: 'Marcellus', body: 'Philosopher' },
      colors: {
        bgTop: '#13241f', bgBottom: '#1c2c22', vignette: 'rgba(0,0,0,0.4)', text: '#fbf3df', muted: '#d9caa4', title: '#ffe7a3', subtitle: '#efe0b8',
        nodeFill: '#183028', boxFill: '#152a23', titleFill: '#14271f', levelFill: '#1b3329', levelText: '#ffe7a3',
        band: 'rgba(255,236,180,0.045)', bandLine: 'rgba(240,200,110,0.32)',
        building: '#f0c75a', unit: '#7fd6a8', ability: '#9fc8ff', hero: '#ffe08a',
        labelFill: '#10201a', labelText: '#fbf3df',
        edges: { casts: '#7fe0c0', requires: '#e8c871', trains: '#7fd6a8', morphs: '#ff9f4a', researches: '#9fc8ff', unlocks: '#f08870', custom: '#d9caa4' }
      }
    },
    space: {
      label: 'Space', frame: 'space', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'chamfer', bgPattern: 'space', badgeStyle: 'hex', bannerStyle: 'space', edgeTheme: { arrow: 'chevron', glow: true }, 
      fonts: { title: 'Orbitron', body: 'Exo 2' },
      colors: {
        bgTop: '#070c16', bgBottom: '#0f1626', vignette: 'rgba(0,0,0,0.5)', text: '#e6f4ff', muted: '#9fb6cc', title: '#7ff3ff', subtitle: '#bfe3f2',
        nodeFill: '#121b2a', boxFill: '#0f1724', titleFill: '#0d1522', levelFill: '#121c2c', levelText: '#7ff3ff',
        band: 'rgba(120,220,255,0.04)', bandLine: 'rgba(0,220,255,0.3)',
        building: '#ffb347', unit: '#6ff0b8', ability: '#c59bff', hero: '#ffe066',
        labelFill: '#0a111c', labelText: '#e6f4ff',
        edges: { casts: '#7dffb0', requires: '#5fd8ff', trains: '#6ff0b8', morphs: '#ffb347', researches: '#c59bff', unlocks: '#ff6f8f', custom: '#9fb6cc' }
      }
    },
    demonic: {
      label: 'Demonic', frame: 'demonic', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'spiked', bgPattern: 'demonic', badgeStyle: 'blade', bannerStyle: 'demonic', edgeTheme: { arrow: 'barb', glow: true }, 
      fonts: { title: 'Pirata One', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#14070a', bgBottom: '#240c0c', vignette: 'rgba(0,0,0,0.5)', text: '#f6e2d8', muted: '#d1a99a', title: '#ff8a4c', subtitle: '#f0c2a8',
        nodeFill: '#1d0d10', boxFill: '#1a0b0e', titleFill: '#170a0c', levelFill: '#220e11', levelText: '#ff9a5c',
        band: 'rgba(255,90,40,0.05)', bandLine: 'rgba(255,100,50,0.32)',
        building: '#ff7a3c', unit: '#e85a6a', ability: '#c98bff', hero: '#ffc04a',
        labelFill: '#140709', labelText: '#f6e2d8',
        edges: { casts: '#6fe0d0', requires: '#ff8f5a', trains: '#e85a6a', morphs: '#ffc04a', researches: '#c98bff', unlocks: '#4db8ff', custom: '#d1a99a' }
      }
    },
    alien: {
      label: 'Alien', frame: 'alien', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'organic', bgPattern: 'alien', badgeStyle: 'spore', bannerStyle: 'alien', edgeTheme: { arrow: 'fang', glow: true }, 
      fonts: { title: 'Orbitron', body: 'Exo 2' },
      colors: {
        bgTop: '#0d0814', bgBottom: '#1a0f26', vignette: 'rgba(0,0,0,0.5)', text: '#efe4ff', muted: '#b7a3cf', title: '#c98bff', subtitle: '#d8c4ee',
        nodeFill: '#1a1024', boxFill: '#170e20', titleFill: '#140c1c', levelFill: '#1d1229', levelText: '#c98bff',
        band: 'rgba(170,90,255,0.05)', bandLine: 'rgba(160,255,100,0.28)',
        building: '#b46cff', unit: '#9bea5a', ability: '#ff9a3c', hero: '#e0b0ff',
        labelFill: '#100a18', labelText: '#efe4ff',
        edges: { casts: '#6fe8d8', requires: '#b46cff', trains: '#9bea5a', morphs: '#ff9a3c', researches: '#6fd8ff', unlocks: '#ff6fa8', custom: '#b7a3cf' }
      }
    },
    night: {
      label: 'Night', frame: 'night', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'celestial', bgPattern: 'night', badgeStyle: 'moon', bannerStyle: 'night', edgeTheme: { arrow: 'star', glow: true }, 
      fonts: { title: 'Cinzel Decorative', body: 'Philosopher' },
      colors: {
        bgTop: '#0a0d24', bgBottom: '#141838', vignette: 'rgba(0,0,0,0.45)', text: '#e8ecff', muted: '#aab2dc', title: '#dfe6ff', subtitle: '#bcc6ee',
        nodeFill: '#141838', boxFill: '#11142f', titleFill: '#0f122b', levelFill: '#171b3e', levelText: '#dfe6ff',
        band: 'rgba(170,185,255,0.045)', bandLine: 'rgba(200,210,255,0.3)',
        building: '#c9d2f5', unit: '#7fd6a8', ability: '#9fb8ff', hero: '#f0e6b0',
        labelFill: '#0b0e22', labelText: '#e8ecff',
        edges: { casts: '#7fe0c8', requires: '#c9d2f5', trains: '#7fd6a8', morphs: '#f0c878', researches: '#9fb8ff', unlocks: '#e08ab0', custom: '#aab2dc' }
      }
    },
    blood: {
      label: 'Blood', frame: 'blood', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'dripping', bgPattern: 'blood', badgeStyle: 'drop', bannerStyle: 'blood', edgeTheme: { arrow: 'drop', glow: true }, 
      fonts: { title: 'Cinzel Decorative', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#120507', bgBottom: '#240a0e', vignette: 'rgba(0,0,0,0.5)', text: '#f8e4e2', muted: '#cfa6a4', title: '#ff5a64', subtitle: '#f0b8b4',
        nodeFill: '#220a0e', boxFill: '#1e090c', titleFill: '#1a070a', levelFill: '#280c10', levelText: '#ff6a72',
        band: 'rgba(255,50,60,0.05)', bandLine: 'rgba(230,50,60,0.32)',
        building: '#d8d0d0', unit: '#ff5a64', ability: '#e0a0ff', hero: '#ffc04a',
        labelFill: '#140608', labelText: '#f8e4e2',
        edges: { casts: '#7fe0c8', requires: '#e0505a', trains: '#ff8a80', morphs: '#ffc04a', researches: '#e0a0ff', unlocks: '#4db8ff', custom: '#cfa6a4' }
      }
    },
    bones: {
      label: 'Bones', frame: 'bones', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'bone', bgPattern: 'bones', badgeStyle: 'skull-tag', bannerStyle: 'bones', edgeTheme: { arrow: 'rib', glow: true }, 
      fonts: { title: 'Pirata One', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#0c1010', bgBottom: '#161c1b', vignette: 'rgba(0,0,0,0.5)', text: '#ece8da', muted: '#b4b8aa', title: '#e6e0c8', subtitle: '#bfe8da',
        nodeFill: '#171d1c', boxFill: '#141a19', titleFill: '#121716', levelFill: '#1a211f', levelText: '#9ff0d8',
        band: 'rgba(120,230,200,0.04)', bandLine: 'rgba(120,230,200,0.28)',
        building: '#d8d0b4', unit: '#8fe0c8', ability: '#b8a8e8', hero: '#f0e0a0',
        labelFill: '#0d1110', labelText: '#ece8da',
        edges: { casts: '#7fd8c0', requires: '#cfc8ac', trains: '#8fe0c8', morphs: '#e0c878', researches: '#b8a8e8', unlocks: '#e08070', custom: '#b4b8aa' }
      }
    },
    barbarian: {
      label: 'Barbarian', frame: 'barbarian', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'timber', bgPattern: 'barbarian', badgeStyle: 'iron-ring', bannerStyle: 'barbarian', edgeTheme: { arrow: 'axe', glow: false }, 
      fonts: { title: 'Pirata One', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#140e08', bgBottom: '#241a10', vignette: 'rgba(0,0,0,0.5)', text: '#f4e6d0', muted: '#c8ae8c', title: '#e8a860', subtitle: '#e0c4a0',
        nodeFill: '#241a10', boxFill: '#20170e', titleFill: '#1c140c', levelFill: '#2a1e12', levelText: '#e8a860',
        band: 'rgba(230,150,80,0.045)', bandLine: 'rgba(200,60,40,0.32)',
        building: '#c89050', unit: '#c8483a', ability: '#a8b0b8', hero: '#f0c060',
        labelFill: '#140e08', labelText: '#f4e6d0',
        edges: { casts: '#6fd0b8', requires: '#c89050', trains: '#c8483a', morphs: '#e0b060', researches: '#a8b0b8', unlocks: '#a6ff4d', custom: '#c8ae8c' }
      }
    },
    water: {
      label: 'Water', frame: 'water', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'wave', bgPattern: 'water', badgeStyle: 'droplet', bannerStyle: 'water', edgeTheme: { arrow: 'drop', glow: true }, 
      fonts: { title: 'Cormorant Garamond', body: 'Philosopher' },
      colors: {
        bgTop: '#041b30', bgBottom: '#093c5a', vignette: 'rgba(0,0,0,0.45)', text: '#e4f6fa', muted: '#9cc6d2', title: '#7fe3f0', subtitle: '#b8e6ee',
        nodeFill: '#0a2a3e', boxFill: '#082536', titleFill: '#072130', levelFill: '#0c3046', levelText: '#7fe3f0',
        band: 'rgba(80,210,230,0.045)', bandLine: 'rgba(90,220,235,0.3)',
        building: '#4fd0e0', unit: '#7fd6a8', ability: '#9fc8ff', hero: '#ffe08a',
        labelFill: '#041824', labelText: '#e4f6fa',
        edges: { casts: '#7fe0c0', requires: '#4fd0e0', trains: '#7fd6a8', morphs: '#f0b060', researches: '#9fc8ff', unlocks: '#f08870', custom: '#9cc6d2' }
      }
    },
    fire: {
      label: 'Fire', frame: 'fire', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'flame', bgPattern: 'fire', badgeStyle: 'ember', bannerStyle: 'fire', edgeTheme: { arrow: 'flame', glow: true }, 
      fonts: { title: 'Metal Mania', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#1a0704', bgBottom: '#3c1005', vignette: 'rgba(0,0,0,0.5)', text: '#fbe8d6', muted: '#d6a888', title: '#ffb040', subtitle: '#f4c49a',
        nodeFill: '#26100a', boxFill: '#220e08', titleFill: '#1e0b06', levelFill: '#2c130a', levelText: '#ffb040',
        band: 'rgba(255,120,40,0.05)', bandLine: 'rgba(255,130,40,0.32)',
        building: '#ff9a3c', unit: '#ff6a4a', ability: '#ffd060', hero: '#ffe08a',
        labelFill: '#160805', labelText: '#fbe8d6',
        edges: { casts: '#6fe0d0', requires: '#ff9a3c', trains: '#ff6a4a', morphs: '#ffd060', researches: '#c9a0ff', unlocks: '#a6ff4d', custom: '#d6a888' }
      }
    },
    ice: {
      label: 'Ice', frame: 'ice', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'crystal', bgPattern: 'ice', badgeStyle: 'ice-gem', bannerStyle: 'ice', edgeTheme: { arrow: 'icicle', glow: true }, 
      fonts: { title: 'Cinzel', body: 'Exo 2' },
      colors: {
        bgTop: '#0b223a', bgBottom: '#183f62', vignette: 'rgba(0,0,0,0.4)', text: '#eef8ff', muted: '#a9c6de', title: '#d8f1ff', subtitle: '#c2e2f4',
        nodeFill: '#142c46', boxFill: '#112840', titleFill: '#0f243a', levelFill: '#17324e', levelText: '#d8f1ff',
        band: 'rgba(200,235,255,0.05)', bandLine: 'rgba(210,240,255,0.32)',
        building: '#bfe6ff', unit: '#8fe0d0', ability: '#b8b0ff', hero: '#f0f0c0',
        labelFill: '#0b1a2c', labelText: '#eef8ff',
        edges: { casts: '#7fe0d0', requires: '#bfe6ff', trains: '#8fe0d0', morphs: '#f0d890', researches: '#b8b0ff', unlocks: '#f0a0b8', custom: '#a9c6de' }
      }
    },
    wind: {
      label: 'Wind', frame: 'wind', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'swept', bgPattern: 'wind', badgeStyle: 'breeze', bannerStyle: 'wind', edgeTheme: { arrow: 'gust', glow: true }, 
      fonts: { title: 'Comfortaa', body: 'Quicksand' },
      colors: {
        bgTop: '#122526', bgBottom: '#1d3b3a', vignette: 'rgba(0,0,0,0.4)', text: '#eef6f0', muted: '#b4c8be', title: '#c8f0d8', subtitle: '#d6e8dc',
        nodeFill: '#1e2e2a', boxFill: '#1b2a26', titleFill: '#182622', levelFill: '#22342f', levelText: '#c8f0d8',
        band: 'rgba(200,240,220,0.045)', bandLine: 'rgba(200,230,215,0.3)',
        building: '#d8e0e0', unit: '#9fe0b8', ability: '#b8d8f0', hero: '#f0e8b0',
        labelFill: '#121c1a', labelText: '#eef6f0',
        edges: { casts: '#7fe0c8', requires: '#c8d8d4', trains: '#9fe0b8', morphs: '#e8d090', researches: '#b8d8f0', unlocks: '#e8a8a0', custom: '#b4c8be' }
      }
    },
    earth: {
      label: 'Earth', frame: 'earth', frameWidth: 24, titleFrameWidth: 36, boxFrameWidth: 24, shape: 'rock', bgPattern: 'earth', badgeStyle: 'stone', bannerStyle: 'earth', edgeTheme: { arrow: 'dart', glow: false }, 
      fonts: { title: 'Zilla Slab', body: 'Alegreya Sans' },
      colors: {
        bgTop: '#1c140b', bgBottom: '#322414', vignette: 'rgba(0,0,0,0.45)', text: '#f4ead6', muted: '#c8b490', title: '#e0b868', subtitle: '#e2cfa6',
        nodeFill: '#2c2216', boxFill: '#281e13', titleFill: '#241b11', levelFill: '#322718', levelText: '#e0b868',
        band: 'rgba(220,180,110,0.045)', bandLine: 'rgba(200,160,90,0.3)',
        building: '#d0a45a', unit: '#9cc060', ability: '#8fc0b0', hero: '#f0d080',
        labelFill: '#18120a', labelText: '#f4ead6',
        edges: { casts: '#7fd0b8', requires: '#d0a45a', trains: '#9cc060', morphs: '#e0b060', researches: '#8fc0b0', unlocks: '#e0805a', custom: '#c8b490' }
      }
    }
  };

  var EDGE_KINDS = {
    // each kind differs in line pattern AND arrowhead, so the kinds stay distinguishable even in greyscale
    trains: { label: 'trains / builds', dash: '', width: 2.2, head: 'filled' },
    morphs: { label: 'morphs into', dash: '9 5', width: 2.4, head: 'open' },
    researches: { label: 'researches', dash: '1.5 4.5', width: 2.6, head: 'diamond', cap: 'round' },
    unlocks: { label: 'unlocks', dash: '12 4 2.5 4', width: 2.2, head: 'filled' },
    casts: { label: 'casts (ability of)', dash: '16 7', width: 2.2, head: 'circle' },
    custom: { label: 'other', dash: '', width: 1.8, head: 'bar' }
  };
  var NODE_TYPES = { building: 'Building', unit: 'Unit', ability: 'Ability / Research' };

  /** Kind of an edge end for the automatic default link type: a node's type, or for a group frame the
   *  common type of its contained techs (members list, or the techs lying inside its rectangle when it has
   *  no member list). Returns '' when unknown or mixed. */
  function linkEndKind(doc, id) {
    var nodes = doc.nodes || [], i;
    for (i = 0; i < nodes.length; i++) if (nodes[i] && nodes[i].id === id) return nodes[i].type || 'unit';
    var g = (Array.isArray(doc.groups) ? doc.groups : []).filter(function (x) { return x && x.id === id; })[0];
    if (!g) return '';
    var inside;
    if (Array.isArray(g.members) && g.members.length) {
      inside = nodes.filter(function (n) { return n && g.members.indexOf(n.id) >= 0; });
    } else if (typeof g.col === 'number' && typeof g.row === 'number' && g.w > 0 && g.h > 0) {
      inside = nodes.filter(function (n) {
        if (!n) return false;
        var cx = n.col + (n.w || 1) / 2, cy = n.row + (n.h || 1) / 2;
        return cx >= g.col && cx <= g.col + g.w && cy >= g.row && cy <= g.row + g.h;
      });
    } else inside = [];
    if (!inside.length) return '';
    var t = inside[0].type || 'unit';
    for (i = 1; i < inside.length; i++) if ((inside[i].type || 'unit') !== t) return '';
    return t;
  }
  /** Automatic kind for a NEW connection from -> to, chosen from the kinds of both ends:
   *  building -> unit: trains, building -> building: unlocks, unit -> unit: morphs,
   *  building -> ability: researches, unit -> ability: casts, everything else: custom (shown as "other").
   *  Only used when a connection is created; loaded files are never changed by this. */
  function defaultLinkKind(doc, from, to) {
    doc = doc || {};
    var a = linkEndKind(doc, from), b = linkEndKind(doc, to);
    if (a === 'building' && b === 'unit') return 'trains';
    if (a === 'building' && b === 'building') return 'unlocks';
    if (a === 'unit' && b === 'unit') return 'morphs';
    if (a === 'building' && b === 'ability') return 'researches';
    if (a === 'unit' && b === 'ability') return 'casts';
    return 'custom';
  }
  /** For agents / scripts / JSON editing: add a connection to a document. When "kind" is missing or empty,
   *  the automatic default kind is used. Existing edges are not touched. Returns the new edge. */
  function addConnection(doc, from, to, kind, extra) {
    if (!doc || typeof doc !== 'object') throw new Error('addConnection: document required');
    if (!Array.isArray(doc.edges)) doc.edges = [];
    var e = merge({ from: from, to: to, kind: '', label: '' }, extra || {});
    e.from = from; e.to = to;
    if (kind != null && kind !== '') e.kind = kind;
    if (e.kind == null || e.kind === '' || e.kind === 'auto') e.kind = defaultLinkKind(doc, from, to);
    doc.edges.push(e);
    return e;
  }

  /** Upgrade badge symbols: neutral vector symbols drawn by this program (24x24 box), no game icons.
   *  fill = filled path, stroke = stroked path (round caps). */
  var BADGE_SYMBOLS = {
    sword:    { label: 'Sword (melee attack)', fill: 'M12 1.5l2 3v9.2h-4V4.5z M6.8 13.7h10.4v1.9H6.8z M11 15.6h2v4.6h-2z M10 20.2h4v1.8h-4z' },
    arrow:    { label: 'Arrow (ranged attack)', fill: 'M21.5 2.5l-1.2 5.6-1.5-1.5-9.3 9.3-1.4-1.4 9.3-9.3-1.5-1.5z M4.6 15.2l4.2 4.2-1.3 1.3.6 1.9-1.9-.6-1.3 1.3-2.1-2.1 1.3-1.3-.6-1.9 1.9.6z' },
    bow:      { label: 'Bow (ranged attack)', stroke: 'M7 2.5c7.5 3.5 7.5 15.5 0 19 M7 2.5v19', fill: 'M7.5 11.1h10.2l-2.6-2.6 1.3-1.3 4.8 4.8-4.8 4.8-1.3-1.3 2.6-2.6H7.5z' },
    bullet:   { label: 'Bullet (firearm attack)', fill: 'M8.2 10.2c0-4.4 1.6-7.7 3.8-8.7 2.2 1 3.8 4.3 3.8 8.7v2H8.2z M8.2 13.4h7.6v7.2c0 .8-.6 1.4-1.4 1.4H9.6c-.8 0-1.4-.6-1.4-1.4z' },
    wing:     { label: 'Wing (flying / air)', fill: 'M2 17.5C4.5 9.5 10 4.5 22 3.5c-1.8 2-3 3.6-3.6 5.2 1.2-.3 2.3-.4 3.4-.3-2.1 1.6-3.5 3.2-4.3 4.9 1-.2 1.9-.2 2.8 0-2.4 1.6-4.4 2.6-6.3 3.1.6.3 1.2.7 1.7 1.2-3.4.8-6.4.6-9-.6-1.6-.7-3.2-.5-4.7.5z' },
    shield:   { label: 'Shield (armour)', fill: 'M12 1.8l8.5 3v6.4c0 5-3.5 9.1-8.5 11-5-1.9-8.5-6-8.5-11V4.8z', stroke: '' },
    bubble:   { label: 'Shield bubble (magic / energy shield)', stroke: 'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 1 0 0-19z M7.2 8.2a6 6 0 0 1 3.6-2.6' },
    boot:     { label: 'Boot (movement speed)', fill: 'M6 2.5h6v9.2c0 1.4.8 2.4 2.2 3l4.3 1.8c1.5.6 2.5 1.7 2.5 3.1v1.9H6c-1 0-1.5-.6-1.5-1.5V11l1.5-1.5z' },
    heart:    { label: 'Heart (hit points)', fill: 'M12 21.5S2.5 15.6 2.5 9.2C2.5 5.8 5 3.5 7.8 3.5c1.8 0 3.3.9 4.2 2.3.9-1.4 2.4-2.3 4.2-2.3 2.8 0 5.3 2.3 5.3 5.7 0 6.4-9.5 12.3-9.5 12.3z' },
    star:     { label: 'Star (special upgrade)', fill: 'M12 1.8l3.1 6.4 7 1-5.1 4.9 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5.1-4.9 7-1z' },
    gear:     { label: 'Gear (mechanical upgrade)', fill: 'M10.4 1.8h3.2l.5 2.7c.7.2 1.4.5 2 1l2.4-1.3 2.3 2.3-1.3 2.4c.4.6.7 1.3 1 2l2.7.5v3.2l-2.7.5c-.2.7-.5 1.4-1 2l1.3 2.4-2.3 2.3-2.4-1.3c-.6.4-1.3.7-2 1l-.5 2.7h-3.2l-.5-2.7c-.7-.2-1.4-.5-2-1l-2.4 1.3-2.3-2.3 1.3-2.4c-.4-.6-.7-1.3-1-2L.8 12.6V9.4l2.7-.5c.2-.7.5-1.4 1-2L3.2 6.5l2.3-2.3 2.4 1.3c.6-.4 1.3-.7 2-1z', hole: true },
    bolt:     { label: 'Lightning bolt (energy / magic)', fill: 'M13.8 1.5L4 13.4h6.2l-1.6 9.1L19.5 10h-6.4z' },
    eye:      { label: 'Eye (sight / detection)', fill: 'M12 5c5 0 9 3.6 10.5 7-1.5 3.4-5.5 7-10.5 7S3 15.4 1.5 12C3 8.6 7 5 12 5z', hole: 'eye' },
    hammer:   { label: 'Hammer (building / structure upgrade)', fill: 'M4.2 3h11.6l3 3-1.6 1.6-1.4-1.4-1.6 1.6-5.2-5.2-1.6 1.6L5.8 3.1z M10.6 8.8l2.6 2.6-8.1 8.1c-.7.7-1.8.7-2.5 0s-.7-1.8 0-2.5z' },
    larva:    { label: 'Larva (produced from larva)', fill: 'M12 2.2c3 0 4.8 2 4.8 4.3 0 1-.3 1.8-.8 2.5 1 .7 1.6 1.8 1.6 3 0 1.2-.6 2.3-1.6 3 .5.7.8 1.5.8 2.5 0 2.3-1.8 4.3-4.8 4.3s-4.8-2-4.8-4.3c0-1 .3-1.8.8-2.5-1-.7-1.6-1.8-1.6-3 0-1.2.6-2.3 1.6-3-.5-.7-.8-1.5-.8-2.5 0-2.3 1.8-4.3 4.8-4.3z M8.2 9.2h7.6 M8.2 14.8h7.6', hole: 'larva' },
    techlab:  { label: 'Tech Lab add-on required', fill: 'M3 5h18v14H3z', hole: 'techlab' },
    reactor:  { label: 'Reactor add-on required', fill: 'M3 5h18v14H3z', hole: 'reactor' },
    chevron:  { label: 'Chevron (generic upgrade)', fill: 'M12 2.5l9 8.2-2.4 2.6L12 7.6l-6.6 5.7L3 10.7z M12 10.7l9 8.2-2.4 2.6L12 15.8l-6.6 5.7L3 18.9z' }
  };


  // Built-in frames: filled in by assets.js (data URIs) when available, otherwise loaded by relative path.
  var BUILTIN_FRAMES = {
    medieval: { src: 'assets/frames/medieval.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    temple: { src: 'assets/frames/temple.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    space: { src: 'assets/frames/space.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    demonic: { src: 'assets/frames/demonic.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    alien: { src: 'assets/frames/alien.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    night: { src: 'assets/frames/night.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    blood: { src: 'assets/frames/blood.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    bones: { src: 'assets/frames/bones.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    barbarian: { src: 'assets/frames/barbarian.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    water: { src: 'assets/frames/water.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    fire: { src: 'assets/frames/fire.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    ice: { src: 'assets/frames/ice.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    wind: { src: 'assets/frames/wind.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 },
    earth: { src: 'assets/frames/earth.png', slice: 160, size: [512, 512], repeat: 'round', fillInset: 0.38, tileScale: 2.35 }
  };
  var ASSETS = { frames: {}, fonts: {} };   // data URIs (set by assets.js)

  var DEFAULT_DOC = {
    format: 'tech-tree-maker', version: 1,
    title: { text: 'New Tech Tree', subtitle: '', emblem: '', frame: '', height: 118, align: 'left' },
    theme: { preset: 'medieval', colors: {}, fonts: {}, frame: '', frameWidth: null, shape: '' },
    grid: { colWidth: 250, rowHeight: 120, gapX: 64, gapY: 56, snap: true },
    techLevels: { show: true, width: 170, heading: '', levels: [] },
    frames: {},
    edgeStyles: {},
    showImpliedEdges: false,
    bundleEdges: true,
    nodes: [], edges: [], boxes: [], groups: []
  };

  // ------------------------------------------------------------------ normalise + validate
  // ------------------------------------------------------------------ migration of old files
  /** Old files used the kind "requires" (and edges without a kind defaulted to it). It was merged into
   *  "unlocks". In this format every connection points from its source to its target and the arrow head is
   *  drawn at "to"; "requires" A -> B was drawn from the prerequisite A to the dependent B, exactly like
   *  "unlocks" A -> B ("A unlocks B"). So the conversion keeps the direction: requires A -> B => unlocks A -> B.
   *  A custom kind named "requires" defined in edgeStyles is left untouched. */
  /** Legacy names: the preset/frame "dead-bones" was renamed to "bones". Old files keep loading. */
  var LEGACY_PRESETS = { 'dead-bones': 'bones' };
  function legacyName(v, table) { return (typeof v === 'string' && Object.prototype.hasOwnProperty.call(table, v)) ? table[v] : v; }

  function migrate(doc) {
    var info = { changed: 0, edges: [] };
    if (isObj(doc)) {
      var customFrames = isObj(doc.frames) ? doc.frames : {};
      if (isObj(doc.theme) && typeof doc.theme.preset === 'string') doc.theme.preset = legacyName(doc.theme.preset, LEGACY_PRESETS);
      [doc.theme, doc.title].concat(Array.isArray(doc.nodes) ? doc.nodes : [], Array.isArray(doc.boxes) ? doc.boxes : []).forEach(function (o) {
        if (isObj(o) && typeof o.frame === 'string' && !customFrames[o.frame]) o.frame = legacyName(o.frame, LEGACY_PRESETS);
      });
    }
    if (!isObj(doc) || !Array.isArray(doc.edges)) return info;
    var custom = isObj(doc.edgeStyles) && doc.edgeStyles.requires;
    doc.edges.forEach(function (e, i) {
      if (!isObj(e)) return;
      var k = e.kind;
      if ((k == null || k === '' || k === 'requires') && !(k === 'requires' && custom)) {
        info.edges.push({ index: i, from: e.from, to: e.to, was: k == null || k === '' ? '(none)' : k });
        e.kind = 'unlocks'; info.changed++;
      }
    });
    return info;
  }

  /** padding (in cells) between the outermost member techs and the border of an auto-sized group frame:
   *  about 40 % of the gutter, so the border lies inside the gap between cells. */
  function groupPad(grid) {
    var g = merge(DEFAULT_DOC.grid, grid || {});
    return { x: 0.4 * g.gapX / (g.colWidth + g.gapX), y: 0.4 * g.gapY / (g.rowHeight + g.gapY) };
  }
  /** bounding rectangle (cells) of the member nodes of a group, with padding */
  function groupBoundsFromMembers(doc, grp) {
    var ids = grp.members || [], ns = (doc.nodes || []).filter(function (n) { return n && ids.indexOf(n.id) >= 0; });
    if (!ns.length) return null;
    var pad = groupPad(doc.grid);
    var c0 = Infinity, r0 = Infinity, c1 = -Infinity, r1 = -Infinity;
    ns.forEach(function (n) {
      c0 = Math.min(c0, n.col); r0 = Math.min(r0, n.row);
      c1 = Math.max(c1, n.col + (n.w || 1)); r1 = Math.max(r1, n.row + (n.h || 1));
    });
    return { col: round2(c0 - pad.x), row: round2(r0 - pad.y), w: round2(c1 - c0 + 2 * pad.x), h: round2(r1 - r0 + 2 * pad.y) };
  }

  function normalize(doc) {
    var d = merge(DEFAULT_DOC, doc || {});
    migrate(d);
    d.nodes = (d.nodes || []).map(function (n) {
      return merge({ id: '', type: 'unit', name: '', col: 0, row: 0, w: 1, h: 1, image: '', tag: '', badge: '', levels: 0,
        hero: false, cost: {}, stats: [], description: '', frame: '', accent: '', upgradeBadges: [], badgeSymbol: '' }, n);
    }).map(function (n) { if (!Array.isArray(n.upgradeBadges)) n.upgradeBadges = []; if (typeof n.badgeSymbol !== 'string') n.badgeSymbol = ''; return n; });
    d.edges = (d.edges || []).map(function (e) { var m = merge({ from: '', to: '', kind: 'unlocks', label: '' }, e); delete m._ttmIndex; return m; });
    d.boxes = (d.boxes || []).map(function (b) {
      return merge({ id: '', kind: 'text', title: '', text: '', col: 0, row: 0, w: 2, h: 'auto', frame: '', accent: '' }, b);
    });
    d.groups = (Array.isArray(d.groups) ? d.groups : []).map(function (g0, i) {
      var g = merge({ id: 'group' + (i + 1), label: '', members: [], color: '', dash: '' }, isObj(g0) ? g0 : {});
      if (!Array.isArray(g.members)) g.members = [];
      if (typeof g.col !== 'number' || typeof g.row !== 'number' || !(g.w > 0) || !(g.h > 0)) {
        var b = groupBoundsFromMembers(d, g) || { col: 0, row: 0, w: 1, h: 1 };
        ['col', 'row', 'w', 'h'].forEach(function (k) { if (typeof g[k] !== 'number' || ((k === 'w' || k === 'h') && !(g[k] > 0))) g[k] = b[k]; });
      }
      return g;
    });
    d.techLevels.levels = (d.techLevels.levels || []).map(function (l, i) { return merge({ id: 'L' + (i + 1), name: 'Level ' + (i + 1), rowSpan: 1, color: '' }, l); });
    return d;
  }

  function validate(doc) {
    var errors = [], warnings = [];
    function err(p, m) { errors.push(p + ': ' + m); }
    function warn(p, m) { warnings.push(p + ': ' + m); }
    if (!isObj(doc)) { return { ok: false, errors: ['document: must be a JSON object'], warnings: [] }; }
    if (doc.format !== 'tech-tree-maker') err('format', 'must be "tech-tree-maker"');
    if (doc.version !== 1) err('version', 'must be 1');
    var preset = doc.theme && doc.theme.preset;
    preset = legacyName(preset, LEGACY_PRESETS);
    if (preset && !PRESETS[preset] && preset !== 'custom') err('theme.preset', 'unknown preset "' + preset + '" (use ' + Object.keys(PRESETS).join(', ') + ')');
    var frames = Object.assign({}, BUILTIN_FRAMES, doc.frames || {});
    Object.keys(doc.frames || {}).forEach(function (k) {
      var f = doc.frames[k];
      if (!isObj(f) || typeof f.src !== 'string' || !f.src) err('frames.' + k, 'needs a "src" (URL or data URI of a PNG)');
      if (f && f.slice != null && !(f.slice > 0)) err('frames.' + k + '.slice', 'must be a positive number');
    });
    function checkFrame(p, f) { if (f && !frames[f] && !(typeof f === 'string' && !((doc.frames || {})[f]) && frames[legacyName(f, LEGACY_PRESETS)])) err(p, 'unknown frame "' + f + '"'); }
    checkFrame('theme.frame', doc.theme && doc.theme.frame);
    checkFrame('title.frame', doc.title && doc.title.frame);
    if (doc.titleIcon != null && doc.titleIcon !== '') {
      if (typeof doc.titleIcon !== 'string') err('titleIcon', 'must be a string (built-in title icon id, or an image URL / path / data URI)');
      else if (!isTitleIconId(doc.titleIcon) && !isTitleIconImage(doc.titleIcon)) err('titleIcon', 'unknown title icon "' + doc.titleIcon + '" (built-in: ' + TITLE_ICON_LIST.map(function (o) { return o.id; }).join(', ') + '; or an image URL / path / data URI)');
    }
    var g = doc.grid || {};
    ['colWidth', 'rowHeight'].forEach(function (k) { if (g[k] != null && !(g[k] >= 60)) err('grid.' + k, 'must be a number >= 60'); });
    ['gapX', 'gapY'].forEach(function (k) { if (g[k] != null && !(g[k] >= 16)) err('grid.' + k, 'must be a number >= 16'); });
    var ids = {};
    (doc.nodes || []).forEach(function (n, i) {
      var p = 'nodes[' + i + ']' + (n && n.id ? ' (' + n.id + ')' : '');
      if (!isObj(n)) return err(p, 'must be an object');
      if (!n.id || typeof n.id !== 'string') err(p, 'needs a string "id"');
      else if (ids[n.id]) err(p, 'duplicate id "' + n.id + '"'); else ids[n.id] = 'node';
      if (!NODE_TYPES[n.type]) err(p + '.type', 'must be one of ' + Object.keys(NODE_TYPES).join(', '));
      if (!n.name) err(p + '.name', 'is required');
      if (typeof n.col !== 'number' || n.col < 0) err(p + '.col', 'must be a number >= 0');
      if (typeof n.row !== 'number' || n.row < 0) err(p + '.row', 'must be a number >= 0');
      if (n.w != null && !(n.w > 0)) err(p + '.w', 'must be > 0 (cells)');
      if (n.h != null && !(n.h > 0)) err(p + '.h', 'must be > 0 (cells)');
      if (n.levels != null && (typeof n.levels !== 'number' || n.levels < 0)) err(p + '.levels', 'must be a number >= 0');
      if (n.cost != null && !isObj(n.cost) && typeof n.cost !== 'string') err(p + '.cost', 'must be an object like {"gold":135} or a string');
      if (n.stats != null && !Array.isArray(n.stats)) err(p + '.stats', 'must be an array of strings');
      if (n.upgradeBadges != null && !Array.isArray(n.upgradeBadges)) err(p + '.upgradeBadges', 'must be an array of upgrade node ids');
      else (n.upgradeBadges || []).forEach(function (u) {
        var un = (doc.nodes || []).filter(function (x) { return x && x.id === u; })[0];
        if (!un && !BADGE_SYMBOLS[u]) warn(p + '.upgradeBadges', 'unknown node "' + u + '"');
      });
      if (n.badgeSymbol != null && n.badgeSymbol !== '' && !BADGE_SYMBOLS[n.badgeSymbol]) err(p + '.badgeSymbol', 'unknown badge symbol "' + n.badgeSymbol + '" (use ' + Object.keys(BADGE_SYMBOLS).join(', ') + ')');
      if (n.image != null && typeof n.image !== 'string') err(p + '.image', 'must be a URL / data URI string');
      checkFrame(p + '.frame', n.frame);
    });
    (doc.boxes || []).forEach(function (b, i) {
      var p = 'boxes[' + i + ']' + (b && b.id ? ' (' + b.id + ')' : '');
      if (!isObj(b)) return err(p, 'must be an object');
      if (!b.id) err(p, 'needs an "id"'); else if (ids[b.id]) err(p, 'duplicate id "' + b.id + '"'); else ids[b.id] = 'box';
      if (b.kind && ['text', 'legend', 'keywords'].indexOf(b.kind) < 0) err(p + '.kind', 'must be text, legend or keywords');
      if (typeof b.col !== 'number' || typeof b.row !== 'number') err(p, 'needs numeric "col" and "row"');
      if (b.h != null && b.h !== 'auto' && !(b.h > 0)) err(p + '.h', 'must be "auto" or > 0 (cells)');
      checkFrame(p + '.frame', b.frame);
    });
    if (doc.groups != null && !Array.isArray(doc.groups)) err('groups', 'must be an array');
    var nodeIds = Object.assign({}, ids);
    (Array.isArray(doc.groups) ? doc.groups : []).forEach(function (g, i) {
      var p = 'groups[' + i + ']' + (g && g.id ? ' (' + g.id + ')' : '');
      if (!isObj(g)) return err(p, 'must be an object');
      if (!g.id || typeof g.id !== 'string') err(p, 'needs a string "id"');
      else if (ids[g.id]) err(p, 'duplicate id "' + g.id + '" (group ids share the namespace of nodes and boxes)'); else ids[g.id] = 'group';
      var hasBox = typeof g.col === 'number' && typeof g.row === 'number' && g.w > 0 && g.h > 0;
      if (!hasBox && !(Array.isArray(g.members) && g.members.length)) err(p, 'needs numeric "col", "row", "w", "h" or a non-empty "members" list');
      if (g.members != null && !Array.isArray(g.members)) err(p + '.members', 'must be an array of node ids');
      (Array.isArray(g.members) ? g.members : []).forEach(function (m) { if (nodeIds[m] !== 'node') warn(p + '.members', 'unknown node "' + m + '"'); });
      ['w', 'h'].forEach(function (k) { if (g[k] != null && !(g[k] > 0)) err(p + '.' + k, 'must be > 0 (cells)'); });
    });
    var legacy = 0;
    var seen = {};
    (doc.edges || []).forEach(function (e, i) {
      var p = 'edges[' + i + ']';
      if (!isObj(e)) return err(p, 'must be an object');
      var okFrom = ids[e.from] === 'node' || ids[e.from] === 'group', okTo = ids[e.to] === 'node' || ids[e.to] === 'group';
      if (!okFrom) err(p + '.from', 'unknown node or group "' + e.from + '"');
      if (!okTo) err(p + '.to', 'unknown node or group "' + e.to + '"');
      if (ids[e.from] === 'group' && ids[e.to] === 'group') warn(p, 'connects two group frames');
      if ((e.kind == null || e.kind === '' || e.kind === 'requires') && !(e.kind === 'requires' && isObj(doc.edgeStyles) && doc.edgeStyles.requires)) legacy++;
      if (e.from === e.to) err(p, 'an edge cannot connect a node to itself');
      var kinds = Object.assign({}, EDGE_KINDS, doc.edgeStyles || {});
      if (e.kind && e.kind !== 'requires' && !kinds[e.kind]) err(p + '.kind', 'unknown kind "' + e.kind + '" (built-in: ' + Object.keys(EDGE_KINDS).join(', ') + ', or define it in edgeStyles)');
      var key = e.from + '>' + e.to + ':' + (e.kind === 'requires' || !e.kind ? 'unlocks' : e.kind);
      if (seen[key]) warn(p, 'duplicate edge ' + key); seen[key] = 1;
      if (e.orGroup != null && (typeof e.orGroup !== 'string' || !e.orGroup)) err(p + '.orGroup', 'must be a non-empty string (name of the alternative group)');
    });
    // alternative (OR) groups: every group needs at least two incoming edges of the same target
    var org = {};
    (doc.edges || []).forEach(function (e, i) { if (isObj(e) && typeof e.orGroup === 'string' && e.orGroup) (org[e.orGroup] = org[e.orGroup] || []).push({ e: e, i: i }); });
    Object.keys(org).forEach(function (g) {
      var es = org[g];
      if (es.length < 2) warn('edges[' + es[0].i + '].orGroup', 'alternative group "' + g + '" has only one edge (an OR alternative needs at least two)');
      var tos = {}; es.forEach(function (x) { tos[x.e.to] = 1; });
      if (Object.keys(tos).length > 1) warn('edges[' + es[0].i + '].orGroup', 'alternative group "' + g + '" mixes different targets (' + Object.keys(tos).join(', ') + '); alternatives of one requirement share the same target');
    });
    var tl = doc.techLevels;
    if (tl && tl.levels) tl.levels.forEach(function (l, i) {
      var p = 'techLevels.levels[' + i + ']';
      if (!l.name) warn(p, 'has no name');
      if (l.rowSpan != null && (!(l.rowSpan >= 1) || Math.floor(l.rowSpan) !== l.rowSpan)) err(p + '.rowSpan', 'must be an integer >= 1');
    });
    // overlapping nodes (same cells)
    var nodes = (doc.nodes || []).filter(isObj);
    for (var a = 0; a < nodes.length; a++) for (var b2 = a + 1; b2 < nodes.length; b2++) {
      var A = nodes[a], B = nodes[b2];
      var aw = A.w || 1, ah = A.h || 1, bw = B.w || 1, bh = B.h || 1;
      if (A.col < B.col + bw - 0.02 && B.col < A.col + aw - 0.02 && A.row < B.row + bh - 0.02 && B.row < A.row + ah - 0.02)
        err('nodes', '"' + A.id + '" and "' + B.id + '" overlap on the grid');
    }
    if (legacy) warnings.push('edges: ' + legacy + ' connection(s) use the old kind "requires" (or no kind); they are converted to "unlocks" on load (same direction)');
    return { ok: errors.length === 0, errors: errors, warnings: warnings };
  }

  function themeOf(doc) {
    var t = doc.theme || {};
    var base = PRESETS[legacyName(t.preset, LEGACY_PRESETS)] || PRESETS.medieval;
    var th = merge(base, { colors: t.colors || {}, fonts: t.fonts || {} });
    if (t.frame) th.frame = (doc.frames && doc.frames[t.frame]) ? t.frame : legacyName(t.frame, LEGACY_PRESETS);
    if (t.frameWidth) th.frameWidth = t.frameWidth;
    if (t.shape && SHAPES.indexOf(t.shape) >= 0) th.shape = t.shape;
    return th;
  }
  function frameDef(doc, id) {
    if (id && !(doc.frames && doc.frames[id])) id = legacyName(id, LEGACY_PRESETS);
    var f = (doc.frames && doc.frames[id]) || BUILTIN_FRAMES[id];
    if (!f) return null;
    var src = f.src;
    if (BUILTIN_FRAMES[id] && !(doc.frames && doc.frames[id]) && ASSETS.frames[id]) src = ASSETS.frames[id];
    return { src: src, slice: num(f.slice, 80), repeat: f.repeat || 'round', fillInset: num(f.fillInset, 0.5),
             size: f.size || null, width: f.width || null, tileScale: num(f.tileScale, 1.0) };
  }
  function edgeStyle(doc, kind, th) {
    var base = EDGE_KINDS[kind] || EDGE_KINDS.custom;
    var st = merge(base, (doc.edgeStyles || {})[kind] || {});
    if (!st.color) st.color = (th.colors.edges || {})[kind] || (th.colors.edges || {}).custom || '#ccc';
    return st;
  }


  // ------------------------------------------------------------------ text measuring
  var _ctx = null, _measureCache = {};
  function fontCss(family, size, weight, italic) {
    return (italic ? 'italic ' : '') + (weight || 400) + ' ' + size + 'px "' + family + '", "Segoe UI", Arial, sans-serif';
  }
  function measure(text, font) {
    var k = font + '|' + text;
    if (_measureCache[k] != null) return _measureCache[k];
    if (!_ctx) {
      if (typeof document === 'undefined') return text.length * parseFloat(font.match(/(\d+(?:\.\d+)?)px/)[1]) * 0.55;
      _ctx = document.createElement('canvas').getContext('2d');
    }
    _ctx.font = font;
    return (_measureCache[k] = _ctx.measureText(text).width);
  }
  function clearMeasureCache() { _measureCache = {}; }
  /** wrap text into lines of at most maxW px; returns {lines, truncated} */
  function wrap(text, maxW, font, maxLines) {
    var out = [], truncated = false;
    String(text == null ? '' : text).split('\n').forEach(function (para) {
      var words = para.split(/\s+/).filter(Boolean), cur = '';
      if (!words.length) { out.push(''); return; }
      words.forEach(function (w) {
        var t = cur ? cur + ' ' + w : w;
        if (measure(t, font) <= maxW || !cur) {
          // hard-break a single word that is too long
          if (!cur && measure(w, font) > maxW) {
            var part = '';
            for (var i = 0; i < w.length; i++) {
              if (measure(part + w[i] + '-', font) > maxW && part) { out.push(part + '-'); part = ''; }
              part += w[i];
            }
            cur = part;
          } else cur = t;
        } else { out.push(cur); cur = w; }
      });
      if (cur) out.push(cur);
    });
    if (maxLines && out.length > maxLines) {
      truncated = true;
      out = out.slice(0, maxLines);
      var last = out[maxLines - 1];
      while (last.length && measure(last + '…', font) > maxW) last = last.slice(0, -1);
      out[maxLines - 1] = last.replace(/\s+$/, '') + '…';
    }
    return { lines: out, truncated: truncated };
  }

  // ------------------------------------------------------------------ frames (natural sizes)
  var _frameSize = {};
  function prepare(doc) {
    // resolves when every frame image used by the document has a known natural size and fonts are loaded
    var ids = Object.keys(Object.assign({}, BUILTIN_FRAMES, doc.frames || {}));
    var jobs = ids.map(function (id) {
      var f = frameDef(doc, id);
      if (!f) return Promise.resolve();
      if (f.size) { _frameSize[f.src] = f.size; return Promise.resolve(); }
      if (_frameSize[f.src]) return Promise.resolve();
      if (typeof Image === 'undefined') { _frameSize[f.src] = [256, 256]; return Promise.resolve(); }
      return new Promise(function (res) {
        var im = new Image();
        im.onload = function () { _frameSize[f.src] = [im.naturalWidth || 256, im.naturalHeight || 256]; res(); };
        im.onerror = function () { _frameSize[f.src] = [256, 256]; res(); };
        im.src = f.src;
      });
    });
    jobs.push(loadFonts(doc));
    return Promise.all(jobs).then(function () { clearMeasureCache(); });
  }
  var FONT_FILES = {
    'Cinzel Decorative': [{ file: 'CinzelDecorative-Bold.ttf', weight: '400 900' }],
    'Alegreya Sans': [{ file: 'AlegreyaSans-Regular.ttf', weight: '400' }, { file: 'AlegreyaSans-Bold.ttf', weight: '700' }],
    'Marcellus': [{ file: 'Marcellus-Regular.ttf', weight: '400 900' }],
    'Philosopher': [{ file: 'Philosopher-Regular.ttf', weight: '400' }, { file: 'Philosopher-Bold.ttf', weight: '700' }],
    'Orbitron': [{ file: 'Orbitron-Variable.ttf', weight: '400 900' }],
    'Exo 2': [{ file: 'Exo2-Variable.ttf', weight: '100 900' }],
    'Pirata One': [{ file: 'PirataOne-Regular.ttf', weight: '400 900' }],
    'Cormorant Garamond': [{ file: 'CormorantGaramond-Variable.ttf', weight: '300 700' }],
    'Metal Mania': [{ file: 'MetalMania-Regular.ttf', weight: '400 900' }],
    'Cinzel': [{ file: 'Cinzel-Variable.ttf', weight: '400 900' }],
    'Comfortaa': [{ file: 'Comfortaa-Variable.ttf', weight: '300 700' }],
    'Quicksand': [{ file: 'Quicksand-Variable.ttf', weight: '300 700' }],
    'Zilla Slab': [{ file: 'ZillaSlab-Regular.ttf', weight: '400' }, { file: 'ZillaSlab-Bold.ttf', weight: '700' }]
  };
  var _fontsLoaded = {};
  var assetBase = '';
  function setAssetBase(b) { assetBase = b || ''; }
  function fontSrc(file) { return ASSETS.fonts[file] || (assetBase + 'assets/fonts/' + file); }
  function loadFonts(doc) {
    if (typeof document === 'undefined' || typeof FontFace === 'undefined') return Promise.resolve();
    var th = themeOf(doc);
    var fams = [th.fonts.title, th.fonts.body];
    var jobs = [];
    fams.forEach(function (fam) {
      (FONT_FILES[fam] || []).forEach(function (ff) {
        var k = fam + ff.file;
        if (_fontsLoaded[k]) { jobs.push(_fontsLoaded[k]); return; }
        var face = new FontFace(fam, 'url("' + fontSrc(ff.file) + '")', { weight: ff.weight });
        _fontsLoaded[k] = face.load().then(function (f) { document.fonts.add(f); }).catch(function () {});
        jobs.push(_fontsLoaded[k]);
      });
    });
    return Promise.all(jobs);
  }

  // ------------------------------------------------------------------ layout
  var MARGIN = 40;
  function computeLayout(doc, th) {
    var g = doc.grid, tl = doc.techLevels;
    var cw = g.colWidth, rh = g.rowHeight, gx = g.gapX, gy = g.gapY;
    var showTL = !!(tl.show && tl.levels.length);
    var tlW = showTL ? tl.width : 0;
    var titleH = doc.title && doc.title.text ? doc.title.height : 0;
    var ox = MARGIN + (showTL ? tlW + gx : gx / 2);
    var oy = MARGIN + (titleH ? titleH + 26 : 0) + gy / 2;
    function cx(c) { return ox + c * (cw + gx); }
    function cy(r) { return oy + r * (rh + gy); }
    function rectOf(it, hPx) {
      var w = it.w || 1, h = it.h || 1;
      return { x: cx(it.col), y: cy(it.row), w: cw * w + gx * (w - 1), h: hPx != null ? hPx : rh * h + gy * (h - 1) };
    }
    var L = { cell: { cw: cw, rh: rh, gx: gx, gy: gy, ox: ox, oy: oy }, cx: cx, cy: cy, nodes: {}, boxes: {}, groups: {}, levels: [], warnings: [] };
    var maxR = 0, maxB = 0, maxRow = 0, maxCol = 0;
    doc.nodes.forEach(function (n) {
      var r = rectOf(n); L.nodes[n.id] = r;
      maxR = Math.max(maxR, r.x + r.w); maxB = Math.max(maxB, r.y + r.h);
      maxRow = Math.max(maxRow, n.row + (n.h || 1)); maxCol = Math.max(maxCol, n.col + (n.w || 1));
    });
    doc.boxes.forEach(function (b) {
      var wpx = cw * (b.w || 1) + gx * ((b.w || 1) - 1);
      var hpx = b.h === 'auto' || b.h == null ? boxAutoHeight(doc, th, b, wpx) : null;
      var r = rectOf(b, hpx); L.boxes[b.id] = r;
      maxR = Math.max(maxR, r.x + r.w); maxB = Math.max(maxB, r.y + r.h);
      maxRow = Math.max(maxRow, b.row + Math.ceil((r.h + gy) / (rh + gy))); maxCol = Math.max(maxCol, b.col + (b.w || 1));
    });
    (doc.groups || []).forEach(function (g) {
      var r = rectOf(g); L.groups[g.id] = r;
      maxR = Math.max(maxR, r.x + r.w + gx / 2); maxB = Math.max(maxB, r.y + r.h + gy / 2);
      maxRow = Math.max(maxRow, g.row + (g.h || 1)); maxCol = Math.max(maxCol, g.col + (g.w || 1));
    });
    // endpoints of connections: nodes and group frames
    L.ends = Object.assign({}, L.nodes, L.groups);
    // tech levels: each level spans rowSpan grid rows
    if (showTL) {
      var r0 = 0;
      tl.levels.forEach(function (lv, i) {
        var span = Math.max(1, Math.floor(lv.rowSpan || 1));
        var y0 = cy(r0) - gy / 2, y1 = cy(r0 + span) - gy / 2;
        L.levels.push({ index: i, id: lv.id, name: lv.name, color: lv.color, row: r0, rowSpan: span, x: MARGIN, y: y0, w: tlW, h: y1 - y0 });
        r0 += span;
      });
      maxB = Math.max(maxB, cy(r0) - gy / 2);
      maxRow = Math.max(maxRow, r0);
    }
    L.rows = Math.max(1, Math.ceil(maxRow));
    L.cols = Math.max(1, Math.ceil(maxCol));
    var right = Math.max(maxR + gx / 2, cx(L.cols) - gx / 2);
    // title width
    var titleNeed = 0;
    if (titleH) {
      var tf = fontCss(th.fonts.title, titleFontSize(doc), 700);
      titleNeed = measure(doc.title.text, tf) + (doc.title.emblem ? titleH : 0) + (doc.titleIcon ? titleH : 0) + 2 * th.titleFrameWidth + 80;
      if (doc.title.subtitle) titleNeed = Math.max(titleNeed, measure(doc.title.subtitle, fontCss(th.fonts.body, 18, 400)) + 2 * th.titleFrameWidth + 80);
    }
    L.W = Math.ceil(Math.max(right + MARGIN, MARGIN * 2 + titleNeed, 480));
    L.H = Math.ceil(Math.max(maxB + gy / 2, oy + rh) + MARGIN);
    L.title = titleH ? { x: MARGIN, y: MARGIN, w: L.W - 2 * MARGIN, h: titleH } : null;
    L.treeLeft = ox - gx / 2;
    L.treeRight = L.W - MARGIN;
    // gutters (lines midway between cells) for edge routing
    L.hGutters = []; for (var k = 0; k <= L.rows; k++) L.hGutters.push(cy(k) - gy / 2);
    L.vGutters = []; for (var c = 0; c <= L.cols; c++) L.vGutters.push(cx(c) - gx / 2);
    return L;
  }
  function titleFontSize(doc) { return Math.max(24, Math.min(64, Math.round((doc.title.height || 118) * 0.36))); }

  // ------------------------------------------------------------------ edge routing (orthogonal channel router)
  function routeEdges(doc, L) {
    var obstacles = [];
    Object.keys(L.nodes).forEach(function (id) { obstacles.push({ id: id, r: L.nodes[id] }); });
    Object.keys(L.boxes).forEach(function (id) { obstacles.push({ id: id, r: L.boxes[id] }); });
    var PADO = 4;
    function clearV(x, y1, y2, ex) {
      var lo = Math.min(y1, y2), hi = Math.max(y1, y2);
      return !obstacles.some(function (o) {
        if (ex.indexOf(o.id) >= 0) return false;
        var r = o.r; return x > r.x - PADO && x < r.x + r.w + PADO && hi > r.y - PADO && lo < r.y + r.h + PADO;
      });
    }
    function clearH(y, x1, x2, ex) {
      var lo = Math.min(x1, x2), hi = Math.max(x1, x2);
      return !obstacles.some(function (o) {
        if (ex.indexOf(o.id) >= 0) return false;
        var r = o.r; return y > r.y - PADO && y < r.y + r.h + PADO && hi > r.x - PADO && lo < r.x + r.w + PADO;
      });
    }
    function gutterBelow(y) { for (var i = 0; i < L.hGutters.length; i++) if (L.hGutters[i] >= y - 0.5) return i; return -1; }
    function gutterAbove(y) { for (var i = L.hGutters.length - 1; i >= 0; i--) if (L.hGutters[i] <= y + 0.5) return i; return -1; }
    function vRightOf(x) { for (var i = 0; i < L.vGutters.length; i++) if (L.vGutters[i] >= x - 0.5) return i; return L.vGutters.length - 1; }
    function vLeftOf(x) { for (var i = L.vGutters.length - 1; i >= 0; i--) if (L.vGutters[i] <= x + 0.5) return i; return 0; }
    function hy(i, fallback) { return i >= 0 ? L.hGutters[i] : fallback; }

    var routes = [];
    // member nodes of group frames: a connection between a group and one of its own members is skipped
    var memberOf = {};
    (doc.groups || []).forEach(function (g) { memberOf[g.id] = {}; (g.members || []).forEach(function (m) { memberOf[g.id][m] = 1; }); });
    function isMember(gid, nid) { return !!(memberOf[gid] && memberOf[gid][nid]); }
    doc.edges.forEach(function (e, idx) {
      var S = L.ends[e.from], T = L.ends[e.to];
      if (!S || !T || e.from === e.to) return;
      var sG = !!L.groups[e.from], tG = !!L.groups[e.to];
      if (isMember(e.from, e.to) || isMember(e.to, e.from)) { L.warnings.push('edge ' + e.from + ' -> ' + e.to + ': connects a group frame with one of its own members, skipped'); return; }
      var side;
      if (sG || tG) {
        // group frames: the line ends on the frame border. Pick the facing sides from the centre offset.
        var scx = S.x + S.w / 2, scy = S.y + S.h / 2, tcx = T.x + T.w / 2, tcy = T.y + T.h / 2;
        var ddx = tcx - scx, ddy = tcy - scy;
        var sepV = T.y >= S.y + S.h - 1 || S.y >= T.y + T.h - 1, sepH = T.x >= S.x + S.w - 1 || S.x >= T.x + T.w - 1;
        var vert = sepV && (!sepH || Math.abs(ddy) / Math.max(1, S.h + T.h) >= Math.abs(ddx) / Math.max(1, S.w + T.w));
        if (vert) side = ddy >= 0 ? 'down' : 'up';
        else if (sepH) side = ddx >= 0 ? 'right' : 'left';
        else side = Math.abs(ddy) >= Math.abs(ddx) ? (ddy >= 0 ? 'down' : 'up') : (ddx >= 0 ? 'right' : 'left');
        routes.push({ e: e, idx: (e._ttmIndex != null ? e._ttmIndex : idx), S: S, T: T, side: side, sG: sG, tG: tG });
        return;
      }
      if (T.y >= S.y + S.h - 1) side = 'down';
      else if (S.y >= T.y + T.h - 1) side = 'up';
      else {
        // same row band: straight side-to-side only when nothing sits in between, otherwise loop underneath
        var yMid = (Math.max(S.y, T.y) + Math.min(S.y + S.h, T.y + T.h)) / 2, exs = [e.from, e.to];
        if (T.x >= S.x + S.w - 1) side = clearH(yMid, S.x + S.w, T.x, exs) ? 'right' : 'under';
        else if (S.x >= T.x + T.w - 1) side = clearH(yMid, T.x + T.w, S.x, exs) ? 'left' : 'under';
        else side = 'down';
      }
      routes.push({ e: e, idx: (e._ttmIndex != null ? e._ttmIndex : idx), S: S, T: T, side: side });
    });
    // ---- ports: spread distinct edge groups along each node side
    var sides = {};
    function addPort(node, sd, key, other, rt, end) {
      var k = node + '|' + sd; (sides[k] = sides[k] || { node: node, side: sd, groups: {} });
      var gr = sides[k].groups[key] = sides[k].groups[key] || { key: key, others: [], members: [] };
      gr.others.push(other); gr.members.push({ rt: rt, end: end });
    }
    routes.forEach(function (rt) {
      var S = rt.S, T = rt.T, sS, sT;
      if (rt.side === 'down') { sS = 'bottom'; sT = 'top'; }
      else if (rt.side === 'up') { sS = 'top'; sT = 'bottom'; }
      else if (rt.side === 'under') { sS = 'bottom'; sT = 'bottom'; }
      else if (rt.side === 'right') { sS = 'right'; sT = 'left'; }
      else { sS = 'left'; sT = 'right'; }
      var horizSide = rt.side === 'down' || rt.side === 'up' || rt.side === 'under';
      var orK = rt.e.orGroup ? ':' + rt.e.orGroup : '';
      rt.bundleKey = rt.e.from + '|' + (rt.e.kind || 'unlocks') + '|' + (rt.e.orGroup || '');
      addPort(rt.e.from, sS, 'out:' + rt.e.kind + orK, horizSide ? T.x + T.w / 2 : T.y + T.h / 2, rt, 'P0');
      // r7: keep distinct source bundles on distinct incoming ports (sorted by source pos) so arrowheads & trunks never overlap
      addPort(rt.e.to, sT, 'in:' + rt.e.kind + ':' + rt.e.from + orK, horizSide ? S.x + S.w / 2 : S.y + S.h / 2, rt, 'P1');
    });
    Object.keys(sides).forEach(function (k) {
      var sd = sides[k], R = L.ends[sd.node];
      var groups = Object.keys(sd.groups).map(function (g) {
        var gr = sd.groups[g]; gr.avg = gr.others.reduce(function (a, b) { return a + b; }, 0) / gr.others.length; return gr;
      }).sort(function (a, b) { return a.avg - b.avg; });
      var n = groups.length;
      groups.forEach(function (gr, i) {
        var p;
        if (sd.side === 'top' || sd.side === 'bottom') {
          var a = R.x + R.w * 0.2, b = R.x + R.w * 0.8;
          var x = n === 1 ? R.x + R.w / 2 : a + (b - a) * i / (n - 1);
          p = { x: x, y: sd.side === 'top' ? R.y : R.y + R.h };
        } else {
          var a2 = R.y + R.h * 0.3, b2 = R.y + R.h * 0.7;
          var y = n === 1 ? R.y + R.h / 2 : a2 + (b2 - a2) * i / (n - 1);
          p = { x: sd.side === 'left' ? R.x : R.x + R.w, y: y };
        }
        gr.members.forEach(function (m) { m.rt[m.end] = { x: p.x, y: p.y }; });
      });
    });
    // ---- plan each route: list of coordinates alternating between axes
    routes.forEach(function (rt) {
      var S = rt.S, T = rt.T, P0 = rt.P0, P1 = rt.P1, ex = [rt.e.from, rt.e.to];
      var orK2 = rt.e.orGroup ? ':' + rt.e.orGroup : '';
      // r7: bundle strictly by (source, kind, orGroup) — never merge lines from different origins onto one lane
      var src = 'src:' + rt.e.from + ':' + rt.e.kind + orK2, dst = src;
      function H(i, share) { return { v: L.hGutters[i], key: 'H' + i, share: share, lane: true, width: L.cell.gy }; }
      function V(i, share) { return { v: L.vGutters[i], key: 'V' + i, share: share, lane: true, width: L.cell.gx }; }
      function F(v) { return { v: v, fixed: true }; }
      function bestV(y1, y2, xa, xb) {
        var best = -1, bd = 1e9;
        L.vGutters.forEach(function (x, i) {
          if (!clearV(x, y1, y2, ex)) return;
          var d = Math.abs(x - xa) + Math.abs(x - xb);
          if (d < bd) { bd = d; best = i; }
        });
        return best;
      }
      if (rt.side === 'under') {
        rt.first = 'v';
        var iB0 = gutterBelow(Math.max(S.y + S.h, T.y + T.h));
        if (iB0 < 0) { rt.coords = [{ v: Math.max(S.y + S.h, T.y + T.h) + L.cell.gy / 2 }, F(P1.x)]; return; }
        rt.coords = [H(iB0, src), F(P1.x)];
        return;
      }
      if (rt.side === 'down' || rt.side === 'up') {
        var down = rt.side === 'down';
        rt.first = 'v';
        var iS = down ? gutterBelow(S.y + S.h) : gutterAbove(S.y);
        var iT = down ? gutterAbove(T.y) : gutterBelow(T.y + T.h);
        var sEdge = down ? S.y + S.h : S.y, tEdge = down ? T.y : T.y + T.h;
        if (iS < 0 || iT < 0) { rt.coords = [{ v: (sEdge + tEdge) / 2 }, F(P1.x)]; return; }
        var gS = L.hGutters[iS], gT = L.hGutters[iT];
        if (Math.abs(P0.x - P1.x) < 0.5 && clearV(P0.x, sEdge, tEdge, ex)) rt.coords = [];
        else if (iS === iT) rt.coords = [H(iS, src), F(P1.x)];
        else if (clearV(P1.x, gS, tEdge, ex) && clearH(gS, P0.x, P1.x, ex)) rt.coords = [H(iS, src), F(P1.x)];
        else if (clearV(P0.x, sEdge, gT, ex) && clearH(gT, P0.x, P1.x, ex)) rt.coords = [H(iT, dst), F(P1.x)];
        else {
          var vk = bestV(gS, gT, P0.x, P1.x);
          if (vk < 0) { vk = vRightOf(Math.max(S.x + S.w, T.x + T.w)); L.warnings.push('edge ' + rt.e.from + ' -> ' + rt.e.to + ': no free vertical channel'); }
          rt.coords = [H(iS, src), V(vk, src), H(iT, dst), F(P1.x)];
        }
      } else {
        var right = rt.side === 'right';
        rt.first = 'h';
        var sX = right ? S.x + S.w : S.x, tX = right ? T.x : T.x + T.w;
        if (Math.abs(P0.y - P1.y) < 0.5 && clearH(P0.y, sX, tX, ex)) { rt.coords = []; return; }
        var cands = [];
        L.vGutters.forEach(function (x, i) { if (x > Math.min(sX, tX) && x < Math.max(sX, tX) && clearH(P0.y, sX, x, ex) && clearV(x, P0.y, P1.y, ex) && clearH(P1.y, x, tX, ex)) cands.push(i); });
        if (cands.length) { rt.coords = [V(cands[0], src), F(P1.y)]; return; }
        var vS = right ? vRightOf(sX) : vLeftOf(sX), vT = right ? vLeftOf(tX) : vRightOf(tX);
        var iB = gutterBelow(Math.max(S.y + S.h, T.y + T.h));
        if (iB < 0) iB = L.hGutters.length - 1;
        rt.coords = [V(vS, src), H(iB, src), V(vT, dst), F(P1.y)];
      }
    });
    // ---- lane assignment per channel (same-source / same-target groups share a lane = bus look)
    function pts(rt) {
      var p = [{ x: rt.P0.x, y: rt.P0.y }], cur = { x: rt.P0.x, y: rt.P0.y };
      rt.coords.forEach(function (c, i) {
        var axisY = rt.first === 'v' ? i % 2 === 0 : i % 2 === 1;
        cur = axisY ? { x: cur.x, y: c.v } : { x: c.v, y: cur.y };
        p.push(cur);
      });
      p.push({ x: rt.P1.x, y: rt.P1.y });
      return p;
    }
    var tracks = {};
    routes.forEach(function (rt) {
      var p = pts(rt);
      rt.coords.forEach(function (c, i) {
        if (!c.lane) return;
        var a = p[i + 1], b = p[i + 2];
        var axisY = rt.first === 'v' ? i % 2 === 0 : i % 2 === 1;
        var lo = axisY ? Math.min(a.x, b.x) : Math.min(a.y, b.y), hi = axisY ? Math.max(a.x, b.x) : Math.max(a.y, b.y);
        var t = tracks[c.key] = tracks[c.key] || { width: c.width, items: {} };
        var it = t.items[c.share] = t.items[c.share] || { lo: lo, hi: hi, coords: [] };
        it.lo = Math.min(it.lo, lo); it.hi = Math.max(it.hi, hi); it.coords.push(c);
      });
    });
    Object.keys(tracks).forEach(function (k) {
      var t = tracks[k], items = Object.keys(t.items).map(function (s) { return t.items[s]; }).sort(function (a, b) { return a.lo - b.lo || a.hi - b.hi; });
      var laneEnds = [];
      items.forEach(function (it) {
        var l = 0; while (l < laneEnds.length && laneEnds[l] > it.lo - 12) l++;
        laneEnds[l] = it.hi; it.lane = l;
      });
      var n = laneEnds.length, usable = Math.max(10, t.width - 14);
      var sp = n > 1 ? Math.min(10, usable / (n - 1)) : 0;
      if (n > 1 && sp < 4) L.warnings.push('channel ' + k + ' is crowded (' + n + ' lanes): increase grid gap');
      items.forEach(function (it) { var off = (it.lane - (n - 1) / 2) * sp; it.coords.forEach(function (c) { c.v += off; }); });
    });
    routes.forEach(function (rt) { rt.points = simplify(pts(rt)); });
    // r7: separate any remaining collinear vertical overlaps (> 8 px) between DIFFERENT bundles
    // by nudging the endpoint/leg x slightly within the node's top/bottom edge (strictly orthogonal).
    var vGroups = {};
    function vSegs() {
      var list = [];
      routes.forEach(function (rt) {
        var bk = rt.bundleKey || (rt.e.from + '|' + (rt.e.kind || 'unlocks') + '|' + (rt.e.orGroup || ''));
        for (var i = 0; i < rt.points.length - 1; i++) {
          var a = rt.points[i], b = rt.points[i + 1];
          if (Math.abs(a.x - b.x) < 0.5 && Math.abs(a.y - b.y) > 8) {
            list.push({ rt: rt, bk: bk, i: i, x: (a.x + b.x) / 2, lo: Math.min(a.y, b.y), hi: Math.max(a.y, b.y) });
          }
        }
      });
      return list;
    }
    var byBk = {};
    routes.forEach(function (rt) {
      var bk = rt.bundleKey || (rt.e.from + '|' + (rt.e.kind || 'unlocks') + '|' + (rt.e.orGroup || ''));
      (byBk[bk] = byBk[bk] || []).push(rt);
    });
    for (var pass = 0; pass < 3; pass++) {
      var vs = vSegs(), moved = false;
      for (var vi = 0; vi < vs.length; vi++) {
        for (var vj = vi + 1; vj < vs.length; vj++) {
          var A = vs[vi], B = vs[vj];
          if (A.bk === B.bk) continue;
          if (Math.abs(A.x - B.x) < 3 && Math.min(A.hi, B.hi) - Math.max(A.lo, B.lo) > 8) {
            // Pick the segment attached to P0 or P1 of B and nudge ALL routes of B that share that exact x at that endpoint!
            var tgt = (B.i === 0 || B.i === B.rt.points.length - 2) ? B : A;
            var otherX = (tgt === B) ? A.x : B.x;
            var isStart = (tgt.i === 0), isEnd = (tgt.i === tgt.rt.points.length - 2);
            if (!isStart && !isEnd) continue;
            var nodeId = isStart ? tgt.rt.e.from : tgt.rt.e.to;
            var NR = L.ends[nodeId];
            if (!NR) continue;
            var shift = (tgt.x <= otherX) ? -9 : 9;
            // Try alternating shifts that stay within the node box and move away from otherX
            var cand = [tgt.x + 10, tgt.x - 10, tgt.x + 18, tgt.x - 18, tgt.x + 26, tgt.x - 26].find(function (nx) {
              if (nx < NR.x + 14 || nx > NR.x + NR.w - 14) return false;
              return vs.every(function (s) {
                if (s.bk === tgt.bk) return true;
                if (Math.min(s.hi, tgt.hi) - Math.max(s.lo, tgt.lo) <= 8) return true;
                return Math.abs(s.x - nx) >= 5;
              });
            });
            if (cand != null) {
              var oldX = tgt.x, dx = cand - oldX;
              // Move the matching endpoint x on ALL routes in tgt.bk that share (isStart/isEnd, oldX)
              byBk[tgt.bk].forEach(function (r2) {
                var p = r2.points;
                if (isStart && p.length >= 2 && Math.abs(p[0].x - oldX) < 1 && Math.abs(p[1].x - oldX) < 1 && Math.abs(p[0].y - tgt.rt.points[0].y) < 1) {
                  p[0].x = cand; p[1].x = cand;
                } else if (isEnd && p.length >= 2 && Math.abs(p[p.length - 1].x - oldX) < 1 && Math.abs(p[p.length - 2].x - oldX) < 1 && Math.abs(p[p.length - 1].y - tgt.rt.points[tgt.rt.points.length - 1].y) < 1) {
                  p[p.length - 1].x = cand; p[p.length - 2].x = cand;
                }
              });
              moved = true;
              break;
            }
          }
        }
        if (moved) break;
      }
      if (!moved) break;
    }
    return routes;
  }
  function simplify(p) {
    var out = [p[0]];
    for (var i = 1; i < p.length; i++) {
      var a = out[out.length - 1], b = p[i];
      if (Math.abs(a.x - b.x) < 0.01 && Math.abs(a.y - b.y) < 0.01) continue;
      if (out.length >= 2) {
        var z = out[out.length - 2];
        if ((Math.abs(z.x - a.x) < 0.01 && Math.abs(a.x - b.x) < 0.01) || (Math.abs(z.y - a.y) < 0.01 && Math.abs(a.y - b.y) < 0.01)) { out[out.length - 1] = b; continue; }
      }
      out.push(b);
    }
    return out;
  }


  // ------------------------------------------------------------------ SVG rendering
  function hexToRgb(h) {
    h = String(h || '#000').trim();
    var m = h.match(/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i);
    if (!m) { var mm = h.match(/rgba?\(([^)]+)\)/); if (mm) { var p = mm[1].split(',').map(parseFloat); return p.slice(0, 3); } return [0, 0, 0]; }
    var s = m[1]; if (s.length === 3) s = s.split('').map(function (c) { return c + c; }).join('');
    return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
  }
  function mix(a, b, t) {
    var A = hexToRgb(a), B = hexToRgb(b);
    return 'rgb(' + A.map(function (v, i) { return Math.round(v * (1 - t) + B[i] * t); }).join(',') + ')';
  }
  function safeId(s) { return String(s).replace(/[^A-Za-z0-9_-]/g, '_'); }
  function f1(v) { return Math.round(v * 100) / 100; }

  function Ctx(doc, th, opts) {
    this.doc = doc; this.th = th; this.opts = opts || {}; this.defs = []; this.frameDefs = {}; this.warnings = []; this.n = 0;
  }
  Ctx.prototype.frameRef = function (id) {
    var f = frameDef(this.doc, id);
    if (!f) return null;
    if (!this.frameDefs[id]) {
      var sz = f.size || _frameSize[f.src] || [256, 256];
      var rid = 'ttm-f-' + safeId(id);
      this.defs.push('<image id="' + rid + '" width="' + sz[0] + '" height="' + sz[1] + '" preserveAspectRatio="none" href="' + esc(f.src) + '"/>');
      this.frameDefs[id] = { ref: rid, size: sz, f: f };
    }
    return this.frameDefs[id];
  };
  /** true 9-slice: corners unscaled (only scaled to the border width), edges tiled ('round') or stretched */
  Ctx.prototype.nineSlice = function (id, x, y, w, h, bw) {
    var fr = this.frameRef(id);
    if (!fr) return '';
    var iw = fr.size[0], ih = fr.size[1], s = Math.min(fr.f.slice, iw / 2 - 1, ih / 2 - 1);
    bw = Math.min(bw, w / 2, h / 2);
    var out = [], ref = fr.ref, ov = 0.35;
    function piece(sx, sy, sw, sh, dx, dy, dw, dh) {
      if (dw <= 0 || dh <= 0 || sw <= 0 || sh <= 0) return;
      out.push('<svg x="' + f1(dx) + '" y="' + f1(dy) + '" width="' + f1(dw + ov) + '" height="' + f1(dh + ov) + '" viewBox="' + f1(sx) + ' ' + f1(sy) + ' ' + f1(sw) + ' ' + f1(sh) + '" preserveAspectRatio="none" overflow="hidden"><use href="#' + ref + '"/></svg>');
    }
    var scale = bw / s;
    var ts = num(fr.f.tileScale, 1.0);
    function edge(horizontal, sx, sy, sLen, dx, dy, dLen) {
      var n = fr.f.repeat === 'stretch' ? 1 : Math.max(1, Math.round(dLen / (sLen * scale * ts)));
      var step = dLen / n;
      for (var i = 0; i < n; i++) {
        if (horizontal) piece(sx, sy, sLen, s, dx + i * step, dy, step, bw);
        else piece(sx, sy, s, sLen, dx, dy + i * step, bw, step);
      }
    }
    piece(0, 0, s, s, x, y, bw, bw);
    piece(iw - s, 0, s, s, x + w - bw, y, bw, bw);
    piece(0, ih - s, s, s, x, y + h - bw, bw, bw);
    piece(iw - s, ih - s, s, s, x + w - bw, y + h - bw, bw, bw);
    edge(true, s, 0, iw - 2 * s, x + bw, y, w - 2 * bw);
    edge(true, s, ih - s, iw - 2 * s, x + bw, y + h - bw, w - 2 * bw);
    edge(false, 0, s, ih - 2 * s, x, y + bw, h - 2 * bw);
    edge(false, iw - s, s, ih - 2 * s, x + w - bw, y + bw, h - 2 * bw);
    return '<g class="ttm-frame">' + out.join('') + '</g>';
  };
  Ctx.prototype.text = function (x, y, s, o) {
    o = o || {};
    var a = '<text x="' + f1(x) + '" y="' + f1(y) + '" font-family="' + esc("'" + o.family + "'") + ', sans-serif" font-size="' + f1(o.size) + '"' +
      (o.weight ? ' font-weight="' + o.weight + '"' : '') + (o.italic ? ' font-style="italic"' : '') +
      (o.anchor ? ' text-anchor="' + o.anchor + '"' : '') + (o.spacing ? ' letter-spacing="' + o.spacing + '"' : '') +
      ' fill="' + esc(o.fill || '#fff') + '"' + (o.opacity != null ? ' opacity="' + o.opacity + '"' : '') + '>' + esc(s) + '</text>';
    return a;
  };

  function shapePoints(type, cx, cy, s) {
    var h = s / 2, p = [];
    if (type === 'building') {
      var c = s * 0.2;
      p = [[cx - h + c, cy - h], [cx + h - c, cy - h], [cx + h, cy - h + c], [cx + h, cy + h - c], [cx + h - c, cy + h], [cx - h + c, cy + h], [cx - h, cy + h - c], [cx - h, cy - h + c]];
    } else if (type === 'ability') {
      for (var i = 0; i < 6; i++) { var a = Math.PI / 180 * (60 * i - 90); p.push([cx + Math.cos(a) * h, cy + Math.sin(a) * h]); }
    }
    return p;
  }
  function shapeSVG(type, cx, cy, s, attrs, badgeStyle) {
    if (badgeStyle) return themedBadgePath(badgeStyle, type, cx, cy, s) + ' ' + attrs + '/>';
    if (type === 'unit') return '<circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(s / 2) + '" ' + attrs + '/>';
    return '<polygon points="' + shapePoints(type, cx, cy, s).map(function (q) { return f1(q[0]) + ',' + f1(q[1]); }).join(' ') + '" ' + attrs + '/>';
  }
  function initials(name) {
    var w = String(name || '?').replace(/[()]/g, '').split(/[\s\-]+/).filter(Boolean);
    return ((w[0] || '?')[0] + (w.length > 1 ? w[1][0] : (w[0][1] || ''))).toUpperCase();
  }
  /** icon with the type's own shape: building = chamfered square, unit = round crest, ability = hexagon medallion */
  Ctx.prototype.icon = function (n, cx, cy, s, color) {
    var th = this.th, bs = th.badgeStyle || '', id = 'ttm-c-' + safeId(n.id) + '-' + (this.n++);
    var inner = s - Math.max(5, s * 0.1);
    var out = [];
    out.push(shapeSVG(n.type, cx + 1.5, cy + 2.5, s, 'fill="#000" opacity="0.45"', bs));
    out.push(shapeSVG(n.type, cx, cy, s, 'fill="' + color + '"', bs));
    out.push(shapeSVG(n.type, cx, cy, s - 2.4, 'fill="none" stroke="' + mix(color, '#ffffff', 0.55) + '" stroke-width="1.2" opacity="0.85"', bs));
    this.defs.push('<clipPath id="' + id + '">' + shapeSVG(n.type, cx, cy, inner, '', bs) + '</clipPath>');
    if (n.image) {
      out.push(shapeSVG(n.type, cx, cy, inner, 'fill="#111"', bs));
      out.push('<image x="' + f1(cx - inner / 2) + '" y="' + f1(cy - inner / 2) + '" width="' + f1(inner) + '" height="' + f1(inner) + '" preserveAspectRatio="xMidYMid slice" clip-path="url(#' + id + ')" href="' + esc(n.image) + '"/>');
    } else {
      var gid = id + '-g';
      this.defs.push('<radialGradient id="' + gid + '" cx="0.35" cy="0.3" r="0.8"><stop offset="0" stop-color="' + mix(color, '#ffffff', 0.35) + '"/><stop offset="1" stop-color="' + mix(color, '#000000', 0.55) + '"/></radialGradient>');
      out.push(shapeSVG(n.type, cx, cy, inner, 'fill="url(#' + gid + ')"', bs));
      out.push(this.text(cx, cy + inner * 0.16, initials(n.name), { family: th.fonts.title, size: inner * 0.42, weight: 700, anchor: 'middle', fill: mix(color, '#000000', 0.75) }));
    }
    out.push(shapeSVG(n.type, cx, cy, inner, 'fill="none" stroke="' + mix(color, '#000000', 0.5) + '" stroke-width="1.5"', bs));
    if (n.hero) {
      var sx = cx + s * 0.36, sy = cy + s * 0.36, r = Math.max(7, s * 0.14), pts = [];
      for (var i = 0; i < 10; i++) { var a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r; pts.push(f1(sx + Math.cos(a) * rr) + ',' + f1(sy + Math.sin(a) * rr)); }
      out.push('<circle cx="' + f1(sx) + '" cy="' + f1(sy) + '" r="' + f1(r * 1.05) + '" fill="#000" opacity="0.6"/>');
      out.push('<polygon points="' + pts.join(' ') + '" fill="' + th.colors.hero + '" stroke="#000" stroke-width="0.8"/>');
    }
    return out.join('');
  };

  function costEntries(cost) {
    if (!cost) return [];
    if (typeof cost === 'string') return cost ? [{ text: cost }] : [];
    return Object.keys(cost).filter(function (k) { return cost[k] !== '' && cost[k] != null; }).map(function (k) {
      return { key: k, value: cost[k], color: RESOURCE_COLORS[k.toLowerCase()] || '#cccccc', text: String(cost[k]) + (RESOURCE_LABELS[k.toLowerCase()] || '') };
    });
  }

  /** lays out the text block of a node; shrinks fonts gracefully, truncates only as a last resort (reported as warning) */
  function nodeText(doc, th, n, tw, availH) {
    var body = th.fonts.body;
    var tag = (n.tag || NODE_TYPES[n.type] || n.type).toUpperCase() + (n.hero ? ' · HERO' : '') + (n.levels > 1 ? ' · ' + n.levels + ' LEVELS' : '');
    var costs = costEntries(n.cost);
    var stats = (n.stats || []).filter(function (s) { return s !== ''; });
    for (var si = 0; si < 7; si++) {
      var k = 1 - si * 0.05;
      var res = { k: k, blocks: [], truncated: false };
      var tagF = { family: body, size: 10.5 * k, weight: 700, spacing: 0.6 };
      var nameF = { family: body, size: 17 * k, weight: 700 };
      var smallF = { family: body, size: 12.5 * k, weight: 400 };
      var nameW = wrap(n.name, tw, fontCss(body, nameF.size, 700), 2);
      var tagW = wrap(tag, tw - 0.6 * Math.min(tag.length, 40), fontCss(body, tagF.size, 700), 2);
      var h = 0;
      res.blocks.push({ kind: 'tag', lines: tagW.lines, f: tagF, lh: 13 * k }); h += tagW.lines.length * 13 * k + 2 * k;
      res.blocks.push({ kind: 'name', lines: nameW.lines, f: nameF, lh: 19 * k }); h += nameW.lines.length * 19 * k + 3 * k;
      if (costs.length) {
        // flow cost chips into rows
        var rows = [[]], rw = 0, cf = fontCss(body, smallF.size, 700);
        costs.forEach(function (c) {
          var cwid = (c.key ? 12 * k : 0) + measure(c.text, cf) + 10 * k;
          if (rw + cwid > tw && rows[rows.length - 1].length) { rows.push([]); rw = 0; }
          rows[rows.length - 1].push({ c: c, w: cwid }); rw += cwid;
        });
        res.blocks.push({ kind: 'cost', rows: rows, f: { family: body, size: smallF.size, weight: 700 }, lh: 16 * k }); h += rows.length * 16 * k + 2 * k;
      }
      var statLines = [];
      stats.forEach(function (s) { statLines = statLines.concat(wrap(s, tw, fontCss(body, smallF.size, 400)).lines); });
      if (statLines.length) { res.blocks.push({ kind: 'stats', lines: statLines, f: smallF, lh: 15 * k }); h += statLines.length * 15 * k + 2 * k; }
      var descLines = n.description ? wrap(n.description, tw, fontCss(body, smallF.size, 400, true)).lines : [];
      if (descLines.length) { res.blocks.push({ kind: 'desc', lines: descLines, f: { family: body, size: smallF.size, italic: true }, lh: 15 * k }); h += descLines.length * 15 * k; }
      res.h = h; res.nameTrunc = nameW.truncated || tagW.truncated;
      if (h <= availH && !res.nameTrunc) return res;
      if (si === 6) {
        // last resort: drop description/stat lines from the end until it fits
        var over = h - availH;
        for (var b = res.blocks.length - 1; b >= 0 && over > 0; b--) {
          var bl = res.blocks[b];
          if (bl.kind !== 'desc' && bl.kind !== 'stats') continue;
          while (bl.lines.length && over > 0) { bl.lines.pop(); over -= bl.lh; res.h -= bl.lh; res.truncated = true; }
          if (bl.lines.length && res.truncated) bl.lines[bl.lines.length - 1] = bl.lines[bl.lines.length - 1].replace(/\s*\S*$/, '') + ' …';
        }
        if (over > 0 || res.nameTrunc) res.truncated = true;
        return res;
      }
    }
  }

  function badgeSymbolSVG(sym, fill) {
    var d = BADGE_SYMBOLS[sym] || BADGE_SYMBOLS.chevron, o = [];
    if (d.fill) {
      if (d.hole === true) o.push('<path d="' + d.fill + ' M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 1 0 0-6.8z" fill="' + fill + '" fill-rule="evenodd"/>');
      else if (d.hole === 'eye') {
        o.push('<path d="' + d.fill + '" fill="' + fill + '"/>');
        o.push('<circle cx="12" cy="12" r="3.2" fill="#11141b"/>');
      } else if (d.hole === 'techlab') {
        o.push('<rect x="3" y="5" width="18" height="14" rx="2.5" fill="' + fill + '"/>');
        o.push('<rect x="6.2" y="8.2" width="11.6" height="7.6" rx="1.2" fill="#11141b"/>');
        o.push('<rect x="9" y="10" width="6" height="4" rx="0.8" fill="' + fill + '"/>');
      } else if (d.hole === 'reactor') {
        o.push('<rect x="2.5" y="5.5" width="19" height="13" rx="2.5" fill="' + fill + '"/>');
        o.push('<circle cx="8.5" cy="12" r="3.2" fill="#11141b"/>');
        o.push('<circle cx="15.5" cy="12" r="3.2" fill="#11141b"/>');
      } else if (d.hole === 'larva') {
        o.push('<path d="M12 2.2c3 0 4.8 2 4.8 4.3 0 1-.3 1.8-.8 2.5 1 .7 1.6 1.8 1.6 3 0 1.2-.6 2.3-1.6 3 .5.7.8 1.5.8 2.5 0 2.3-1.8 4.3-4.8 4.3s-4.8-2-4.8-4.3c0-1 .3-1.8.8-2.5-1-.7-1.6-1.8-1.6-3 0-1.2.6-2.3 1.6-3-.5-.7-.8-1.5-.8-2.5 0-2.3 1.8-4.3 4.8-4.3z" fill="' + fill + '"/>');
        o.push('<path d="M8.4 9.2h7.2 M8.4 14.8h7.2" fill="none" stroke="#11141b" stroke-width="1.6" stroke-linecap="round"/>');
      } else o.push('<path d="' + d.fill + '" fill="' + fill + '"/>');
    }
    if (d.stroke) o.push('<path d="' + d.stroke + '" fill="none" stroke="' + fill + '" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>');
    return o.join('');
  }

  Ctx.prototype.node = function (n, r) {
    var th = this.th, doc = this.doc, c = th.colors;
    var color = n.accent || (n.hero ? c.hero : c[n.type]) || '#ccc';
    var frameId = n.frame || th.frame;
    var fr = frameDef(doc, frameId), bw = th.frameWidth;
    var fi = fr ? bw * fr.fillInset : 0;
    var customFr = isCustomFrame(doc, frameId);
    var sh = activeShape(doc, th, frameId);
    var clipId = (!customFr && sh !== 'rect') ? ('ttm-ns-' + safeId(n.id) + '-' + (this.n++)) : '';
    var sp = (!customFr && sh !== 'rect') ? shapeOutlinePath(sh, r.x + fi, r.y + fi, r.w - 2 * fi, r.h - 2 * fi) : '';
    var spFrame = (!customFr && sh !== 'rect') ? shapeOutlinePath(sh, r.x, r.y, r.w, r.h) : '';
    if (clipId) this.defs.push('<clipPath id="' + clipId + '"><path d="' + spFrame + '"/></clipPath>');
    var out = ['<g class="ttm-node" data-kind="node" data-id="' + esc(n.id) + '">'];
    if (sp) {
      out.push('<path d="' + sp + '" transform="translate(2 4)" fill="#000" opacity="0.4"/>');
      out.push('<path d="' + sp + '" fill="url(#ttm-fill-' + safeId(n.type + (n.accent || (n.hero ? 'hero' : ''))) + ')"/>');
    } else {
      out.push('<rect x="' + f1(r.x + fi + 2) + '" y="' + f1(r.y + fi + 4) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="6" fill="#000" opacity="0.35"/>');
      out.push('<rect x="' + f1(r.x + fi) + '" y="' + f1(r.y + fi) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="5" fill="url(#ttm-fill-' + safeId(n.type + (n.accent || (n.hero ? 'hero' : ''))) + ')"/>');
    }
    this.fillGrad(n.type + (n.accent || (n.hero ? 'hero' : '')), color);
    var pad = bw + 7;
    var ix = r.x + pad, iy = r.y + pad, iw = r.w - 2 * pad, ih = r.h - 2 * pad;
    var s = Math.max(28, Math.min(ih, 84, iw * 0.34));
    out.push(this.icon(n, ix + s / 2, iy + ih / 2, s, color));
    var tx = ix + s + 11, tw = iw - s - 11;
    var T = nodeText(doc, th, n, tw, ih);
    if (T.truncated) this.warnings.push('node "' + n.id + '": text does not fit, it was shortened (make the node larger, e.g. "h": 2, or raise grid.rowHeight)');
    var y = iy + Math.max(0, (ih - T.h) / 2);
    var self = this;
    T.blocks.forEach(function (b) {
      if (b.kind === 'cost') {
        b.rows.forEach(function (row) {
          var x = tx;
          row.forEach(function (it) {
            if (it.c.key) {
              out.push('<circle cx="' + f1(x + 4.5 * T.k) + '" cy="' + f1(y + b.lh * 0.5) + '" r="' + f1(4.3 * T.k) + '" fill="' + it.c.color + '" stroke="#000" stroke-opacity="0.5" stroke-width="0.8"/>');
              out.push(self.text(x + 12 * T.k, y + b.lh * 0.5 + b.f.size * 0.36, it.c.text, { family: b.f.family, size: b.f.size, weight: 700, fill: c.text }));
            } else out.push(self.text(x, y + b.lh * 0.5 + b.f.size * 0.36, it.c.text, { family: b.f.family, size: b.f.size, weight: 700, fill: c.text }));
            x += it.w;
          });
          y += b.lh;
        });
        y += 2 * T.k; return;
      }
      var fill = b.kind === 'tag' ? color : b.kind === 'name' ? c.text : c.muted;
      b.lines.forEach(function (ln) {
        out.push(self.text(tx, y + b.lh * 0.78, ln, { family: b.f.family, size: b.f.size, weight: b.f.weight, italic: b.f.italic, spacing: b.f.spacing, fill: fill }));
        y += b.lh;
      });
      y += b.kind === 'tag' ? 2 * T.k : b.kind === 'name' ? 3 * T.k : 2 * T.k;
    });
    if (fr) {
      var frSvg = this.nineSlice(frameId, r.x, r.y, r.w, r.h, bw);
      out.push(clipId ? '<g clip-path="url(#' + clipId + ')">' + frSvg + '</g>' : frSvg);
    } else out.push(spFrame ? '<path d="' + spFrame + '" fill="none" stroke="' + color + '" stroke-width="2"/>' : '<rect x="' + f1(r.x + 1) + '" y="' + f1(r.y + 1) + '" width="' + f1(r.w - 2) + '" height="' + f1(r.h - 2) + '" rx="6" fill="none" stroke="' + color + '" stroke-width="2"/>');
    if (!customFr && sh !== 'rect') {
      out.push('<path d="' + spFrame + '" fill="none" stroke="' + mix(th.colors.title, '#ffffff', 0.25) + '" stroke-opacity="0.6" stroke-width="1.4"/>');
      out.push(shapeOrnaments(sh, r, th, 'node'));
    }
    if (n.badge) {
      var btxt = String(n.badge), br = 10.5;
      var bf = fontCss(th.fonts.body, 11, 700), btw = measure(btxt, bf);
      var bwid = Math.max(br * 2 + 4, btw + 12);
      var bx = r.x + r.w - bwid / 2 - 10, by = r.y + br + 9;
      out.push('<rect x="' + f1(bx - bwid / 2) + '" y="' + f1(by - br) + '" width="' + f1(bwid) + '" height="' + (2 * br) + '" rx="' + br + '" fill="#0d111a" fill-opacity="0.92" stroke="' + mix(th.colors.title || color, '#fff', 0.35) + '" stroke-width="1.4"/>');
      out.push(this.text(bx, by + 3.8, btxt, { family: th.fonts.body, size: 11, weight: 700, anchor: 'middle', fill: mix(th.colors.title || '#f7d687', '#fff', 0.35) }));
    }
    // r6 (Sasbe): an upgrade node that defines a badgeSymbol carries that badge itself (bottom edge, left),
    // so the small badges on units visibly match the icon on their upgrade. No separate badge legend nodes needed.
    var ownSym = (n.badgeSymbol && BADGE_SYMBOLS[n.badgeSymbol]) ? n.badgeSymbol : '';
    if (ownSym) {
      var obs = (n.type === 'building') ? 30 : 24, ocx = r.x + 7 + obs / 2, ocy = r.y + r.h - 1, ok = (obs - 6) / 24;
      out.push('<g class="ttm-upgrade-badge ttm-own-badge" data-upgrade="' + esc(n.id) + '"><title>' + esc(n.name) + '</title>');
      out.push('<circle cx="' + f1(ocx) + '" cy="' + f1(ocy) + '" r="' + f1(obs / 2 + 1) + '" fill="#000" opacity="0.55"/>');
      out.push('<circle cx="' + f1(ocx) + '" cy="' + f1(ocy) + '" r="' + f1(obs / 2) + '" fill="#10141e" stroke="' + mix(color, '#fff', 0.65) + '" stroke-width="1.7"/>');
      out.push('<g transform="translate(' + f1(ocx - 12 * ok) + ' ' + f1(ocy - 12 * ok) + ') scale(' + (Math.round(ok * 1000) / 1000) + ')">' + badgeSymbolSVG(ownSym, '#f3e6c4') + '</g>');
      out.push('</g>');
    }
    // upgrade badges: small round icons of the upgrades this node benefits from, in a row along its bottom edge
    // r6: an entry may also be a bare badge symbol ("larva") when no upgrade node carries it
    var ubs = (n.upgradeBadges || []).map(function (id) {
      var u = (doc.nodes || []).filter(function (x) { return x.id === id; })[0];
      if (u) return { id: id, sym: BADGE_SYMBOLS[u.badgeSymbol] ? u.badgeSymbol : 'chevron', name: u.name };
      if (BADGE_SYMBOLS[id]) return { id: id, sym: id, name: BADGE_SYMBOLS[id].label };
      return null;
    }).filter(Boolean);
    if (ubs.length) {
      var bs = 21, gap = 3, total = ubs.length * bs + (ubs.length - 1) * gap;
      var maxW = r.w - 12;
      if (total > maxW) { var sc = maxW / total; bs *= sc; gap *= sc; total = maxW; }
      var x0 = r.x + (r.w - total) / 2, cy = r.y + r.h - 1;
      ubs.forEach(function (b, i) {
        var cx = x0 + i * (bs + gap) + bs / 2, k = (bs - 6) / 24;
        out.push('<g class="ttm-upgrade-badge" data-upgrade="' + esc(b.id) + '"><title>' + esc(b.name) + '</title>');
        out.push('<circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(bs / 2 + 1) + '" fill="#000" opacity="0.55"/>');
        out.push('<circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(bs / 2) + '" fill="#10141e" stroke="' + mix(color, '#fff', 0.65) + '" stroke-width="1.7"/>');
        out.push('<g transform="translate(' + f1(cx - 12 * k) + ' ' + f1(cy - 12 * k) + ') scale(' + (Math.round(k * 1000) / 1000) + ')">' + badgeSymbolSVG(b.sym, '#f3e6c4') + '</g>');
        out.push('</g>');
      });
    }
    if (this.opts.editor) {
      if (this.opts.selected === n.id) out.push('<rect class="ttm-sel" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="8"/>');
      else if ((this.opts.selectedNodes || []).indexOf(n.id) >= 0) out.push('<rect class="ttm-multi-rect" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="8"/>');
      out.push('<circle class="ttm-handle" data-kind="handle" data-id="' + esc(n.id) + '" cx="' + f1(r.x + r.w) + '" cy="' + f1(r.y + r.h / 2) + '" r="9"><title>Drag to another node to connect</title></circle>');
    }
    out.push('</g>');
    return out.join('');
  };
  Ctx.prototype.fillGrad = function (key, color) {
    var id = 'ttm-fill-' + safeId(key);
    if (this['_g' + id]) return; this['_g' + id] = 1;
    var base = this.th.colors.nodeFill;
    this.defs.push('<linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + mix(base, color, 0.16) + '"/><stop offset="1" stop-color="' + mix(base, '#000000', 0.15) + '"/></linearGradient>');
  };

  // ---------------- extra boxes
  function boxBlocks(doc, th, b, wpx) {
    var bw = th.boxFrameWidth, pad = bw + 12, tw = wpx - 2 * pad, body = th.fonts.body;
    var blocks = [], h = pad;
    if (b.title) {
      var tf = fontCss(th.fonts.title, 19, 700), tl = wrap(b.title, tw, tf, 2).lines;
      blocks.push({ kind: 'title', lines: tl, y: h, lh: 24 }); h += tl.length * 24 + 10;
    }
    if (b.kind === 'legend') {
      var items = legendItems(doc, th), colW = Math.max(170, Math.min(260, tw / Math.max(1, Math.floor(tw / 210)))), perRow = Math.max(1, Math.floor(tw / colW));
      colW = tw / perRow;
      var groups = ['node', 'groupframe', 'edge', 'or', 'res', 'badge', 'note'];
      groups.forEach(function (g) {
        var its = items.filter(function (i) { return i.group === g; });
        if (!its.length) return;
        var pr = (g === 'note' || g === 'badge') ? Math.max(1, g === 'note' ? 1 : Math.min(2, perRow)) : perRow;
        var cw = tw / pr;
        var lh = g === 'node' ? 34 : (g === 'badge' ? 30 : 24);
        var rows = Math.ceil(its.length / pr);
        blocks.push({ kind: 'legend', items: its, y: h, colW: cw, perRow: pr, lh: lh });
        h += rows * lh + 6;
      });
    } else if (b.kind === 'keywords') {
      var kf = fontCss(body, 14, 700), rows = [[]], rw = 0;
      (b.items || []).forEach(function (k) {
        var w = measure(String(k), kf) + 26;
        if (rw + w > tw && rows[rows.length - 1].length) { rows.push([]); rw = 0; }
        rows[rows.length - 1].push({ t: String(k), w: w }); rw += w + 8;
      });
      if (b.text) { var tlines = wrap(b.text, tw, fontCss(body, 14, 400)).lines; blocks.push({ kind: 'text', lines: tlines.map(function (l) { return { t: l, ind: 0 }; }), y: h, lh: 19 }); h += tlines.length * 19 + 6; }
      blocks.push({ kind: 'chips', rows: rows, y: h, lh: 32 }); h += rows.length * 32;
    } else {
      var lines = [], f = fontCss(body, 14, 400);
      String(b.text || '').split('\n').forEach(function (p) {
        var bullet = /^\s*[-•*]\s+/.test(p);
        var t = p.replace(/^\s*[-•*]\s+/, '');
        var w = wrap(t, tw - (bullet ? 16 : 0), f).lines;
        w.forEach(function (l, i) { lines.push({ t: l, ind: bullet ? 16 : 0, bullet: bullet && i === 0 }); });
      });
      blocks.push({ kind: 'text', lines: lines, y: h, lh: 19 }); h += lines.length * 19;
    }
    h += pad - 4;
    return { blocks: blocks, h: Math.max(h, 2 * bw + 24), pad: pad, tw: tw };
  }
  function boxAutoHeight(doc, th, b, wpx) { return Math.ceil(boxBlocks(doc, th, b, wpx).h); }

  function legendItems(doc, th) {
    var items = [], usedT = {}, usedK = {}, usedR = {}, hero = false;
    doc.nodes.forEach(function (n) { usedT[n.type] = 1; if (n.hero) hero = true; if (n.cost && typeof n.cost === 'object') Object.keys(n.cost).forEach(function (k) { usedR[k] = 1; }); });
    var visDoc = visibleEdgeDoc(doc);
    visDoc.edges.forEach(function (e) { usedK[e.kind || 'unlocks'] = 1; });
    if ((doc.groups || []).length) items.push({ group: 'groupframe', label: 'Group frame' });
    Object.keys(NODE_TYPES).forEach(function (t) { if (usedT[t]) items.push({ group: 'node', type: t, label: NODE_TYPES[t] }); });
    if (hero) items.push({ group: 'node', type: 'unit', hero: true, label: 'Hero' });
    Object.keys(Object.assign({}, EDGE_KINDS, doc.edgeStyles || {})).forEach(function (k) { if (usedK[k]) items.push({ group: 'edge', kind: k, label: edgeStyle(doc, k, th).label || k }); });
    Object.keys(usedR).forEach(function (k) { items.push({ group: 'res', key: k, label: k.charAt(0).toUpperCase() + k.slice(1) + (k === 'time' ? ' (seconds)' : '') }); });
    if (visDoc.edges.some(function (e) { return e.orGroup; })) items.push({ group: 'or', label: 'OR: alternative requirement (one of these is enough)' });
    if (doc.showImpliedEdges !== true && (doc.edges || []).some(function (e) { return impliedReason(doc, e, impliedContext(doc).byId, impliedContext(doc).groupsById, impliedContext(doc).TI); }))
      items.push({ group: 'note', label: 'Tier rule: every building in a tier row requires that row\'s leftmost building (no extra line); prerequisite lines implied by the tier row or a chip may be omitted; producer -> trained unit/hero and research -> upgrade lines are always drawn' });
    if ((doc.nodes || []).some(function (n) { return n.badge; }))
      items.push({ group: 'note', label: 'Top-right chip: extra prerequisite building (e.g. Lair, Hive, Armory, Bar, EB, FC) without drawing cross-tree lines' });
    var BADGE_LEGEND = {
      techlab: '= needs Tech Lab',
      reactor: '= Reactor-capable / builds 2 at once',
      larva:   '= produced from Larva'
    };
    ['techlab', 'reactor', 'larva'].forEach(function (bs) {
      if ((doc.nodes || []).some(function (n) { return (n.upgradeBadges || []).indexOf(bs) >= 0 || n.badgeSymbol === bs; })) {
        items.push({ group: 'badge', sym: bs, label: BADGE_LEGEND[bs] });
      }
    });
    return items;
  }

  /** colour of group frames: theme.colors.groupFrame, else the title colour */
  function groupColor(doc, th, g) { return (g && g.color) || th.colors.groupFrame || th.colors.title || '#f7d687'; }

  Ctx.prototype.group = function (g, r) {
    var th = this.th, col = groupColor(this.doc, th, g), out = [];
    var dash = g.dash === 'solid' ? '' : (g.dash || '9 5');
    out.push('<g class="ttm-group-frame" data-kind="group" data-id="' + esc(g.id) + '">');
    out.push('<rect x="' + f1(r.x) + '" y="' + f1(r.y) + '" width="' + f1(r.w) + '" height="' + f1(r.h) + '" rx="10" fill="' + col + '" fill-opacity="0.05" stroke="#000" stroke-opacity="0.35" stroke-width="4.6"/>');
    out.push('<rect class="ttm-group-border" x="' + f1(r.x) + '" y="' + f1(r.y) + '" width="' + f1(r.w) + '" height="' + f1(r.h) + '" rx="10" fill="none" stroke="' + col + '" stroke-width="2.2"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + ' pointer-events="none"/>');
    if (g.label) {
      var f = fontCss(th.fonts.body, 13, 700), tw = measure(g.label, f) + 16;
      var lx = r.x + 14, ly = r.y - 10;
      out.push('<rect x="' + f1(lx) + '" y="' + f1(ly) + '" width="' + f1(tw) + '" height="20" rx="10" fill="' + th.colors.labelFill + '" stroke="' + col + '" stroke-width="1.2"/>');
      out.push(this.text(lx + tw / 2, ly + 14.2, g.label, { family: th.fonts.body, size: 13, weight: 700, anchor: 'middle', fill: col }));
    }
    if (this.opts.editor) {
      // transparent hit strip along the border so the frame can be clicked / dragged without covering its techs
      var hs = 12;
      out.push('<path class="ttm-group-hit" fill="none" stroke="transparent" stroke-width="' + hs + '" pointer-events="stroke" d="M' + f1(r.x + 10) + ' ' + f1(r.y) + ' H' + f1(r.x + r.w - 10) + ' M' + f1(r.x + 10) + ' ' + f1(r.y + r.h) + ' H' + f1(r.x + r.w - 10) +
        ' M' + f1(r.x) + ' ' + f1(r.y + 10) + ' V' + f1(r.y + r.h - 10) + ' M' + f1(r.x + r.w) + ' ' + f1(r.y + 10) + ' V' + f1(r.y + r.h - 10) + '"/>');
      var selected = this.opts.selected === g.id || (this.opts.selectedGroups || []).indexOf(g.id) >= 0;
      if (selected) {
        out.push('<rect class="ttm-sel" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="10" pointer-events="none"/>');
      }
      // resize handles + connect handle are drawn in groupControls() above nodes, edges and labels
    }
    out.push('</g>');
    return out.join('');
  };

  /** editor only: resize handles and the connect handle of group frames, drawn on top so nodes or edges lying on the border cannot cover them */
  Ctx.prototype.groupControls = function (g, r) {
    var out = ['<g class="ttm-group-controls" data-group="' + esc(g.id) + '">'];
    var selected = this.opts.selected === g.id || (this.opts.selectedGroups || []).indexOf(g.id) >= 0;
    if (selected) {
      [['nw', r.x, r.y], ['n', r.x + r.w / 2, r.y], ['ne', r.x + r.w, r.y], ['e', r.x + r.w, r.y + r.h / 2], ['se', r.x + r.w, r.y + r.h], ['s', r.x + r.w / 2, r.y + r.h], ['sw', r.x, r.y + r.h], ['w', r.x, r.y + r.h / 2]].forEach(function (hh) {
        out.push('<rect class="ttm-resize" data-kind="group-resize" data-id="' + esc(g.id) + '" data-dir="' + hh[0] + '" x="' + f1(hh[1] - 5) + '" y="' + f1(hh[2] - 5) + '" width="10" height="10" rx="2"/>');
      });
    }
    out.push('<circle class="ttm-handle" data-kind="handle" data-id="' + esc(g.id) + '" cx="' + f1(r.x + r.w) + '" cy="' + f1(r.y + r.h / 2) + '" r="9"><title>Drag to a node or group frame to connect</title></circle>');
    out.push('</g>');
    return out.join('');
  };

  Ctx.prototype.box = function (b, r) {
    var th = this.th, c = th.colors, doc = this.doc, self = this;
    var accent = b.accent || c.title;
    var frameId = b.frame || th.frame, fr = frameDef(doc, frameId), bw = th.boxFrameWidth, fi = fr ? bw * fr.fillInset : 0;
    var L = boxBlocks(doc, th, b, r.w);
    if (L.h > r.h + 0.5) this.warnings.push('box "' + b.id + '": content is taller than the box (use "h": "auto")');
    var customFrB = isCustomFrame(doc, frameId);
    var shB = activeShape(doc, th, frameId);
    var spB = (!customFrB && shB !== 'rect') ? shapeOutlinePath(shB, r.x + fi, r.y + fi, r.w - 2 * fi, r.h - 2 * fi) : '';
    var clipB = (!customFrB && shB !== 'rect') ? ('ttm-bs-' + safeId(b.id) + '-' + (this.n++)) : '';
    var spBF = (!customFrB && shB !== 'rect') ? shapeOutlinePath(shB, r.x, r.y, r.w, r.h) : '';
    if (clipB) this.defs.push('<clipPath id="' + clipB + '"><path d="' + spBF + '"/></clipPath>');
    var out = ['<g class="ttm-box" data-kind="box" data-id="' + esc(b.id) + '">'];
    if (spB) {
      out.push('<path d="' + spB + '" transform="translate(2 4)" fill="#000" opacity="0.4"/>');
      out.push('<path d="' + spB + '" fill="' + c.boxFill + '"/>');
    } else {
      out.push('<rect x="' + f1(r.x + fi + 2) + '" y="' + f1(r.y + fi + 4) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="6" fill="#000" opacity="0.35"/>');
      out.push('<rect x="' + f1(r.x + fi) + '" y="' + f1(r.y + fi) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="5" fill="' + c.boxFill + '"/>');
    }
    var x0 = r.x + L.pad;
    L.blocks.forEach(function (bl) {
      var y = r.y + bl.y;
      if (bl.kind === 'title') {
        bl.lines.forEach(function (l, i) { out.push(self.text(x0, y + 19 + i * bl.lh, l, { family: th.fonts.title, size: 19, weight: 700, fill: accent })); });
        var ly = y + bl.lines.length * bl.lh + 4;
        out.push('<line x1="' + f1(x0) + '" y1="' + f1(ly) + '" x2="' + f1(x0 + L.tw) + '" y2="' + f1(ly) + '" stroke="' + accent + '" stroke-opacity="0.5" stroke-width="1.2"/>');
      } else if (bl.kind === 'text') {
        bl.lines.forEach(function (l, i) {
          if (l.bullet) out.push('<circle cx="' + f1(x0 + 5) + '" cy="' + f1(y + i * bl.lh + 9.5) + '" r="2.6" fill="' + accent + '"/>');
          out.push(self.text(x0 + l.ind, y + i * bl.lh + 14, l.t, { family: th.fonts.body, size: 14, fill: c.text }));
        });
      } else if (bl.kind === 'chips') {
        bl.rows.forEach(function (row, ri) {
          var x = x0;
          row.forEach(function (ch) {
            var cy = y + ri * bl.lh;
            out.push('<rect x="' + f1(x) + '" y="' + f1(cy + 2) + '" width="' + f1(ch.w) + '" height="25" rx="12.5" fill="' + mix(c.boxFill, accent, 0.18) + '" stroke="' + accent + '" stroke-opacity="0.75" stroke-width="1.2"/>');
            out.push(self.text(x + ch.w / 2, cy + 19.5, ch.t, { family: th.fonts.body, size: 14, weight: 700, anchor: 'middle', fill: c.text }));
            x += ch.w + 8;
          });
        });
      } else if (bl.kind === 'legend') {
        bl.items.forEach(function (it, i) {
          var x = x0 + (i % bl.perRow) * bl.colW, y2 = y + Math.floor(i / bl.perRow) * bl.lh, mid = y2 + bl.lh / 2;
          if (it.group === 'node') {
            var col = it.hero ? c.hero : c[it.type];
            out.push(self.icon({ id: 'lg' + i, type: it.type, name: it.label, hero: it.hero }, x + 14, mid, 26, col));
            out.push(self.text(x + 36, mid + 5, it.label, { family: th.fonts.body, size: 14, weight: 700, fill: c.text }));
          } else if (it.group === 'groupframe') {
            var gc = c.groupFrame || c.title;
            out.push('<rect x="' + f1(x) + '" y="' + f1(mid - 9) + '" width="46" height="18" rx="5" fill="' + gc + '" fill-opacity="0.07" stroke="' + gc + '" stroke-width="2" stroke-dasharray="7 4"/>');
            out.push(self.text(x + 56, mid + 5, it.label, { family: th.fonts.body, size: 14, fill: c.text }));
          } else if (it.group === 'badge') {
            var bs2 = 22, bcx = x + bs2 / 2, bk2 = (bs2 - 6) / 24;
            out.push('<circle cx="' + f1(bcx) + '" cy="' + f1(mid) + '" r="' + f1(bs2 / 2 + 1) + '" fill="#000" opacity="0.55"/>');
            out.push('<circle cx="' + f1(bcx) + '" cy="' + f1(mid) + '" r="' + f1(bs2 / 2) + '" fill="#10141e" stroke="' + mix(c.title || '#fff', '#fff', 0.45) + '" stroke-width="1.6"/>');
            out.push('<g transform="translate(' + f1(bcx - 12 * bk2) + ' ' + f1(mid - 12 * bk2) + ') scale(' + (Math.round(bk2 * 1000) / 1000) + ')">' + badgeSymbolSVG(it.sym, '#f3e6c4') + '</g>');
            out.push(self.text(x + bs2 + 10, mid + 5, it.label, { family: th.fonts.body, size: 14, weight: 700, fill: c.text }));
          } else if (it.group === 'note') {
            out.push(self.text(x, mid + 5, it.label, { family: th.fonts.body, size: 14, weight: 700, fill: c.text }));
          } else if (it.group === 'or') {
            var oc = c.text;
            out.push('<path d="M' + f1(x) + ' ' + f1(mid) + ' H' + f1(x + 46) + '" stroke="' + oc + '" stroke-width="2.6" stroke-dasharray="2 5" stroke-linecap="round"/>');
            out.push('<rect x="' + f1(x + 14) + '" y="' + f1(mid - 9) + '" width="19" height="18" rx="4" fill="' + (c.boxFill || '#222') + '" stroke="' + oc + '" stroke-opacity="0.7"/>');
            out.push(self.text(x + 23.5, mid + 4.5, 'OR', { family: th.fonts.body, size: 10.5, weight: 700, anchor: 'middle', fill: oc }));
            out.push(self.text(x + 56, mid + 5, it.label, { family: th.fonts.body, size: 14, fill: c.text }));
          } else if (it.group === 'edge') {
            var st = edgeStyle(doc, it.kind, th);
            out.push(self.edgePath([{ x: x, y: mid }, { x: x + 46, y: mid }], st, true));
            out.push(self.text(x + 56, mid + 5, it.label, { family: th.fonts.body, size: 14, fill: c.text }));
          } else {
            out.push('<circle cx="' + f1(x + 8) + '" cy="' + f1(mid) + '" r="5.5" fill="' + (RESOURCE_COLORS[it.key.toLowerCase()] || '#ccc') + '" stroke="#000" stroke-opacity="0.5"/>');
            out.push(self.text(x + 22, mid + 5, it.label, { family: th.fonts.body, size: 14, fill: c.text }));
          }
        });
      }
    });
    if (fr) {
      var frB = this.nineSlice(frameId, r.x, r.y, r.w, r.h, bw);
      out.push(clipB ? '<g clip-path="url(#' + clipB + ')">' + frB + '</g>' : frB);
    }
    if (!customFrB && shB !== 'rect') out.push(shapeOrnaments(shB, r, th, 'box'));
    if (this.opts.editor && this.opts.selected === b.id) out.push('<rect class="ttm-sel" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="8"/>');
    out.push('</g>');
    return out.join('');
  };

  // ---------------- edges
  // r7 (Sasbe): orthogonal trunk-and-branch bundling for edges sharing (source, kind, orGroup).
  // Deduplicates shared trunk segments (drawn once, never double-stroked), adds crisp junction dots at
  // branch points (degree >= 3), and draws an arrowhead at every target endpoint.
  Ctx.prototype.edgeBundle = function (rts, st) {
    if (!rts || !rts.length) return '';
    if (rts.length === 1) return this.edgePath(rts[0].points, st);
    var head = 11, hw = 5.5, self = this;
    var qKey = function (p) { return Math.round(p.x * 2) + ',' + Math.round(p.y * 2); };
    // Collect raw axis-aligned segments & trim each route's final tip back for the arrowhead
    var rawSegs = [], arrows = [], endKeys = {};
    rts.forEach(function (rt) {
      var pts = rt.points;
      if (!pts || pts.length < 2) return;
      endKeys[qKey(pts[0])] = 'src';
      endKeys[qKey(pts[pts.length - 1])] = 'dst';
      var last = pts[pts.length - 1], prev = pts[pts.length - 2];
      var dx = last.x - prev.x, dy = last.y - prev.y, len = Math.sqrt(dx * dx + dy * dy) || 1;
      var ux = dx / len, uy = dy / len;
      arrows.push({ last: last, ux: ux, uy: uy });
      for (var i = 0; i < pts.length - 1; i++) {
        var a = pts[i], b = pts[i + 1];
        if (Math.hypot(b.x - a.x, b.y - a.y) < 0.2) continue;
        var bUse = b;
        if (i === pts.length - 2) {
          var trim = (st.head === 'open' || st.head === 'bar') ? 1 : (st.head === 'circle' ? hw * 1.9 : head * 0.8);
          if (Math.hypot(b.x - a.x, b.y - a.y) > trim + 0.5) {
            bUse = { x: b.x - ux * trim, y: b.y - uy * trim };
          }
        }
        rawSegs.push({ a: a, b: bUse });
      }
    });
    // Collect all break coordinates per line so collinear overlaps split into identical atomic pieces
    var hLines = {}, vLines = {};
    rawSegs.forEach(function (sg) {
      var horiz = Math.abs(sg.a.y - sg.b.y) < 0.5;
      if (horiz) {
        var yk = Math.round(sg.a.y * 2);
        var hl = hLines[yk] = hLines[yk] || { y: (sg.a.y + sg.b.y) / 2, segs: [], xs: [] };
        hl.segs.push([Math.min(sg.a.x, sg.b.x), Math.max(sg.a.x, sg.b.x)]);
        hl.xs.push(sg.a.x, sg.b.x);
      } else {
        var xk = Math.round(sg.a.x * 2);
        var vl = vLines[xk] = vLines[xk] || { x: (sg.a.x + sg.b.x) / 2, segs: [], ys: [] };
        vl.segs.push([Math.min(sg.a.y, sg.b.y), Math.max(sg.a.y, sg.b.y)]);
        vl.ys.push(sg.a.y, sg.b.y);
      }
    });
    // Also register every perpendicular crossing as a break point (so T-junctions are true vertices!)
    Object.keys(hLines).forEach(function (yk) {
      var hl = hLines[yk];
      Object.keys(vLines).forEach(function (xk) {
        var vl = vLines[xk];
        var hitH = hl.segs.some(function (s) { return vl.x >= s[0] - 0.5 && vl.x <= s[1] + 0.5; });
        var hitV = vl.segs.some(function (s) { return hl.y >= s[0] - 0.5 && hl.y <= s[1] + 0.5; });
        if (hitH && hitV) { hl.xs.push(vl.x); vl.ys.push(hl.y); }
      });
    });
    var atomMap = {}, deg = {}, ptOf = {};
    function addAtom(p1, p2) {
      if (Math.hypot(p2.x - p1.x, p2.y - p1.y) < 0.25) return;
      var k1 = qKey(p1), k2 = qKey(p2);
      if (k1 === k2) return;
      var ak = k1 < k2 ? k1 + '|' + k2 : k2 + '|' + k1;
      if (atomMap[ak]) return;
      atomMap[ak] = [p1, p2];
      ptOf[k1] = p1; ptOf[k2] = p2;
      deg[k1] = (deg[k1] || 0) + 1;
      deg[k2] = (deg[k2] || 0) + 1;
    }
    function uniqSort(arr) {
      arr.sort(function (a, b) { return a - b; });
      var o = [];
      for (var i = 0; i < arr.length; i++) if (!o.length || arr[i] - o[o.length - 1] > 0.5) o.push(arr[i]);
      return o;
    }
    Object.keys(hLines).forEach(function (yk) {
      var hl = hLines[yk], xs = uniqSort(hl.xs);
      for (var i = 0; i < xs.length - 1; i++) {
        var mid = (xs[i] + xs[i + 1]) / 2;
        if (hl.segs.some(function (s) { return mid >= s[0] - 0.2 && mid <= s[1] + 0.2; })) {
          addAtom({ x: xs[i], y: hl.y }, { x: xs[i + 1], y: hl.y });
        }
      }
    });
    Object.keys(vLines).forEach(function (xk) {
      var vl = vLines[xk], ys = uniqSort(vl.ys);
      for (var i = 0; i < ys.length - 1; i++) {
        var mid = (ys[i] + ys[i + 1]) / 2;
        if (vl.segs.some(function (s) { return mid >= s[0] - 0.2 && mid <= s[1] + 0.2; })) {
          addAtom({ x: vl.x, y: ys[i] }, { x: vl.x, y: ys[i + 1] });
        }
      }
    });
    var dStr = Object.keys(atomMap).map(function (ak) {
      var s = atomMap[ak];
      return 'M' + f1(s[0].x) + ' ' + f1(s[0].y) + ' L' + f1(s[1].x) + ' ' + f1(s[1].y);
    }).join(' ');
    var dashAttr = (st.dash ? ' stroke-dasharray="' + st.dash + '"' : '') + (st.cap ? ' stroke-linecap="' + st.cap + '"' : '');
    var out = '<path d="' + dStr + '" fill="none" stroke="#000" stroke-opacity="0.48" stroke-width="' + f1(st.width + 2.8) + '" stroke-linejoin="round"' + dashAttr + '/>';
    if (this.th && this.th.edgeTheme && this.th.edgeTheme.glow) {
      out += '<path d="' + dStr + '" fill="none" stroke="' + st.color + '" stroke-opacity="0.28" stroke-width="' + f1(st.width + 5.2) + '" stroke-linejoin="round"' + dashAttr + '/>';
    }
    out += '<path d="' + dStr + '" fill="none" stroke="' + st.color + '" stroke-width="' + st.width + '" stroke-linejoin="round"' + dashAttr + '/>';
    // Junction dots at branch points (degree >= 3, not on a node endpoint)
    var jr = Math.max(2.8, st.width * 1.45);
    Object.keys(deg).forEach(function (k) {
      if (deg[k] >= 3 && !endKeys[k]) {
        var jp = ptOf[k];
        out += '<circle cx="' + f1(jp.x) + '" cy="' + f1(jp.y) + '" r="' + f1(jr + 1.1) + '" fill="#000" fill-opacity="0.6"/>';
        out += '<circle cx="' + f1(jp.x) + '" cy="' + f1(jp.y) + '" r="' + f1(jr) + '" fill="' + st.color + '"/>';
      }
    });
    arrows.forEach(function (ar) { out += edgeArrowSVG(self.th, ar.last, ar.ux, ar.uy, st, head, hw); });
    return out;
  };

  Ctx.prototype.edgePath = function (pts, st, legend) {
    var n = pts.length, last = pts[n - 1], prev = pts[n - 2];
    var dx = last.x - prev.x, dy = last.y - prev.y, len = Math.sqrt(dx * dx + dy * dy) || 1;
    var ux = dx / len, uy = dy / len, head = 11, hw = 5.5;
    var endPt = { x: last.x - ux * ((st.head === 'open' || st.head === 'bar') ? 1 : (st.head === 'circle' ? hw * 1.9 : head * 0.8)), y: last.y - uy * ((st.head === 'open' || st.head === 'bar') ? 1 : (st.head === 'circle' ? hw * 1.9 : head * 0.8)) };
    var P = pts.slice(0, n - 1).concat([endPt]);
    var d = 'M' + f1(P[0].x) + ' ' + f1(P[0].y);
    for (var i = 1; i < P.length - 1; i++) {
      var a = P[i - 1], b = P[i], c2 = P[i + 1];
      var l1 = Math.hypot(b.x - a.x, b.y - a.y), l2 = Math.hypot(c2.x - b.x, c2.y - b.y), rr = Math.min(9, l1 / 2, l2 / 2);
      var p1 = { x: b.x - (b.x - a.x) / (l1 || 1) * rr, y: b.y - (b.y - a.y) / (l1 || 1) * rr };
      var p2 = { x: b.x + (c2.x - b.x) / (l2 || 1) * rr, y: b.y + (c2.y - b.y) / (l2 || 1) * rr };
      d += ' L' + f1(p1.x) + ' ' + f1(p1.y) + ' Q' + f1(b.x) + ' ' + f1(b.y) + ' ' + f1(p2.x) + ' ' + f1(p2.y);
    }
    d += ' L' + f1(P[P.length - 1].x) + ' ' + f1(P[P.length - 1].y);
    var out = '<path d="' + d + '" fill="none" stroke="#000" stroke-opacity="0.48" stroke-width="' + f1(st.width + 2.8) + '" stroke-linejoin="round"' + (st.dash ? ' stroke-dasharray="' + st.dash + '"' : '') + (st.cap ? ' stroke-linecap="' + st.cap + '"' : '') + '/>';
    if (this.th && this.th.edgeTheme && this.th.edgeTheme.glow) {
      out += '<path d="' + d + '" fill="none" stroke="' + st.color + '" stroke-opacity="0.28" stroke-width="' + f1(st.width + 5.2) + '" stroke-linejoin="round"' + (st.dash ? ' stroke-dasharray="' + st.dash + '"' : '') + (st.cap ? ' stroke-linecap="' + st.cap + '"' : '') + '/>';
    }
    out += '<path d="' + d + '" fill="none" stroke="' + st.color + '" stroke-width="' + st.width + '" stroke-linejoin="round"' + (st.dash ? ' stroke-dasharray="' + st.dash + '"' : '') + (st.cap ? ' stroke-linecap="' + st.cap + '"' : '') + '/>';
    out += edgeArrowSVG(this.th, last, ux, uy, st, head, hw);
    return out;
  };

  // ------------------------------------------------------------------ theme visuals (shapes, ornaments, bg patterns, badges, banners, edge arrows)
  var SHAPES = ['rect', 'shield', 'arch', 'chamfer', 'spiked', 'organic', 'celestial', 'dripping', 'bone', 'timber', 'wave', 'flame', 'crystal', 'swept', 'rock'];

  function presetKey(th) {
    return (th && th.bgPattern) || (th && th.frame) || 'medieval';
  }
  function isCustomFrame(doc, id) {
    return !!(id && doc && doc.frames && doc.frames[id]);
  }
  function activeShape(doc, th, frameId) {
    if (isCustomFrame(doc, frameId)) return (doc && doc.theme && doc.theme.shape) || 'rect';
    return (th && th.shape) || 'rect';
  }

  // Deterministic pseudo-random helper so SVG patterns/cracks/drips stay stable across renders
  function pRng(seed) {
    var s = seed >>> 0;
    return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  }

  // Reusable crisp vector motifs
  function vSnowflake(cx, cy, r, col, sw) {
    var d = [];
    for (var i = 0; i < 6; i++) {
      var a = i * Math.PI / 3, dx = Math.cos(a), dy = Math.sin(a);
      d.push('M' + f1(cx) + ' ' + f1(cy) + 'L' + f1(cx + dx * r) + ' ' + f1(cy + dy * r));
      for (var t = 0.45; t <= 0.78; t += 0.3) {
        var px = cx + dx * r * t, py = cy + dy * r * t;
        for (var s = -1; s <= 1; s += 2) {
          var a2 = a + s * Math.PI / 4;
          d.push('M' + f1(px) + ' ' + f1(py) + 'L' + f1(px + Math.cos(a2) * r * 0.3) + ' ' + f1(py + Math.sin(a2) * r * 0.3));
        }
      }
    }
    return '<path d="' + d.join('') + '" fill="none" stroke="' + col + '" stroke-width="' + f1(sw || 1.4) + '" stroke-linecap="round"/>';
  }
  function vStar4(cx, cy, r, fill, stroke) {
    var p = [];
    for (var i = 0; i < 8; i++) {
      var a = i * Math.PI / 4 - Math.PI / 2, rr = (i % 2 === 0) ? r : r * 0.3;
      p.push(f1(cx + Math.cos(a) * rr) + ',' + f1(cy + Math.sin(a) * rr));
    }
    return '<polygon points="' + p.join(' ') + '" fill="' + fill + '"' + (stroke ? ' stroke="' + stroke + '" stroke-width="0.6"' : '') + '/>';
  }
  function vDrop(cx, cy, r, fill, stroke, hi) {
    var d = 'M' + f1(cx) + ' ' + f1(cy - r * 1.25) +
      'C' + f1(cx + r * 0.55) + ' ' + f1(cy - r * 0.3) + ' ' + f1(cx + r) + ' ' + f1(cy + r * 0.15) + ' ' + f1(cx + r) + ' ' + f1(cy + r * 0.5) +
      'A' + f1(r) + ' ' + f1(r) + ' 0 1 1 ' + f1(cx - r) + ' ' + f1(cy + r * 0.5) +
      'C' + f1(cx - r) + ' ' + f1(cy + r * 0.15) + ' ' + f1(cx - r * 0.55) + ' ' + f1(cy - r * 0.3) + ' ' + f1(cx) + ' ' + f1(cy - r * 1.25) + 'Z';
    return '<path d="' + d + '" fill="' + fill + '"' + (stroke ? ' stroke="' + stroke + '" stroke-width="1"' : '') + '/>' +
      (hi ? '<ellipse cx="' + f1(cx - r * 0.3) + '" cy="' + f1(cy + r * 0.35) + '" rx="' + f1(r * 0.2) + '" ry="' + f1(r * 0.32) + '" fill="' + hi + '" opacity="0.85"/>' : '');
  }
  function vFlame(cx, by, w, h, outer, mid, core) {
    var s = '<path d="M' + f1(cx - w * 0.5) + ' ' + f1(by) +
      'C' + f1(cx - w * 0.65) + ' ' + f1(by - h * 0.45) + ' ' + f1(cx - w * 0.22) + ' ' + f1(by - h * 0.68) + ' ' + f1(cx - w * 0.05) + ' ' + f1(by - h) +
      'C' + f1(cx + w * 0.22) + ' ' + f1(by - h * 0.62) + ' ' + f1(cx + w * 0.65) + ' ' + f1(by - h * 0.42) + ' ' + f1(cx + w * 0.5) + ' ' + f1(by) + 'Z" fill="' + outer + '"/>';
    if (mid) s += '<path d="M' + f1(cx - w * 0.32) + ' ' + f1(by) +
      'C' + f1(cx - w * 0.42) + ' ' + f1(by - h * 0.35) + ' ' + f1(cx - w * 0.12) + ' ' + f1(by - h * 0.52) + ' ' + f1(cx + w * 0.02) + ' ' + f1(by - h * 0.74) +
      'C' + f1(cx + w * 0.18) + ' ' + f1(by - h * 0.48) + ' ' + f1(cx + w * 0.4) + ' ' + f1(by - h * 0.3) + ' ' + f1(cx + w * 0.32) + ' ' + f1(by) + 'Z" fill="' + mid + '"/>';
    if (core) s += '<path d="M' + f1(cx - w * 0.16) + ' ' + f1(by) +
      'Q' + f1(cx) + ' ' + f1(by - h * 0.5) + ' ' + f1(cx + w * 0.16) + ' ' + f1(by) + 'Z" fill="' + core + '"/>';
    return s;
  }
  function vSpiral(cx, cy, r0, r1, turns, a0, dir, col, sw) {
    var d = '', steps = 28;
    for (var i = 0; i <= steps; i++) {
      var t = i / steps, r = r0 + (r1 - r0) * t, a = a0 + dir * turns * Math.PI * 2 * t;
      d += (i === 0 ? 'M' : 'L') + f1(cx + Math.cos(a) * r) + ' ' + f1(cy + Math.sin(a) * r);
    }
    return '<path d="' + d + '" fill="none" stroke="' + col + '" stroke-width="' + f1(sw || 1.6) + '" stroke-linecap="round"/>';
  }
  function vSkull(cx, cy, s, ivory, dk, glow) {
    var r = s * 0.42;
    return '<g>' +
      '<circle cx="' + f1(cx) + '" cy="' + f1(cy - r * 0.18) + '" r="' + f1(r) + '" fill="' + ivory + '" stroke="' + dk + '" stroke-width="' + f1(s * 0.05) + '"/>' +
      '<path d="M' + f1(cx - r * 0.62) + ' ' + f1(cy + r * 0.35) + 'L' + f1(cx + r * 0.62) + ' ' + f1(cy + r * 0.35) +
      'L' + f1(cx + r * 0.52) + ' ' + f1(cy + r * 1.05) + 'L' + f1(cx - r * 0.52) + ' ' + f1(cy + r * 1.05) + 'Z" fill="' + ivory + '" stroke="' + dk + '" stroke-width="' + f1(s * 0.05) + '"/>' +
      '<circle cx="' + f1(cx - r * 0.38) + '" cy="' + f1(cy - r * 0.06) + '" r="' + f1(r * 0.26) + '" fill="' + dk + '"/>' +
      '<circle cx="' + f1(cx + r * 0.38) + '" cy="' + f1(cy - r * 0.06) + '" r="' + f1(r * 0.26) + '" fill="' + dk + '"/>' +
      (glow ? '<circle cx="' + f1(cx - r * 0.38) + '" cy="' + f1(cy - r * 0.06) + '" r="' + f1(r * 0.1) + '" fill="' + glow + '"/><circle cx="' + f1(cx + r * 0.38) + '" cy="' + f1(cy - r * 0.06) + '" r="' + f1(r * 0.1) + '" fill="' + glow + '"/>' : '') +
      '<polygon points="' + f1(cx) + ',' + f1(cy + r * 0.18) + ' ' + f1(cx - r * 0.16) + ',' + f1(cy + r * 0.46) + ' ' + f1(cx + r * 0.16) + ',' + f1(cy + r * 0.46) + '" fill="' + dk + '"/>' +
      '<line x1="' + f1(cx - r * 0.24) + '" y1="' + f1(cy + r * 0.72) + '" x2="' + f1(cx - r * 0.24) + '" y2="' + f1(cy + r * 1.02) + '" stroke="' + dk + '" stroke-width="' + f1(s * 0.04) + '"/>' +
      '<line x1="' + f1(cx) + '" y1="' + f1(cy + r * 0.72) + '" x2="' + f1(cx) + '" y2="' + f1(cy + r * 1.02) + '" stroke="' + dk + '" stroke-width="' + f1(s * 0.04) + '"/>' +
      '<line x1="' + f1(cx + r * 0.24) + '" y1="' + f1(cy + r * 0.72) + '" x2="' + f1(cx + r * 0.24) + '" y2="' + f1(cy + r * 1.02) + '" stroke="' + dk + '" stroke-width="' + f1(s * 0.04) + '"/>' +
      '</g>';
  }
  function vCrescent(cx, cy, r, fill, maskCol) {
    return '<circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(r) + '" fill="' + fill + '"/>' +
      '<circle cx="' + f1(cx + r * 0.36) + '" cy="' + f1(cy - r * 0.22) + '" r="' + f1(r * 0.82) + '" fill="' + maskCol + '"/>';
  }
  function vLeaf(cx, cy, len, rot, fill, vein) {
    return '<g transform="translate(' + f1(cx) + ' ' + f1(cy) + ') rotate(' + f1(rot) + ')">' +
      '<path d="M' + f1(-len) + ' 0Q0 ' + f1(-len * 0.55) + ' ' + f1(len) + ' 0Q0 ' + f1(len * 0.55) + ' ' + f1(-len) + ' 0Z" fill="' + fill + '"/>' +
      (vein ? '<line x1="' + f1(-len * 0.8) + '" y1="0" x2="' + f1(len * 0.8) + '" y2="0" stroke="' + vein + '" stroke-width="0.9"/>' : '') +
      '</g>';
  }

  // ------------------------------------------------------------------ 1. BOX SHAPE PATHS
  function shapeOutlinePath(shape, x, y, w, h) {
    var x2 = x + w, y2 = y + h, mx = x + w / 2, my = y + h / 2;
    var c = Math.min(18, w * 0.09, h * 0.16);
    if (shape === 'chamfer') {
      var n = Math.min(14, w * 0.06);
      return 'M' + f1(x + n) + ' ' + f1(y) + 'L' + f1(x + w * 0.35) + ' ' + f1(y) + 'L' + f1(x + w * 0.38) + ' ' + f1(y + 3) + 'L' + f1(x + w * 0.62) + ' ' + f1(y + 3) + 'L' + f1(x + w * 0.65) + ' ' + f1(y) +
        'L' + f1(x2 - n) + ' ' + f1(y) + 'L' + f1(x2) + ' ' + f1(y + n) + 'L' + f1(x2) + ' ' + f1(y2 - n) + 'L' + f1(x2 - n) + ' ' + f1(y2) +
        'L' + f1(x + w * 0.65) + ' ' + f1(y2) + 'L' + f1(x + w * 0.62) + ' ' + f1(y2 - 3) + 'L' + f1(x + w * 0.38) + ' ' + f1(y2 - 3) + 'L' + f1(x + w * 0.35) + ' ' + f1(y2) +
        'L' + f1(x + n) + ' ' + f1(y2) + 'L' + f1(x) + ' ' + f1(y2 - n) + 'L' + f1(x) + ' ' + f1(y + n) + 'Z';
    }
    if (shape === 'shield') {
      var ar = Math.min(10, h * 0.08), ch = Math.min(18, w * 0.09, h * 0.15);
      return 'M' + f1(x + 6) + ' ' + f1(y + 4) + 'Q' + f1(mx) + ' ' + f1(y - ar) + ' ' + f1(x2 - 6) + ' ' + f1(y + 4) +
        'L' + f1(x2) + ' ' + f1(y + 10) + 'L' + f1(x2) + ' ' + f1(y2 - ch) + 'L' + f1(x2 - ch) + ' ' + f1(y2) +
        'Q' + f1(mx) + ' ' + f1(y2 + 6) + ' ' + f1(x + ch) + ' ' + f1(y2) +
        'L' + f1(x) + ' ' + f1(y2 - ch) + 'L' + f1(x) + ' ' + f1(y + 10) + 'Z';
    }
    if (shape === 'arch') {
      var st = 6;
      return 'M' + f1(x - 2) + ' ' + f1(y + st) + 'L' + f1(x + 12) + ' ' + f1(y) + 'L' + f1(x2 - 12) + ' ' + f1(y) + 'L' + f1(x2 + 2) + ' ' + f1(y + st) +
        'L' + f1(x2 - 2) + ' ' + f1(y + st + 4) + 'L' + f1(x2 - 2) + ' ' + f1(y2 - st - 2) + 'L' + f1(x2 + 2) + ' ' + f1(y2) +
        'L' + f1(x - 2) + ' ' + f1(y2) + 'L' + f1(x + 2) + ' ' + f1(y2 - st - 2) + 'L' + f1(x + 2) + ' ' + f1(y + st + 4) + 'Z';
    }
    if (shape === 'spiked') {
      var sp = Math.min(11, h * 0.1);
      return 'M' + f1(x + 4) + ' ' + f1(y + 4) + 'L' + f1(mx - 14) + ' ' + f1(y + 2) + 'L' + f1(mx) + ' ' + f1(y - sp * 0.7) + 'L' + f1(mx + 14) + ' ' + f1(y + 2) +
        'L' + f1(x2 - 4) + ' ' + f1(y + 4) + 'L' + f1(x2 + 2) + ' ' + f1(y + 18) + 'L' + f1(x2 - 2) + ' ' + f1(my) + 'L' + f1(x2 + 2) + ' ' + f1(y2 - 18) +
        'L' + f1(x2 - 4) + ' ' + f1(y2 - 4) + 'L' + f1(mx) + ' ' + f1(y2 + sp * 0.4) + 'L' + f1(x + 4) + ' ' + f1(y2 - 4) +
        'L' + f1(x - 2) + ' ' + f1(y2 - 18) + 'L' + f1(x + 2) + ' ' + f1(my) + 'L' + f1(x - 2) + ' ' + f1(y + 18) + 'Z';
    }
    if (shape === 'organic') {
      var bow = 6;
      return 'M' + f1(x + 22) + ' ' + f1(y + 2) + 'C' + f1(x + w * 0.35) + ' ' + f1(y - bow) + ' ' + f1(x + w * 0.65) + ' ' + f1(y + bow * 0.5) + ' ' + f1(x2 - 22) + ' ' + f1(y + 2) +
        'C' + f1(x2 + 2) + ' ' + f1(y + 4) + ' ' + f1(x2 + bow) + ' ' + f1(my - 12) + ' ' + f1(x2 + 2) + ' ' + f1(my + 8) +
        'C' + f1(x2 + 6) + ' ' + f1(y2 - 14) + ' ' + f1(x2 - 10) + ' ' + f1(y2 + 2) + ' ' + f1(x2 - 26) + ' ' + f1(y2) +
        'C' + f1(x + w * 0.62) + ' ' + f1(y2 + bow) + ' ' + f1(x + w * 0.38) + ' ' + f1(y2 - bow * 0.5) + ' ' + f1(x + 24) + ' ' + f1(y2) +
        'C' + f1(x + 2) + ' ' + f1(y2) + ' ' + f1(x - bow) + ' ' + f1(my + 16) + ' ' + f1(x - 2) + ' ' + f1(my - 10) +
        'C' + f1(x - 4) + ' ' + f1(y + 14) + ' ' + f1(x + 6) + ' ' + f1(y + 2) + ' ' + f1(x + 22) + ' ' + f1(y + 2) + 'Z';
    }
    if (shape === 'celestial') {
      var nc = Math.min(13, h * 0.12);
      return 'M' + f1(x + nc) + ' ' + f1(y) + 'L' + f1(x2 - nc) + ' ' + f1(y) + 'A' + f1(nc) + ' ' + f1(nc) + ' 0 0 0 ' + f1(x2) + ' ' + f1(y + nc) +
        'L' + f1(x2) + ' ' + f1(y2 - nc) + 'A' + f1(nc) + ' ' + f1(nc) + ' 0 0 0 ' + f1(x2 - nc) + ' ' + f1(y2) +
        'L' + f1(x + nc) + ' ' + f1(y2) + 'A' + f1(nc) + ' ' + f1(nc) + ' 0 0 0 ' + f1(x) + ' ' + f1(y2 - nc) +
        'L' + f1(x) + ' ' + f1(y + nc) + 'A' + f1(nc) + ' ' + f1(nc) + ' 0 0 0 ' + f1(x + nc) + ' ' + f1(y) + 'Z';
    }
    if (shape === 'dripping') {
      var rr = 14;
      return 'M' + f1(x + rr) + ' ' + f1(y) + 'Q' + f1(mx) + ' ' + f1(y - 4) + ' ' + f1(x2 - rr) + ' ' + f1(y) +
        'Q' + f1(x2) + ' ' + f1(y) + ' ' + f1(x2) + ' ' + f1(y + rr) + 'L' + f1(x2) + ' ' + f1(y2 - 8) +
        'Q' + f1(x2) + ' ' + f1(y2) + ' ' + f1(x2 - 10) + ' ' + f1(y2) +
        'L' + f1(x + 10) + ' ' + f1(y2) + 'Q' + f1(x) + ' ' + f1(y2) + ' ' + f1(x) + ' ' + f1(y2 - 8) +
        'L' + f1(x) + ' ' + f1(y + rr) + 'Q' + f1(x) + ' ' + f1(y) + ' ' + f1(x + rr) + ' ' + f1(y) + 'Z';
    }
    if (shape === 'bone') {
      return 'M' + f1(x + 10) + ' ' + f1(y + 4) + 'L' + f1(x2 - 10) + ' ' + f1(y + 4) + 'L' + f1(x2 - 4) + ' ' + f1(y + 10) +
        'L' + f1(x2 - 4) + ' ' + f1(y2 - 10) + 'L' + f1(x2 - 10) + ' ' + f1(y2 - 4) + 'L' + f1(x + 10) + ' ' + f1(y2 - 4) +
        'L' + f1(x + 4) + ' ' + f1(y2 - 10) + 'L' + f1(x + 4) + ' ' + f1(y + 10) + 'Z';
    }
    if (shape === 'timber') {
      return 'M' + f1(x + 3) + ' ' + f1(y + 2) + 'L' + f1(x + w * 0.28) + ' ' + f1(y) + 'L' + f1(x + w * 0.31) + ' ' + f1(y + 4) + 'L' + f1(x + w * 0.35) + ' ' + f1(y + 1) +
        'L' + f1(x2 - 4) + ' ' + f1(y + 3) + 'L' + f1(x2) + ' ' + f1(y + 12) + 'L' + f1(x2 - 2) + ' ' + f1(my) + 'L' + f1(x2 + 1) + ' ' + f1(y2 - 10) +
        'L' + f1(x2 - 5) + ' ' + f1(y2 - 2) + 'L' + f1(x + w * 0.68) + ' ' + f1(y2) + 'L' + f1(x + w * 0.65) + ' ' + f1(y2 - 3) + 'L' + f1(x + w * 0.62) + ' ' + f1(y2) +
        'L' + f1(x + 5) + ' ' + f1(y2 - 1) + 'L' + f1(x) + ' ' + f1(y2 - 12) + 'L' + f1(x + 2) + ' ' + f1(my) + 'Z';
    }
    if (shape === 'wave') {
      var nW = Math.max(2, Math.round(w / 90)), seg = (w - 20) / nW;
      var d = 'M' + f1(x + 12) + ' ' + f1(y + 4);
      for (var i = 0; i < nW; i++) {
        var sx = x + 10 + i * seg;
        d += 'C' + f1(sx + seg * 0.3) + ' ' + f1(y - 7) + ' ' + f1(sx + seg * 0.7) + ' ' + f1(y + 8) + ' ' + f1(sx + seg) + ' ' + f1(y + 2);
      }
      d += 'Q' + f1(x2 + 3) + ' ' + f1(y + 2) + ' ' + f1(x2 + 1) + ' ' + f1(y + 16) +
        'C' + f1(x2 - 3) + ' ' + f1(my - 8) + ' ' + f1(x2 + 4) + ' ' + f1(my + 12) + ' ' + f1(x2) + ' ' + f1(y2 - 14) +
        'Q' + f1(x2) + ' ' + f1(y2 + 1) + ' ' + f1(x2 - 12) + ' ' + f1(y2 - 1);
      for (var j = nW - 1; j >= 0; j--) {
        var bx = x + 10 + j * seg;
        d += 'C' + f1(bx + seg * 0.7) + ' ' + f1(y2 + 5) + ' ' + f1(bx + seg * 0.3) + ' ' + f1(y2 - 5) + ' ' + f1(bx) + ' ' + f1(y2 - 1);
      }
      d += 'Q' + f1(x - 2) + ' ' + f1(y2) + ' ' + f1(x) + ' ' + f1(y2 - 14) +
        'C' + f1(x + 3) + ' ' + f1(my + 10) + ' ' + f1(x - 3) + ' ' + f1(my - 10) + ' ' + f1(x) + ' ' + f1(y + 16) +
        'Q' + f1(x) + ' ' + f1(y + 4) + ' ' + f1(x + 12) + ' ' + f1(y + 4) + 'Z';
      return d;
    }
    if (shape === 'flame') {
      return 'M' + f1(x + 10) + ' ' + f1(y + 5) + 'Q' + f1(mx) + ' ' + f1(y - 3) + ' ' + f1(x2 - 10) + ' ' + f1(y + 5) +
        'Q' + f1(x2 + 2) + ' ' + f1(y + 8) + ' ' + f1(x2) + ' ' + f1(y + 20) + 'L' + f1(x2 + 2) + ' ' + f1(y2 - 14) +
        'Q' + f1(x2) + ' ' + f1(y2) + ' ' + f1(x2 - 14) + ' ' + f1(y2) + 'L' + f1(x + 14) + ' ' + f1(y2) +
        'Q' + f1(x) + ' ' + f1(y2) + ' ' + f1(x - 2) + ' ' + f1(y2 - 14) + 'L' + f1(x) + ' ' + f1(y + 20) +
        'Q' + f1(x - 2) + ' ' + f1(y + 8) + ' ' + f1(x + 10) + ' ' + f1(y + 5) + 'Z';
    }
    if (shape === 'crystal') {
      var k = Math.min(18, w * 0.08, h * 0.16);
      return 'M' + f1(x + k * 0.85) + ' ' + f1(y) + 'L' + f1(x2 - k * 1.15) + ' ' + f1(y) + 'L' + f1(x2) + ' ' + f1(y + k) +
        'L' + f1(x2) + ' ' + f1(y2 - k * 0.9) + 'L' + f1(x2 - k * 0.85) + ' ' + f1(y2) + 'L' + f1(x + k * 1.1) + ' ' + f1(y2) +
        'L' + f1(x) + ' ' + f1(y2 - k * 1.05) + 'L' + f1(x) + ' ' + f1(y + k * 0.9) + 'Z';
    }
    if (shape === 'swept') {
      var sw = Math.min(12, w * 0.05);
      return 'M' + f1(x + sw + 10) + ' ' + f1(y + 1) + 'Q' + f1(mx) + ' ' + f1(y - 4) + ' ' + f1(x2 - 4) + ' ' + f1(y + 1) +
        'Q' + f1(x2 + 4) + ' ' + f1(y + 4) + ' ' + f1(x2 - sw * 0.4) + ' ' + f1(y + h * 0.35) +
        'L' + f1(x2 - sw) + ' ' + f1(y2 - 12) + 'Q' + f1(x2 - sw - 4) + ' ' + f1(y2) + ' ' + f1(x2 - sw - 18) + ' ' + f1(y2) +
        'L' + f1(x + 6) + ' ' + f1(y2 - 1) + 'Q' + f1(x - 4) + ' ' + f1(y2 - 3) + ' ' + f1(x + sw * 0.4) + ' ' + f1(y + h * 0.65) +
        'L' + f1(x + sw) + ' ' + f1(y + 12) + 'Q' + f1(x + sw + 2) + ' ' + f1(y + 1) + ' ' + f1(x + sw + 10) + ' ' + f1(y + 1) + 'Z';
    }
    if (shape === 'rock') {
      return 'M' + f1(x + 12) + ' ' + f1(y + 2) + 'L' + f1(x + w * 0.32) + ' ' + f1(y - 2) + 'L' + f1(x + w * 0.64) + ' ' + f1(y + 3) + 'L' + f1(x2 - 14) + ' ' + f1(y - 1) +
        'L' + f1(x2 + 1) + ' ' + f1(y + 14) + 'L' + f1(x2 - 2) + ' ' + f1(y + h * 0.48) + 'L' + f1(x2 + 2) + ' ' + f1(y2 - 16) +
        'L' + f1(x2 - 10) + ' ' + f1(y2 + 1) + 'L' + f1(x + w * 0.6) + ' ' + f1(y2 - 2) + 'L' + f1(x + w * 0.25) + ' ' + f1(y2 + 2) +
        'L' + f1(x + 8) + ' ' + f1(y2 - 2) + 'L' + f1(x - 2) + ' ' + f1(y2 - 18) + 'L' + f1(x + 2) + ' ' + f1(y + h * 0.44) + 'L' + f1(x - 1) + ' ' + f1(y + 15) + 'Z';
    }
    // default rect rounded
    var r = 6;
    return 'M' + f1(x + r) + ' ' + f1(y) + 'H' + f1(x2 - r) + 'Q' + f1(x2) + ' ' + f1(y) + ' ' + f1(x2) + ' ' + f1(y + r) +
      'V' + f1(y2 - r) + 'Q' + f1(x2) + ' ' + f1(y2) + ' ' + f1(x2 - r) + ' ' + f1(y2) +
      'H' + f1(x + r) + 'Q' + f1(x) + ' ' + f1(y2) + ' ' + f1(x) + ' ' + f1(y2 - r) +
      'V' + f1(y + r) + 'Q' + f1(x) + ' ' + f1(y) + ' ' + f1(x + r) + ' ' + f1(y) + 'Z';
  }

  // ------------------------------------------------------------------ 2. BOX VECTOR ORNAMENTS
  // kind: 'node' | 'level' | 'box'
  function shapeOrnaments(shape, r, th, kind) {
    var x = r.x, y = r.y, w = r.w, h = r.h, x2 = x + w, y2 = y + h, mx = x + w / 2, my = y + h / 2;
    var small = (kind === 'level');
    var sc = small ? 0.72 : (kind === 'box' ? 0.9 : 1.0);
    var out = [];

    if (shape === 'wave') {
      // Bright rolling seafoam crest across top edge
      var nW = Math.max(2, Math.round(w / 72)), seg = (w - 18) / nW;
      var fd = 'M' + f1(x + 9) + ' ' + f1(y + 4);
      for (var i = 0; i < nW; i++) {
        var wx = x + 9 + i * seg;
        fd += 'C' + f1(wx + seg * 0.25) + ' ' + f1(y - 7 * sc) + ' ' + f1(wx + seg * 0.55) + ' ' + f1(y - 4 * sc) + ' ' + f1(wx + seg * 0.68) + ' ' + f1(y + 2) +
          'Q' + f1(wx + seg * 0.85) + ' ' + f1(y + 5) + ' ' + f1(wx + seg) + ' ' + f1(y + 2);
      }
      out.push('<path d="' + fd + '" fill="none" stroke="#dcfbff" stroke-width="' + f1(3.2 * sc) + '" stroke-linecap="round" opacity="0.95"/>');
      out.push('<path d="' + fd + '" fill="none" stroke="#42e6f5" stroke-width="' + f1(1.3 * sc) + '" stroke-linecap="round" opacity="0.8"/>');
      // Sculpted water droplets at corners
      out.push(vDrop(x2 - 4, y - 4 * sc, 5.2 * sc, '#38d8f2', '#e4fcff', '#fff'));
      if (!small) out.push(vDrop(x + 12, y2 + 6 * sc, 4.4 * sc, '#2cc2e4', '#e4fcff', '#fff'));
      out.push('<circle cx="' + f1(x + 6) + '" cy="' + f1(y - 4 * sc) + '" r="' + f1(3.2 * sc) + '" fill="#b8f6ff" opacity="0.85" stroke="#fff" stroke-width="0.7"/>');
      out.push('<circle cx="' + f1(x2 - 15) + '" cy="' + f1(y - 8 * sc) + '" r="' + f1(2.2 * sc) + '" fill="#e8fdff" opacity="0.8"/>');
    } else if (shape === 'flame') {
      // Unmistakable roaring layered flame tongues rising from the top edge!
      var flCount = Math.max(2, Math.floor((w - 30) / (small ? 36 : 42)));
      var rng = pRng(Math.round(w * 7 + h));
      for (var fi = 0; fi < flCount; fi++) {
        var fx = x + 22 + (w - 44) * (fi + 0.5) / flCount;
        var fh = (11 + rng() * 11) * sc;
        var fw = (16 + rng() * 7) * sc;
        out.push(vFlame(fx, y + 6, fw, fh, '#e02808', '#ff8c18', '#ffe96a'));
      }
      // Side corner flare tongues
      out.push(vFlame(x + 8, y + 10, 12 * sc, 15 * sc, '#d82008', '#ff7a14', '#ffe052'));
      out.push(vFlame(x2 - 8, y + 10, 12 * sc, 15 * sc, '#d82008', '#ff7a14', '#ffe052'));
      // Floating glowing ember sparks above
      out.push('<circle cx="' + f1(x + w * 0.28) + '" cy="' + f1(y - 12 * sc) + '" r="1.8" fill="#ffe678"/>');
      out.push('<circle cx="' + f1(x + w * 0.71) + '" cy="' + f1(y - 14 * sc) + '" r="1.5" fill="#ff9e2c"/>');
      out.push('<circle cx="' + f1(x + w * 0.52) + '" cy="' + f1(y - 16 * sc) + '" r="1.2" fill="#fff2a8"/>');
      // Subtle hot glow underline
      out.push('<line x1="' + f1(x + 12) + '" y1="' + f1(y2 - 2) + '" x2="' + f1(x2 - 12) + '" y2="' + f1(y2 - 2) + '" stroke="#ff821e" stroke-width="2" opacity="0.65"/>');
    } else if (shape === 'crystal') {
      // Thick frosted white snowdrift cap across the top edge
      var sd = 'M' + f1(x + 6) + ' ' + f1(y + 5) +
        'C' + f1(x + w * 0.15) + ' ' + f1(y - 5 * sc) + ' ' + f1(x + w * 0.3) + ' ' + f1(y - 1) + ' ' + f1(x + w * 0.45) + ' ' + f1(y - 4 * sc) +
        'C' + f1(x + w * 0.62) + ' ' + f1(y - 7 * sc) + ' ' + f1(x + w * 0.8) + ' ' + f1(y - 1) + ' ' + f1(x2 - 6) + ' ' + f1(y + 5) +
        'L' + f1(x2 - 10) + ' ' + f1(y + 9) + 'Q' + f1(mx) + ' ' + f1(y + 4) + ' ' + f1(x + 10) + ' ' + f1(y + 9) + 'Z';
      out.push('<path d="' + sd + '" fill="#eefaff" stroke="#9be4ff" stroke-width="1"/>');
      // Sharp jagged hanging icicles along the bottom edge (outside center upgrade badge row!)
      var ics = small ? [[0.18, 12], [0.46, 15], [0.78, 11]] : [[0.08, 16], [0.16, 10], [0.24, 13], [0.76, 13], [0.84, 10], [0.92, 16]];
      ics.forEach(function (ic) {
        var ix = x + w * ic[0], il = ic[1] * sc, iw = 4.6 * sc;
        out.push('<polygon points="' + f1(ix - iw) + ',' + f1(y2 - 2) + ' ' + f1(ix + iw) + ',' + f1(y2 - 2) + ' ' + f1(ix) + ',' + f1(y2 + il) + '" fill="#b8eeff" stroke="#fff" stroke-width="0.9"/>');
        out.push('<polygon points="' + f1(ix) + ',' + f1(y2 - 2) + ' ' + f1(ix + iw * 0.85) + ',' + f1(y2 - 2) + ' ' + f1(ix) + ',' + f1(y2 + il) + '" fill="#64c8f2" opacity="0.55"/>');
      });
      // Corner snowflake glint
      out.push(vSnowflake(x + 6, y + 6, 8.5 * sc, '#ffffff', 1.2));
      out.push(vSnowflake(x2 - 6, y + 6, 6.5 * sc, '#d6f5ff', 1.0));
    } else if (shape === 'swept') {
      // Sweeping zephyr swirl curls unfurling off opposite corners
      out.push(vSpiral(x2 + 2, y + 4, 1.5, 9.5 * sc, 1.5, 0.5, 1, '#d8fff0', 2.0 * sc));
      out.push(vSpiral(x - 2, y2 - 4, 1.5, 8.5 * sc, 1.4, 3.6, -1, '#98eed8', 1.8 * sc));
      // Horizontal streaming gust ribbons trailing off right/left
      out.push('<path d="M' + f1(x + w * 0.25) + ' ' + f1(y - 3) + 'Q' + f1(mx) + ' ' + f1(y - 9 * sc) + ' ' + f1(x2 - 14) + ' ' + f1(y - 2) + '" fill="none" stroke="#c8fae8" stroke-width="' + f1(1.8 * sc) + '" stroke-linecap="round" opacity="0.9"/>');
      out.push('<path d="M' + f1(x + 10) + ' ' + f1(y2 + 4) + 'Q' + f1(mx) + ' ' + f1(y2 + 9 * sc) + ' ' + f1(x2 - w * 0.2) + ' ' + f1(y2 + 3) + '" fill="none" stroke="#8be4d0" stroke-width="' + f1(1.4 * sc) + '" stroke-linecap="round" opacity="0.8"/>');
      // Tiny drifting green breeze leaf
      out.push(vLeaf(x2 + 6 * sc, y + 18 * sc, 5.5 * sc, -24, '#a8f2b8', '#448a62'));
      if (!small) out.push(vLeaf(x - 7 * sc, y + 14 * sc, 4.5 * sc, 28, '#c8f8d2', '#448a62'));
    } else if (shape === 'rock') {
      // Draped lush emerald moss clusters across top stone ledges
      var mosses = [[x + 18, y + 2, 7.5], [x + 28, y + 1, 5.5], [x2 - 24, y + 2, 7], [x2 - 14, y + 3, 5]];
      mosses.forEach(function (m, idx) {
        out.push('<circle cx="' + f1(m[0]) + '" cy="' + f1(m[1]) + '" r="' + f1(m[2] * sc) + '" fill="' + (idx % 2 === 0 ? '#68a83c' : '#86c852') + '" stroke="#2c4e18" stroke-width="0.9"/>');
      });
      // Carved fracture cracks into the corners of the slab
      out.push('<path d="M' + f1(x + 28) + ' ' + f1(y + 1) + 'L' + f1(x + 33) + ' ' + f1(y + 10) + 'L' + f1(x + 26) + ' ' + f1(y + 16) + '" fill="none" stroke="#24160a" stroke-width="1.6" stroke-linecap="round"/>');
      out.push('<path d="M' + f1(x2 - 34) + ' ' + f1(y2 - 1) + 'L' + f1(x2 - 28) + ' ' + f1(y2 - 11) + 'L' + f1(x2 - 38) + ' ' + f1(y2 - 16) + '" fill="none" stroke="#24160a" stroke-width="1.5" stroke-linecap="round"/>');
      // Stacked pebbles at bottom-right shoulder
      out.push('<ellipse cx="' + f1(x2 + 2) + '" cy="' + f1(y2 - 6) + '" rx="' + f1(6 * sc) + '" ry="' + f1(4.2 * sc) + '" fill="#9c7648" stroke="#2e1e0e" stroke-width="1"/>');
    } else if (shape === 'shield') {
      // Golden royal fleur-de-lis crest on top center
      var fc = sc * 0.9;
      out.push('<g transform="translate(' + f1(mx) + ' ' + f1(y + 2) + ') scale(' + f1(fc) + ')">' +
        '<path d="M0 -13C3 -8 4 -3 0 0C-4 -3 -3 -8 0 -13Z M-9 -6C-4 -7 -2 -3 -1 0C-6 0 -9 -2 -9 -6Z M9 -6C4 -7 2 -3 1 0C6 0 9 -2 9 -6Z M-6 2H6V5H-6Z" fill="#f7d06b" stroke="#4e2f0c" stroke-width="1.1"/></g>');
      // Brass corner shield studs
      [[x + 4, y + 6], [x2 - 4, y + 6], [x + 8, y2 - 6], [x2 - 8, y2 - 6]].forEach(function (pt) {
        out.push('<circle cx="' + f1(pt[0]) + '" cy="' + f1(pt[1]) + '" r="' + f1(3 * sc) + '" fill="#f4cf6e" stroke="#4a2e0e" stroke-width="1"/>');
      });
    } else if (shape === 'arch') {
      // Low carved golden pediment gable cap on top edge
      var pw = Math.min(w * 0.55, 110);
      out.push('<polygon points="' + f1(mx - pw / 2) + ',' + f1(y + 2) + ' ' + f1(mx) + ',' + f1(y - 8 * sc) + ' ' + f1(mx + pw / 2) + ',' + f1(y + 2) + '" fill="#265445" stroke="#f0cb66" stroke-width="1.4"/>');
      out.push('<circle cx="' + f1(mx) + '" cy="' + f1(y - 2.5 * sc) + '" r="' + f1(2.5 * sc) + '" fill="#ffe799"/>');
      // Subtle fluted stone side pillar capitals
      [x - 2, x2 - 4].forEach(function (px) {
        out.push('<rect x="' + f1(px) + '" y="' + f1(y + 2) + '" width="6" height="6" fill="#d8c89c" stroke="#5c4618" stroke-width="0.9"/>');
        out.push('<rect x="' + f1(px) + '" y="' + f1(y2 - 8) + '" width="6" height="6" fill="#d8c89c" stroke="#5c4618" stroke-width="0.9"/>');
      });
    } else if (shape === 'chamfer') {
      // Glowing cyan angled corner HUD brackets & amber telemetry pips
      var bl = 15 * sc;
      var brs = [
        'M' + f1(x - 3) + ' ' + f1(y + bl) + 'V' + f1(y + 10) + 'L' + f1(x + 10) + ' ' + f1(y - 3) + 'H' + f1(x + bl + 6),
        'M' + f1(x2 - bl - 6) + ' ' + f1(y - 3) + 'H' + f1(x2 - 10) + 'L' + f1(x2 + 3) + ' ' + f1(y + 10) + 'V' + f1(y + bl),
        'M' + f1(x - 3) + ' ' + f1(y2 - bl) + 'V' + f1(y2 - 10) + 'L' + f1(x + 10) + ' ' + f1(y2 + 3) + 'H' + f1(x + bl + 6),
        'M' + f1(x2 - bl - 6) + ' ' + f1(y2 + 3) + 'H' + f1(x2 - 10) + 'L' + f1(x2 + 3) + ' ' + f1(y2 - 10) + 'V' + f1(y2 - bl)
      ];
      out.push('<path d="' + brs.join(' ') + '" fill="none" stroke="#58f2ff" stroke-width="1.8" stroke-linecap="square" opacity="0.9"/>');
      out.push('<rect x="' + f1(mx - 14) + '" y="' + f1(y - 2) + '" width="28" height="3.2" fill="#ffaa33" opacity="0.9"/>');
    } else if (shape === 'spiked') {
      // Curved obsidian demon horns bursting from corners!
      var hs = 11 * sc;
      out.push('<path d="M' + f1(x + 4) + ' ' + f1(y + 10) + 'Q' + f1(x - hs * 0.8) + ' ' + f1(y - hs * 0.3) + ' ' + f1(x - hs * 0.3) + ' ' + f1(y - hs * 1.1) + 'Q' + f1(x + 4) + ' ' + f1(y - hs * 0.2) + ' ' + f1(x + 14) + ' ' + f1(y + 4) + 'Z" fill="#2c0e0e" stroke="#ff7a28" stroke-width="1.2"/>');
      out.push('<path d="M' + f1(x2 - 4) + ' ' + f1(y + 10) + 'Q' + f1(x2 + hs * 0.8) + ' ' + f1(y - hs * 0.3) + ' ' + f1(x2 + hs * 0.3) + ' ' + f1(y - hs * 1.1) + 'Q' + f1(x2 - 4) + ' ' + f1(y - hs * 0.2) + ' ' + f1(x2 - 14) + ' ' + f1(y + 4) + 'Z" fill="#2c0e0e" stroke="#ff7a28" stroke-width="1.2"/>');
      out.push('<polygon points="' + f1(mx - 7 * sc) + ',' + f1(y + 4) + ' ' + f1(mx) + ',' + f1(y - 10 * sc) + ' ' + f1(mx + 7 * sc) + ',' + f1(y + 4) + '" fill="#260c0c" stroke="#ff9a38" stroke-width="1.2"/>');
      out.push('<circle cx="' + f1(mx) + '" cy="' + f1(y + 2) + '" r="2.2" fill="#ffe066"/>');
    } else if (shape === 'organic') {
      // Bioluminescent curling xeno tendrils & glowing spore bulbs
      out.push('<path d="M' + f1(x + 8) + ' ' + f1(y + 6) + 'Q' + f1(x - 10 * sc) + ' ' + f1(y - 6 * sc) + ' ' + f1(x + 2) + ' ' + f1(y - 11 * sc) + '" fill="none" stroke="#9cff44" stroke-width="2" stroke-linecap="round"/>');
      out.push('<path d="M' + f1(x2 - 8) + ' ' + f1(y + 6) + 'Q' + f1(x2 + 10 * sc) + ' ' + f1(y - 6 * sc) + ' ' + f1(x2 - 2) + ' ' + f1(y - 11 * sc) + '" fill="none" stroke="#c870ff" stroke-width="2" stroke-linecap="round"/>');
      out.push('<circle cx="' + f1(x + 2) + '" cy="' + f1(y - 11 * sc) + '" r="' + f1(3 * sc) + '" fill="#b4ff5c"/>');
      out.push('<circle cx="' + f1(x2 - 2) + '" cy="' + f1(y - 11 * sc) + '" r="' + f1(3 * sc) + '" fill="#dc9cff"/>');
    } else if (shape === 'celestial') {
      // Sparkling 4-point silver stars nestled in concave corners + crescent accent
      [[x + 2, y + 2], [x2 - 2, y + 2], [x + 2, y2 - 2], [x2 - 2, y2 - 2]].forEach(function (pt) {
        out.push(vStar4(pt[0], pt[1], 5.6 * sc, '#f8e69a', '#6874aa'));
      });
      out.push('<g transform="translate(' + f1(mx) + ' ' + f1(y - 2) + ')">' + vCrescent(0, 0, 6.2 * sc, '#fff2b0', th.colors.bgTop) + '</g>');
    } else if (shape === 'dripping') {
      // Unmistakable hanging glossy crimson blood drips from the bottom edge!
      var drips = small ? [[0.22, 13], [0.55, 17], [0.82, 10]] : [[0.09, 17], [0.18, 11], [0.81, 12], [0.9, 19]];
      drips.forEach(function (dp) {
        var dx = x + w * dp[0], dl = dp[1] * sc;
        out.push('<path d="M' + f1(dx - 5.2 * sc) + ' ' + f1(y2 - 3) + 'C' + f1(dx - 1.4 * sc) + ' ' + f1(y2 + dl * 0.28) + ' ' + f1(dx - 1.2 * sc) + ' ' + f1(y2 + dl * 0.58) + ' ' + f1(dx - 3.4 * sc) + ' ' + f1(y2 + dl * 0.8) +
          'A' + f1(3.4 * sc) + ' ' + f1(3.4 * sc) + ' 0 1 0 ' + f1(dx + 3.4 * sc) + ' ' + f1(y2 + dl * 0.8) +
          'C' + f1(dx + 1.2 * sc) + ' ' + f1(y2 + dl * 0.58) + ' ' + f1(dx + 1.4 * sc) + ' ' + f1(y2 + dl * 0.28) + ' ' + f1(dx + 5.2 * sc) + ' ' + f1(y2 - 3) + 'Z" fill="#cf1022" stroke="#ff8a92" stroke-width="0.6"/>');
        out.push('<circle cx="' + f1(dx - 1 * sc) + '" cy="' + f1(y2 + dl * 0.75) + '" r="' + f1(1.1 * sc) + '" fill="#ffd6da"/>');
      });
      // Small wrought-iron thorns on top corners
      out.push('<polygon points="' + f1(x + 22) + ',' + f1(y + 1) + ' ' + f1(x + 26) + ',' + f1(y - 7 * sc) + ' ' + f1(x + 30) + ',' + f1(y + 1) + '" fill="#26060a" stroke="#e02836" stroke-width="0.9"/>');
      out.push('<polygon points="' + f1(x2 - 30) + ',' + f1(y + 1) + ' ' + f1(x2 - 26) + ',' + f1(y - 7 * sc) + ' ' + f1(x2 - 22) + ',' + f1(y + 1) + '" fill="#26060a" stroke="#e02836" stroke-width="0.9"/>');
    } else if (shape === 'bone') {
      // Solidly attached crossed ivory bone ends + mini corner skull bosses!
      var kb = 4.2 * sc;
      [[x + 8, y + 8, -1, -1], [x2 - 8, y + 8, 1, -1], [x + 8, y2 - 8, -1, 1], [x2 - 8, y2 - 8, 1, 1]].forEach(function (c) {
        var ax = c[0], ay = c[1], bx = c[0] + c[2] * 6 * sc, by = c[1] + c[3] * 6 * sc;
        out.push('<line x1="' + f1(ax - c[2] * 3) + '" y1="' + f1(ay - c[3] * 3) + '" x2="' + f1(bx) + '" y2="' + f1(by) + '" stroke="#e8dec2" stroke-width="' + f1(4.2 * sc) + '" stroke-linecap="round"/>');
        out.push('<circle cx="' + f1(bx + c[2] * 1.8) + '" cy="' + f1(by - c[3] * 1.8) + '" r="' + f1(kb * 0.78) + '" fill="#e8dec2" stroke="#26221c" stroke-width="0.9"/>');
        out.push('<circle cx="' + f1(bx - c[2] * 1.8) + '" cy="' + f1(by + c[3] * 1.8) + '" r="' + f1(kb * 0.78) + '" fill="#e8dec2" stroke="#26221c" stroke-width="0.9"/>');
      });
      if (!small) out.push(vSkull(mx, y + 3, 18 * sc, '#ebe1c5', '#1c2220', '#7ff5d4'));
    } else if (shape === 'timber') {
      // Chopped projecting wooden log ends + leather strap X + tiny ivory tusk on top!
      out.push('<rect x="' + f1(x - 6 * sc) + '" y="' + f1(y + 10) + '" width="' + f1(8 * sc) + '" height="' + f1(12 * sc) + '" rx="2" fill="#7c4a22" stroke="#241408" stroke-width="1.1"/>');
      out.push('<rect x="' + f1(x2 - 2 * sc) + '" y="' + f1(y + 10) + '" width="' + f1(8 * sc) + '" height="' + f1(12 * sc) + '" rx="2" fill="#7c4a22" stroke="#241408" stroke-width="1.1"/>');
      // Curved ivory war tusks on top corners
      out.push('<path d="M' + f1(x + 14) + ' ' + f1(y + 4) + 'Q' + f1(x + 8) + ' ' + f1(y - 9 * sc) + ' ' + f1(x + 22) + ' ' + f1(y - 10 * sc) + 'Q' + f1(x + 16) + ' ' + f1(y - 2) + ' ' + f1(x + 21) + ' ' + f1(y + 4) + 'Z" fill="#efe2c2" stroke="#3e2c18" stroke-width="1"/>');
      out.push('<path d="M' + f1(x2 - 14) + ' ' + f1(y + 4) + 'Q' + f1(x2 - 8) + ' ' + f1(y - 9 * sc) + ' ' + f1(x2 - 22) + ' ' + f1(y - 10 * sc) + 'Q' + f1(x2 - 16) + ' ' + f1(y - 2) + ' ' + f1(x2 - 21) + ' ' + f1(y + 4) + 'Z" fill="#efe2c2" stroke="#3e2c18" stroke-width="1"/>');
    }
    return out.join('');
  }

  // ------------------------------------------------------------------ 3. BACKGROUND PATTERNS (vector, PDF-friendly!)
  function bgLayerSVG(ctx, th, W, H) {
    var key = presetKey(th), c = th.colors;
    var pid = 'ttm-bgp-' + safeId(key) + '-' + (ctx.n++);
    var pat = '', extra = '';

    if (key === 'water') {
      pat = '<pattern id="' + pid + '" width="160" height="90" patternUnits="userSpaceOnUse">' +
        '<path d="M0 30 Q40 8 80 30 T160 30" fill="none" stroke="#42e6f5" stroke-width="2.8" opacity="0.28"/>' +
        '<path d="M0 62 Q40 40 80 62 T160 62" fill="none" stroke="#b6f8ff" stroke-width="1.8" opacity="0.16"/>' +
        '<path d="M-20 82 Q20 64 60 82 T140 82 T220 82" fill="none" stroke="#1ca2c8" stroke-width="2.2" opacity="0.2"/>' +
        '<circle cx="28" cy="18" r="5" fill="none" stroke="#b8f8ff" stroke-width="1.2" opacity="0.22"/>' +
        '<circle cx="118" cy="48" r="7.5" fill="none" stroke="#7ceeff" stroke-width="1.3" opacity="0.18"/>' +
        '<circle cx="96" cy="14" r="3" fill="#d8fcff" opacity="0.18"/>' +
        vDrop(140, 26, 5.5, '#42e6f5', '', '#fff').replace(/opacity="0.85"/g, 'opacity="0.22"').replace(/fill="/g, 'fill-opacity="0.16" fill="') +
        '</pattern>';
      // Large unmistakable layered ocean wave crests sweeping along the bottom
      extra = '<path d="M0 ' + f1(H - 65) + ' Q' + f1(W * 0.16) + ' ' + f1(H - 125) + ' ' + f1(W * 0.33) + ' ' + f1(H - 68) + ' T' + f1(W * 0.67) + ' ' + f1(H - 72) + ' T' + f1(W) + ' ' + f1(H - 60) + ' V' + H + ' H0 Z" fill="#18a8d0" opacity="0.15"/>' +
        '<path d="M0 ' + f1(H - 38) + ' Q' + f1(W * 0.2) + ' ' + f1(H - 80) + ' ' + f1(W * 0.4) + ' ' + f1(H - 40) + ' T' + f1(W * 0.8) + ' ' + f1(H - 42) + ' T' + f1(W) + ' ' + f1(H - 30) + ' V' + H + ' H0 Z" fill="#5ce8ff" opacity="0.13"/>';
    } else if (key === 'fire') {
      pat = '<pattern id="' + pid + '" width="120" height="120" patternUnits="userSpaceOnUse">' +
        vFlame(30, 118, 34, 48, '#ff5a14', '#ffa424', '').replace(/fill="/g, 'fill-opacity="0.14" fill="') +
        vFlame(90, 86, 26, 38, '#e02808', '#ff8218', '').replace(/fill="/g, 'fill-opacity="0.12" fill="') +
        '<circle cx="18" cy="28" r="2.8" fill="#ffd858" opacity="0.28"/>' +
        '<circle cx="62" cy="52" r="2.2" fill="#ff8a28" opacity="0.26"/>' +
        '<circle cx="104" cy="22" r="3.2" fill="#ffbe40" opacity="0.24"/>' +
        '<path d="M16 48 L22 34 M74 102 L82 84 M102 74 L108 60" stroke="#ffe066" stroke-width="1.4" stroke-linecap="round" opacity="0.2"/>' +
        '</pattern>';
      // Dramatic warm rising inferno glow & tall flame silhouettes at bottom
      var fg = 'ttm-fire-bg-' + (ctx.n++);
      ctx.defs.push('<linearGradient id="' + fg + '" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#ff4810" stop-opacity="0.26"/><stop offset="0.55" stop-color="#ff8218" stop-opacity="0.06"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>');
      extra = '<rect width="' + W + '" height="' + H + '" fill="url(#' + fg + ')"/>';
      var cnt = Math.max(4, Math.floor(W / 180));
      for (var i = 0; i < cnt; i++) {
        var fx = (i + 0.5) * W / cnt;
        extra += vFlame(fx, H + 6, 150, 95 + (i % 2) * 35, '#ff4810', '#ff9e24', '').replace(/fill="/g, 'fill-opacity="0.15" fill="');
      }
    } else if (key === 'ice') {
      pat = '<pattern id="' + pid + '" width="150" height="150" patternUnits="userSpaceOnUse">' +
        vSnowflake(38, 38, 22, '#cceeff', 1.4).replace(/stroke="/g, 'stroke-opacity="0.22" stroke="') +
        vSnowflake(112, 108, 16, '#ffffff', 1.2).replace(/stroke="/g, 'stroke-opacity="0.18" stroke="') +
        vSnowflake(120, 32, 8, '#a6e4ff', 1.0).replace(/stroke="/g, 'stroke-opacity="0.2" stroke="') +
        '<polygon points="10,120 34,90 46,128" fill="#82dcff" opacity="0.1"/>' +
        '<polygon points="62,10 88,36 70,56" fill="#ccf4ff" opacity="0.08"/>' +
        '<circle cx="64" cy="96" r="2.2" fill="#fff" opacity="0.25"/><circle cx="18" cy="78" r="1.6" fill="#fff" opacity="0.22"/>' +
        '</pattern>';
      // Giant crisp frost corner snowflakes & diagonal glacier light shafts
      extra = '<polygon points="0,0 ' + f1(W * 0.28) + ',0 ' + f1(W * 0.12) + ',' + H + ' 0,' + H + '" fill="#a8e8ff" opacity="0.06"/>' +
        vSnowflake(40, 40, 88, '#e8fbff', 2.4).replace(/stroke="/g, 'stroke-opacity="0.12" stroke="') +
        vSnowflake(W - 50, H - 50, 96, '#8ce4ff', 2.6).replace(/stroke="/g, 'stroke-opacity="0.12" stroke="');
    } else if (key === 'wind') {
      pat = '<pattern id="' + pid + '" width="200" height="110" patternUnits="userSpaceOnUse">' +
        '<path d="M0 36 C55 12 105 56 160 28 C178 18 190 22 200 36" fill="none" stroke="#c8fae8" stroke-width="2.6" opacity="0.26"/>' +
        '<path d="M0 78 C60 58 110 98 170 72" fill="none" stroke="#82e2cc" stroke-width="1.8" opacity="0.18"/>' +
        vSpiral(172, 26, 2, 13, 1.5, 0.3, 1, '#d8fff0', 1.6).replace(/stroke="/g, 'stroke-opacity="0.2" stroke="') +
        vLeaf(54, 62, 10, -22, '#9eeab8', '#488a68').replace(/fill="/g, 'fill-opacity="0.2" fill="') +
        vLeaf(138, 92, 8, 18, '#c8f8d6', '').replace(/fill="/g, 'fill-opacity="0.16" fill="') +
        '</pattern>';
      extra = '<path d="M-20 ' + f1(H * 0.32) + ' C' + f1(W * 0.25) + ' ' + f1(H * 0.14) + ' ' + f1(W * 0.55) + ' ' + f1(H * 0.5) + ' ' + f1(W + 20) + ' ' + f1(H * 0.24) + '" fill="none" stroke="#d8fff0" stroke-width="5" opacity="0.09"/>' +
        '<path d="M-20 ' + f1(H * 0.72) + ' C' + f1(W * 0.3) + ' ' + f1(H * 0.88) + ' ' + f1(W * 0.65) + ' ' + f1(H * 0.56) + ' ' + f1(W + 20) + ' ' + f1(H * 0.76) + '" fill="none" stroke="#8ce4d0" stroke-width="4" opacity="0.09"/>';
    } else if (key === 'earth') {
      // Cracked polygonal stone earth plates + sedimentary strata + mountain silhouettes
      pat = '<pattern id="' + pid + '" width="150" height="150" patternUnits="userSpaceOnUse">' +
        '<path d="M0 0 L48 22 L92 6 L150 0 M48 22 L38 78 L86 96 L112 52 L92 6 M38 78 L0 94 M86 96 L96 150 M112 52 L150 68 M0 94 L38 150" fill="none" stroke="#0d0804" stroke-width="2.6" opacity="0.45"/>' +
        '<path d="M2 2 L48 24 L92 8" fill="none" stroke="#d9b066" stroke-width="1" opacity="0.16"/>' +
        '<polygon points="48,22 92,6 112,52 86,96 38,78" fill="#8f6a3c" opacity="0.08"/>' +
        '<circle cx="24" cy="48" r="5" fill="#6ea842" opacity="0.16"/>' +
        '<circle cx="122" cy="118" r="4" fill="#c29a58" opacity="0.16"/>' +
        '<circle cx="132" cy="126" r="2.6" fill="#6ea842" opacity="0.14"/>' +
        '</pattern>';
      extra = '<polygon points="0,' + H + ' 0,' + f1(H - 60) + ' ' + f1(W * 0.16) + ',' + f1(H - 130) + ' ' + f1(W * 0.3) + ',' + f1(H - 72) + ' ' + f1(W * 0.48) + ',' + f1(H - 145) + ' ' + f1(W * 0.68) + ',' + f1(H - 68) + ' ' + f1(W * 0.85) + ',' + f1(H - 122) + ' ' + W + ',' + f1(H - 55) + ' ' + W + ',' + H + '" fill="#7c5a32" opacity="0.22"/>';
    } else if (key === 'medieval') {
      // Ashlar castle stone masonry + faint golden heraldic diamond lattice
      pat = '<pattern id="' + pid + '" width="120" height="80" patternUnits="userSpaceOnUse">' +
        '<path d="M0 0H120 M0 40H120 M60 0V40 M0 40V80 M120 40V80" fill="none" stroke="#f0c874" stroke-width="1" opacity="0.12"/>' +
        '<polygon points="60,8 72,20 60,32 48,20" fill="none" stroke="#c8943a" stroke-width="1" opacity="0.14"/>' +
        '<polygon points="0,48 12,60 0,72 -12,60" fill="none" stroke="#b8322a" stroke-width="1" opacity="0.12"/>' +
        '<rect x="2" y="2" width="56" height="36" fill="#5e3e1e" opacity="0.06"/>' +
        '</pattern>';
    } else if (key === 'temple') {
      // Sacred carved sandstone & jade mosaic tile + golden sunburst
      pat = '<pattern id="' + pid + '" width="120" height="120" patternUnits="userSpaceOnUse">' +
        '<rect x="4" y="4" width="112" height="112" fill="none" stroke="#e8c86a" stroke-width="1" opacity="0.14"/>' +
        '<polygon points="60,12 108,60 60,108 12,60" fill="none" stroke="#d8b85a" stroke-width="1.2" opacity="0.14"/>' +
        '<circle cx="60" cy="60" r="18" fill="none" stroke="#f0d478" stroke-width="1.1" opacity="0.14"/>' +
        '<circle cx="60" cy="60" r="4" fill="#f0d478" opacity="0.16"/>' +
        '</pattern>';
      var sg = 'ttm-sun-bg-' + (ctx.n++);
      ctx.defs.push('<radialGradient id="' + sg + '" cx="0.5" cy="0.05" r="0.65"><stop offset="0" stop-color="#f5d97c" stop-opacity="0.18"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>');
      extra = '<rect width="' + W + '" height="' + H + '" fill="url(#' + sg + ')"/>';
    } else if (key === 'space') {
      // Crisp sci-fi hexagonal HUD grid + starfield + radar horizon arc
      pat = '<pattern id="' + pid + '" width="90" height="104" patternUnits="userSpaceOnUse">' +
        '<polygon points="45,4 86,28 86,76 45,100 4,76 4,28" fill="none" stroke="#3be2ff" stroke-width="1" opacity="0.15"/>' +
        '<circle cx="45" cy="4" r="1.8" fill="#7ff3ff" opacity="0.28"/>' +
        '<circle cx="22" cy="54" r="1.1" fill="#fff" opacity="0.25"/>' +
        '<circle cx="72" cy="36" r="1" fill="#ffaa33" opacity="0.2"/>' +
        '</pattern>';
      extra = '<ellipse cx="' + f1(W * 0.5) + '" cy="' + f1(H + 140) + '" rx="' + f1(W * 0.72) + '" ry="240" fill="none" stroke="#38e4ff" stroke-width="2" opacity="0.16"/>';
    } else if (key === 'demonic') {
      // Cracked volcanic brimstone basalt plates + glowing magma fissures
      pat = '<pattern id="' + pid + '" width="150" height="150" patternUnits="userSpaceOnUse">' +
        '<path d="M0 40 L42 62 L76 34 L120 68 L150 40 M42 62 L52 118 L18 150 M76 34 L68 0 M120 68 L138 122 L150 130" fill="none" stroke="#ff5e18" stroke-width="2.8" opacity="0.28"/>' +
        '<path d="M0 40 L42 62 L76 34 L120 68 L150 40" fill="none" stroke="#ffd858" stroke-width="0.9" opacity="0.18"/>' +
        '<circle cx="26" cy="96" r="2.2" fill="#ff9e2c" opacity="0.28"/><circle cx="104" cy="18" r="1.8" fill="#ff6a18" opacity="0.3"/>' +
        '</pattern>';
      var mg = 'ttm-mag-bg-' + (ctx.n++);
      ctx.defs.push('<radialGradient id="' + mg + '" cx="0.5" cy="1" r="0.7"><stop offset="0" stop-color="#ff4410" stop-opacity="0.22"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>');
      extra = '<rect width="' + W + '" height="' + H + '" fill="url(#' + mg + ')"/>';
    } else if (key === 'alien') {
      // Bioluminescent organic hive cells + floating acid spores
      pat = '<pattern id="' + pid + '" width="130" height="130" patternUnits="userSpaceOnUse">' +
        '<ellipse cx="36" cy="40" rx="28" ry="20" fill="none" stroke="#9e4cff" stroke-width="2" opacity="0.22"/>' +
        '<ellipse cx="96" cy="92" rx="24" ry="18" fill="none" stroke="#8cff3c" stroke-width="1.6" opacity="0.18"/>' +
        '<circle cx="36" cy="40" r="8" fill="#8cff3c" opacity="0.14"/>' +
        '<circle cx="96" cy="92" r="6" fill="#c466ff" opacity="0.18"/>' +
        '<path d="M58 46 Q78 62 82 78" fill="none" stroke="#8cff3c" stroke-width="1.4" opacity="0.16"/>' +
        '<circle cx="106" cy="24" r="3.4" fill="#9cff44" opacity="0.2"/>' +
        '</pattern>';
    } else if (key === 'night') {
      // Rich starry night sky + sweeping Milky-Way band + large watermark crescent moon
      pat = '<pattern id="' + pid + '" width="160" height="140" patternUnits="userSpaceOnUse">' +
        vStar4(32, 34, 7.5, '#f8e6a0', '').replace(/fill="/g, 'fill-opacity="0.34" fill="') +
        vStar4(118, 92, 6, '#e2eaff', '').replace(/fill="/g, 'fill-opacity="0.3" fill="') +
        vStar4(134, 24, 3.8, '#dce6ff', '').replace(/fill="/g, 'fill-opacity="0.28" fill="') +
        '<circle cx="76" cy="68" r="1.5" fill="#fff" opacity="0.3"/><circle cx="18" cy="112" r="1.2" fill="#e8ecff" opacity="0.28"/>' +
        '<circle cx="88" cy="18" r="1.1" fill="#fff" opacity="0.22"/><circle cx="62" cy="126" r="1.8" fill="#f8e6a0" opacity="0.24"/>' +
        '<path d="M32 34 L76 68 L118 92" fill="none" stroke="#9eb2ff" stroke-width="0.7" stroke-dasharray="3 4" opacity="0.18"/>' +
        '</pattern>';
      extra = '<g opacity="0.22">' + vCrescent(W - 92, Math.min(200, H * 0.45), 54, '#fff0b2', c.bgTop) + '</g>';
    } else if (key === 'blood') {
      // Branching dark crimson veins + falling glossy blood droplets
      pat = '<pattern id="' + pid + '" width="140" height="140" patternUnits="userSpaceOnUse">' +
        '<path d="M18 0 Q26 42 12 78 T26 140 M12 78 Q38 86 58 106 M104 0 Q92 48 110 88 T96 140 M110 88 Q88 94 74 114" fill="none" stroke="#d81c2e" stroke-width="2" opacity="0.2"/>' +
        vDrop(64, 42, 6, '#e0182a', '', '#ffb8be').replace(/opacity="0.85"/g, 'opacity="0.2"').replace(/fill="/g, 'fill-opacity="0.2" fill="') +
        vDrop(126, 114, 4.5, '#ff3a4a', '', '#ffd0d4').replace(/opacity="0.85"/g, 'opacity="0.2"').replace(/fill="/g, 'fill-opacity="0.18" fill="') +
        '</pattern>';
    } else if (key === 'bones') {
      // Crypt flagstones + subtle eerie skull watermarks + teal spirit wisps
      pat = '<pattern id="' + pid + '" width="170" height="140" patternUnits="userSpaceOnUse">' +
        '<rect x="2" y="2" width="80" height="66" fill="none" stroke="#8ab8a8" stroke-width="1" opacity="0.1"/>' +
        '<rect x="86" y="70" width="80" height="66" fill="none" stroke="#8ab8a8" stroke-width="1" opacity="0.1"/>' +
        '<g opacity="0.13">' + vSkull(42, 36, 26, '#e6dcc0', '#101818', '#7ff5d4') + '</g>' +
        '<path d="M108 32 Q128 16 148 34 T168 28" fill="none" stroke="#7ff5d4" stroke-width="2" opacity="0.14"/>' +
        '<circle cx="132" cy="96" r="10" fill="#7ff5d4" opacity="0.06"/>' +
        '</pattern>';
    } else if (key === 'barbarian') {
      // Rough tree bark / weathered dark timber planks + diagonal war-paint slashes
      pat = '<pattern id="' + pid + '" width="140" height="100" patternUnits="userSpaceOnUse">' +
        '<path d="M0 14 Q35 20 70 12 T140 16 M0 42 Q40 36 80 46 T140 40 M0 74 Q35 80 75 70 T140 76" fill="none" stroke="#d08844" stroke-width="2" opacity="0.16"/>' +
        '<path d="M0 28 H140 M0 58 H140 M0 90 H140" fill="none" stroke="#0d0704" stroke-width="1.6" opacity="0.3"/>' +
        '<path d="M22 18 L34 42 M30 16 L42 40 M98 62 L110 86" fill="none" stroke="#ea9e42" stroke-width="2.2" stroke-linecap="round" opacity="0.14"/>' +
        '</pattern>';
    }

    if (pat) ctx.defs.push(pat);
    return (pat ? '<rect width="' + W + '" height="' + H + '" fill="url(#' + pid + ')" pointer-events="none"/>' : '') + extra;
  }

  // ------------------------------------------------------------------ 4. TYPE BADGE SHAPES
  function themedBadgePath(badgeStyle, type, cx, cy, s) {
    var h = s / 2;
    if (type === 'unit') {
      // All units stay recognisably circular/rounded-medallion, with subtle theme styling
      return '<circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(h) + '"';
    }
    if (type === 'ability') {
      if (badgeStyle === 'droplet' || badgeStyle === 'drop') {
        var r = h * 0.88;
        return '<path d="M' + f1(cx) + ' ' + f1(cy - h * 1.05) +
          'C' + f1(cx + r * 0.55) + ' ' + f1(cy - r * 0.2) + ' ' + f1(cx + r) + ' ' + f1(cy + r * 0.15) + ' ' + f1(cx + r) + ' ' + f1(cy + r * 0.35) +
          'A' + f1(r) + ' ' + f1(r) + ' 0 1 1 ' + f1(cx - r) + ' ' + f1(cy + r * 0.35) +
          'C' + f1(cx - r) + ' ' + f1(cy + r * 0.15) + ' ' + f1(cx - r * 0.55) + ' ' + f1(cy - r * 0.2) + ' ' + f1(cx) + ' ' + f1(cy - h * 1.05) + 'Z"';
      }
      if (badgeStyle === 'moon') {
        var sp = [];
        for (var i = 0; i < 16; i++) {
          var a = i * Math.PI / 8 - Math.PI / 2, rr = (i % 2 === 0) ? h : h * 0.62;
          sp.push(f1(cx + Math.cos(a) * rr) + ',' + f1(cy + Math.sin(a) * rr));
        }
        return '<polygon points="' + sp.join(' ') + '"';
      }
      if (badgeStyle === 'ember' || badgeStyle === 'blade' || badgeStyle === 'stone' || badgeStyle === 'ice-gem') {
        var dp = [[cx, cy - h], [cx + h * 0.88, cy - h * 0.15], [cx + h * 0.65, cy + h * 0.72], [cx, cy + h], [cx - h * 0.65, cy + h * 0.72], [cx - h * 0.88, cy - h * 0.15]];
        if (badgeStyle === 'ice-gem') dp = [[cx, cy - h], [cx + h * 0.78, cy], [cx, cy + h], [cx - h * 0.78, cy]];
        return '<polygon points="' + dp.map(function (q) { return f1(q[0]) + ',' + f1(q[1]); }).join(' ') + '"';
      }
      // hex (default for ability)
      var hp = [];
      for (var k = 0; k < 6; k++) { var aa = Math.PI / 180 * (60 * k - 90); hp.push(f1(cx + Math.cos(aa) * h) + ',' + f1(cy + Math.sin(aa) * h)); }
      return '<polygon points="' + hp.join(' ') + '"';
    }
    // building
    if (badgeStyle === 'coin' || badgeStyle === 'iron-ring') {
      return '<path d="M' + f1(cx - h * 0.85) + ' ' + f1(cy - h * 0.9) + 'H' + f1(cx + h * 0.85) + 'V' + f1(cy + h * 0.18) +
        'Q' + f1(cx) + ' ' + f1(cy + h * 1.1) + ' ' + f1(cx - h * 0.85) + ' ' + f1(cy + h * 0.18) + 'Z"';
    }
    if (badgeStyle === 'tablet' || badgeStyle === 'skull-tag') {
      return '<path d="M' + f1(cx - h * 0.82) + ' ' + f1(cy + h * 0.9) + 'V' + f1(cy - h * 0.2) +
        'A' + f1(h * 0.82) + ' ' + f1(h * 0.72) + ' 0 0 1 ' + f1(cx + h * 0.82) + ' ' + f1(cy - h * 0.2) +
        'V' + f1(cy + h * 0.9) + 'Z"';
    }
    var ch = s * 0.2;
    var bp = [[cx - h + ch, cy - h], [cx + h - ch, cy - h], [cx + h, cy - h + ch], [cx + h, cy + h - ch], [cx + h - ch, cy + h], [cx - h + ch, cy + h], [cx - h, cy + h - ch], [cx - h, cy - h + ch]];
    return '<polygon points="' + bp.map(function (q) { return f1(q[0]) + ',' + f1(q[1]); }).join(' ') + '"';
  }

  // ------------------------------------------------------------------ 5. THEMED EDGE ARROWS
  function edgeArrowSVG(th, last, ux, uy, st, head, hw) {
    var arrow = (th && th.edgeTheme && th.edgeTheme.arrow) || 'classic';
    var bx = last.x - ux * head, by = last.y - uy * head;
    var h1 = f1(bx - uy * hw) + ',' + f1(by + ux * hw);
    var h2 = f1(bx + uy * hw) + ',' + f1(by - ux * hw);
    var tip = f1(last.x) + ',' + f1(last.y);
    if (st.head === 'open') {
      return '<polyline points="' + h1 + ' ' + tip + ' ' + h2 + '" fill="none" stroke="' + st.color + '" stroke-width="' + f1(st.width + 0.4) + '" stroke-linejoin="round" stroke-linecap="round"/>';
    }
    if (st.head === 'diamond') {
      var dcx = last.x - ux * head * 0.55, dcy = last.y - uy * head * 0.55, dl = head * 0.62, dw = hw * 0.95;
      var dpts = [[last.x, last.y], [dcx - uy * dw, dcy + ux * dw], [last.x - ux * head * 1.1, last.y - uy * head * 1.1], [dcx + uy * dw, dcy - ux * dw]];
      return '<polygon points="' + dpts.map(function (q) { return f1(q[0]) + ',' + f1(q[1]); }).join(' ') + '" fill="' + st.color + '" stroke="#000" stroke-opacity="0.45" stroke-width="0.8"/>';
    }
    if (st.head === 'circle') {
      var cr = hw * 0.95, ccx = last.x - ux * cr, ccy = last.y - uy * cr;
      return '<circle cx="' + f1(ccx) + '" cy="' + f1(ccy) + '" r="' + f1(cr) + '" fill="' + st.color + '" stroke="#000" stroke-opacity="0.45" stroke-width="0.8"/>' +
        '<circle cx="' + f1(ccx) + '" cy="' + f1(ccy) + '" r="' + f1(cr * 0.42) + '" fill="#000" fill-opacity="0.55"/>';
    }
    if (st.head === 'bar') {
      var bw2 = hw * 1.25;
      return '<line x1="' + f1(last.x - uy * bw2) + '" y1="' + f1(last.y + ux * bw2) + '" x2="' + f1(last.x + uy * bw2) + '" y2="' + f1(last.y - ux * bw2) + '" stroke="' + st.color + '" stroke-width="' + f1(st.width + 1.2) + '" stroke-linecap="butt"/>';
    }
    if (arrow === 'barb' || arrow === 'flame' || arrow === 'fang') {
      var notch = f1(last.x - ux * (head * 0.62)) + ',' + f1(last.y - uy * (head * 0.62));
      return '<polygon points="' + tip + ' ' + h1 + ' ' + notch + ' ' + h2 + '" fill="' + st.color + '" stroke="#000" stroke-opacity="0.45" stroke-width="0.8"/>';
    }
    if (arrow === 'icicle' || arrow === 'drop' || arrow === 'dart') {
      var back = f1(last.x - ux * (head * 1.25)) + ',' + f1(last.y - uy * (head * 1.25));
      var hw2 = hw * 0.85;
      var s1 = f1(bx - uy * hw2) + ',' + f1(by + ux * hw2), s2 = f1(bx + uy * hw2) + ',' + f1(by - ux * hw2);
      return '<polygon points="' + tip + ' ' + s1 + ' ' + back + ' ' + s2 + '" fill="' + st.color + '" stroke="#000" stroke-opacity="0.4" stroke-width="0.8"/>';
    }
    if (arrow === 'star') {
      var mx = last.x - ux * head * 0.55, my = last.y - uy * head * 0.55;
      return '<g>' + vStar4(mx, my, head * 0.68, st.color, '#000') + '</g>';
    }
    return '<polygon points="' + h1 + ' ' + tip + ' ' + h2 + '" fill="' + st.color + '" stroke="#000" stroke-opacity="0.4" stroke-width="0.8"/>';
  }

  // ------------------------------------------------------------------ 6. ELABORATE TITLE BANNER ORNAMENTS
  function bannerDecorSVG(style, r, th, center, showEmblem) {
    var x = r.x, y = r.y, w = r.w, h = r.h, x2 = x + w, y2 = y + h, mx = x + w / 2, my = y + h / 2;
    var out = [];
    // Helper: draw right-side emblem (always spacious for left-aligned titles) and symmetric left emblem when centered
    // The per-design emblem (sides) is only drawn in the design selection preview (render option designPreview);
    // trees and exports never show it (they may show a title icon instead).
    var sides = !showEmblem ? [] : (center ? [[x + 68, my, 1], [x2 - 68, my, -1]] : [[x2 - 90, my, -1]]);

    if (style === 'water') {
      // Surging seafoam waves along top/bottom + sculpted droplets & rising bubbles on banner end(s)
      out.push('<path d="M' + f1(x + 14) + ' ' + f1(y + 10) + ' Q' + f1(x + w * 0.25) + ' ' + f1(y - 10) + ' ' + f1(mx) + ' ' + f1(y + 8) + ' T' + f1(x2 - 14) + ' ' + f1(y + 6) + '" fill="none" stroke="#dcfbff" stroke-width="4" stroke-linecap="round"/>');
      out.push('<path d="M' + f1(x + 18) + ' ' + f1(y2 - 8) + ' Q' + f1(x + w * 0.25) + ' ' + f1(y2 + 8) + ' ' + f1(mx) + ' ' + f1(y2 - 6) + ' T' + f1(x2 - 18) + ' ' + f1(y2 - 6) + '" fill="none" stroke="#42e6f5" stroke-width="3.5" opacity="0.9"/>');
      sides.forEach(function (sd) {
        var ex = sd[0], ey = sd[1];
        out.push(vDrop(ex, ey - 2, 22, '#28bce0', '#e4fcff', '#ffffff'));
        out.push('<path d="M' + f1(ex + sd[2] * 32) + ' ' + f1(ey + 18) + ' Q' + f1(ex + sd[2] * 56) + ' ' + f1(ey - 22) + ' ' + f1(ex + sd[2] * 90) + ' ' + f1(ey + 8) + ' Q' + f1(ex + sd[2] * 114) + ' ' + f1(ey + 24) + ' ' + f1(ex + sd[2] * 140) + ' ' + f1(ey - 2) + '" fill="none" stroke="#92f2ff" stroke-width="4" stroke-linecap="round" opacity="0.6"/>');
        out.push('<circle cx="' + f1(ex + sd[2] * 26) + '" cy="' + f1(ey - 16) + '" r="6" fill="#92f0ff" opacity="0.85" stroke="#fff" stroke-width="1"/>');
        out.push('<circle cx="' + f1(ex + sd[2] * 32) + '" cy="' + f1(ey + 12) + '" r="4" fill="#c8faff" opacity="0.85" stroke="#fff" stroke-width="0.9"/>');
      });
    } else if (style === 'fire') {
      // Roaring multi-layer flame crown across top edge + side inferno flares!
      var nF = Math.max(6, Math.floor((w - 60) / 72));
      var rng = pRng(991);
      for (var i = 0; i < nF; i++) {
        var fx = x + 36 + (w - 72) * (i + 0.5) / nF;
        out.push(vFlame(fx, y + 10, 26 + rng() * 14, 16 + rng() * 12, '#d82008', '#ff8c18', '#ffe96a'));
      }
      sides.forEach(function (sd) {
        out.push(vFlame(sd[0], sd[1] + 28, 48, 66, '#d82008', '#ff981e', '#fff088'));
      });
    } else if (style === 'ice') {
      // Thick white snowdrift cap across top, razor icicles across bottom, ornate snowflakes on ends
      out.push('<path d="M' + f1(x + 8) + ' ' + f1(y + 8) + ' C' + f1(x + w * 0.2) + ' ' + f1(y - 10) + ' ' + f1(x + w * 0.4) + ' ' + f1(y + 2) + ' ' + f1(mx) + ' ' + f1(y - 8) + ' C' + f1(x + w * 0.72) + ' ' + f1(y - 12) + ' ' + f1(x + w * 0.88) + ' ' + f1(y + 2) + ' ' + f1(x2 - 8) + ' ' + f1(y + 8) + ' L' + f1(x2 - 12) + ' ' + f1(y + 15) + ' Q' + f1(mx) + ' ' + f1(y + 8) + ' ' + f1(x + 12) + ' ' + f1(y + 15) + 'Z" fill="#eefaff" stroke="#9be4ff" stroke-width="1.2"/>');
      var nI = Math.max(6, Math.floor((w - 80) / 86));
      for (var ii = 0; ii < nI; ii++) {
        var ix = x + 48 + (w - 96) * ii / Math.max(1, nI - 1), il = 12 + (ii % 3) * 6;
        out.push('<polygon points="' + f1(ix - 6) + ',' + f1(y2 - 3) + ' ' + f1(ix + 6) + ',' + f1(y2 - 3) + ' ' + f1(ix) + ',' + f1(y2 + il) + '" fill="#b8eeff" stroke="#fff" stroke-width="1"/>');
      }
      sides.forEach(function (sd) {
        out.push(vSnowflake(sd[0], sd[1], 32, '#ffffff', 2.6));
        out.push(vSnowflake(sd[0] + sd[2] * 30, sd[1] - 18, 10, '#c8f2ff', 1.2));
      });
    } else if (style === 'wind') {
      // Sweeping zephyr spirals unfurling on ends + horizontal gale ribbons + drifting leaves
      out.push('<path d="M' + f1(x + 20) + ' ' + f1(y - 4) + ' Q' + f1(mx) + ' ' + f1(y - 16) + ' ' + f1(x2 - 20) + ' ' + f1(y - 2) + '" fill="none" stroke="#c8fae8" stroke-width="2.6" stroke-linecap="round"/>');
      out.push('<path d="M' + f1(x + 30) + ' ' + f1(y2 + 5) + ' Q' + f1(mx) + ' ' + f1(y2 + 14) + ' ' + f1(x2 - 24) + ' ' + f1(y2 + 3) + '" fill="none" stroke="#8be4d0" stroke-width="2" stroke-linecap="round"/>');
      sides.forEach(function (sd) {
        out.push(vSpiral(sd[0], sd[1], 3, 30, 1.8, 0.2, sd[2], '#d8fff0', 3.6));
        out.push(vSpiral(sd[0] + sd[2] * 26, sd[1] + 16, 2, 11, 1.3, 2.2, -sd[2], '#8ce4d0', 1.8));
        out.push(vLeaf(sd[0] - sd[2] * 28, sd[1] - 18, 11, -24, '#a8f2b8', '#3c7a56'));
      });
    } else if (style === 'earth') {
      // Rough monolith boulder crest + deep cracks + moss tufts
      out.push('<path d="M' + f1(mx - 42) + ' ' + f1(y + 12) + 'L' + f1(mx - 34) + ' ' + f1(y + 30) + 'L' + f1(mx - 46) + ' ' + f1(y + 42) + '" fill="none" stroke="#1e1208" stroke-width="2.4" opacity="0.7"/>');
      [[x + 28, y + 6, 13], [x + 48, y + 2, 10], [x2 - 36, y + 6, 13], [x2 - 58, y + 3, 10], [mx, y + 2, 9]].forEach(function (m, i) {
        out.push('<circle cx="' + f1(m[0]) + '" cy="' + f1(m[1]) + '" r="' + m[2] + '" fill="' + (i % 2 === 0 ? '#68a83c' : '#88c852') + '" stroke="#284814" stroke-width="1.2"/>');
      });
      sides.forEach(function (sd) {
        out.push('<polygon points="' + f1(sd[0] - 34) + ',' + f1(sd[1] + 24) + ' ' + f1(sd[0] - 16) + ',' + f1(sd[1] - 14) + ' ' + f1(sd[0] + 6) + ',' + f1(sd[1] - 22) + ' ' + f1(sd[0] + 24) + ',' + f1(sd[1] - 2) + ' ' + f1(sd[0] + 18) + ',' + f1(sd[1] + 20) + '" fill="#8a683e" stroke="#2c1c0c" stroke-width="2"/>');
        out.push('<polygon points="' + f1(sd[0] - 14) + ',' + f1(sd[1] - 10) + ' ' + f1(sd[0] + 5) + ',' + f1(sd[1] - 18) + ' ' + f1(sd[0] + 14) + ',' + f1(sd[1] - 2) + '" fill="#c8a060" opacity="0.75"/>');
        out.push('<path d="M' + f1(sd[0]) + ' ' + f1(sd[1] - 16) + 'L' + f1(sd[0] + 4) + ' ' + f1(sd[1] + 2) + 'L' + f1(sd[0] - 6) + ' ' + f1(sd[1] + 16) + '" fill="none" stroke="#24160a" stroke-width="2"/>');
      });
    } else if (style === 'medieval') {
      // Rolled parchment scroll cylinders at both ends + royal crimson wax seal
      [x - 8, x2 - 12].forEach(function (sx) {
        out.push('<rect x="' + f1(sx) + '" y="' + f1(y - 6) + '" width="20" height="' + f1(h + 12) + '" rx="9" fill="#d8be8a" stroke="#5a3c16" stroke-width="2"/>');
        out.push('<line x1="' + f1(sx + 6) + '" y1="' + f1(y - 2) + '" x2="' + f1(sx + 6) + '" y2="' + f1(y2 + 2) + '" stroke="#fff0c8" stroke-width="2" opacity="0.7"/>');
      });
      sides.forEach(function (sd) {
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="27" fill="#a82020" stroke="#f0c86a" stroke-width="2.2"/>');
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="15" fill="none" stroke="#ffdf8a" stroke-width="1.2" stroke-dasharray="3 2"/>');
        out.push('<path d="M' + f1(sd[0]) + ' ' + f1(sd[1] - 11) + 'L' + f1(sd[0] + 3) + ' ' + f1(sd[1] - 3) + 'L' + f1(sd[0] + 11) + ' ' + f1(sd[1]) + 'L' + f1(sd[0] + 3) + ' ' + f1(sd[1] + 3) + 'L' + f1(sd[0]) + ' ' + f1(sd[1] + 11) + 'L' + f1(sd[0] - 3) + ' ' + f1(sd[1] + 3) + 'L' + f1(sd[0] - 11) + ' ' + f1(sd[1]) + 'L' + f1(sd[0] - 3) + ' ' + f1(sd[1] - 3) + 'Z" fill="#f7d678"/>');
      });
    } else if (style === 'temple') {
      // Carved stone pediment gable center + golden sun disk emblem
      out.push('<polygon points="' + f1(mx - 120) + ',' + f1(y + 4) + ' ' + f1(mx) + ',' + f1(y - 20) + ' ' + f1(mx + 120) + ',' + f1(y + 4) + '" fill="#1b4436" stroke="#f0cb66" stroke-width="2.4"/>');
      out.push('<circle cx="' + f1(mx) + '" cy="' + f1(y - 5) + '" r="6" fill="#ffe799" stroke="#8a6420" stroke-width="1"/>');
      sides.forEach(function (sd) {
        for (var k = 0; k < 8; k++) {
          var a = k * Math.PI / 4;
          out.push('<polygon points="' + f1(sd[0] + Math.cos(a) * 8) + ',' + f1(sd[1] + Math.sin(a) * 8) + ' ' + f1(sd[0] + Math.cos(a + 0.25) * 18) + ',' + f1(sd[1] + Math.sin(a + 0.25) * 18) + ' ' + f1(sd[0] + Math.cos(a) * 26) + ',' + f1(sd[1] + Math.sin(a) * 26) + ' ' + f1(sd[0] + Math.cos(a - 0.25) * 18) + ',' + f1(sd[1] + Math.sin(a - 0.25) * 18) + '" fill="#f0cb66" opacity="0.9"/>');
        }
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="10" fill="#ffe89c" stroke="#6c5018" stroke-width="1.4"/>');
      });
    } else if (style === 'space') {
      // Holographic command wing brackets + scanline ticks + radar hex reticle
      out.push('<polygon points="' + f1(x - 10) + ',' + f1(my) + ' ' + f1(x + 6) + ',' + f1(y + 12) + ' ' + f1(x + 6) + ',' + f1(y2 - 12) + '" fill="#3be2ff" opacity="0.8"/>');
      out.push('<polygon points="' + f1(x2 + 10) + ',' + f1(my) + ' ' + f1(x2 - 6) + ',' + f1(y + 12) + ' ' + f1(x2 - 6) + ',' + f1(y2 - 12) + '" fill="#3be2ff" opacity="0.8"/>');
      out.push('<rect x="' + f1(mx - 60) + '" y="' + f1(y - 3) + '" width="120" height="5" fill="#ffaa33" opacity="0.85"/>');
      sides.forEach(function (sd) {
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="22" fill="none" stroke="#4ef2ff" stroke-width="1.8" stroke-dasharray="6 4"/>');
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="12" fill="none" stroke="#4ef2ff" stroke-width="1.4" opacity="0.8"/>');
        out.push('<line x1="' + f1(sd[0] - 26) + '" y1="' + f1(sd[1]) + '" x2="' + f1(sd[0] + 26) + '" y2="' + f1(sd[1]) + '" stroke="#4ef2ff" stroke-width="1" opacity="0.6"/>');
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="3.5" fill="#ffaa33"/>');
      });
    } else if (style === 'demonic') {
      // Massive curved obsidian demon horns flanking banner + brow spike
      sides.forEach(function (sd) {
        var cx = sd[0], cy = sd[1];
        out.push('<path d="M' + f1(cx - 10) + ' ' + f1(cy + 14) + 'Q' + f1(cx - 40) + ' ' + f1(cy + 6) + ' ' + f1(cx - 32) + ' ' + f1(cy - 30) + 'Q' + f1(cx - 16) + ' ' + f1(cy - 6) + ' ' + f1(cx - 6) + ' ' + f1(cy + 2) + 'Z" fill="#2a0a0a" stroke="#ff7a28" stroke-width="2"/>');
        out.push('<path d="M' + f1(cx + 10) + ' ' + f1(cy + 14) + 'Q' + f1(cx + 40) + ' ' + f1(cy + 6) + ' ' + f1(cx + 32) + ' ' + f1(cy - 30) + 'Q' + f1(cx + 16) + ' ' + f1(cy - 6) + ' ' + f1(cx + 6) + ' ' + f1(cy + 2) + 'Z" fill="#2a0a0a" stroke="#ff7a28" stroke-width="2"/>');
        out.push('<polygon points="' + f1(cx) + ',' + f1(cy - 10) + ' ' + f1(cx + 16) + ',' + f1(cy + 8) + ' ' + f1(cx) + ',' + f1(cy + 22) + ' ' + f1(cx - 16) + ',' + f1(cy + 8) + '" fill="#360e0e" stroke="#ff8228" stroke-width="1.8"/>');
        out.push('<ellipse cx="' + f1(cx) + '" cy="' + f1(cy + 6) + '" rx="8" ry="4.5" fill="#ff9e24"/>');
        out.push('<ellipse cx="' + f1(cx) + '" cy="' + f1(cy + 6) + '" rx="2.2" ry="4.5" fill="#200606"/>');
      });
      out.push('<polygon points="' + f1(mx - 14) + ',' + f1(y + 8) + ' ' + f1(mx) + ',' + f1(y - 18) + ' ' + f1(mx + 14) + ',' + f1(y + 8) + '" fill="#2c0c0c" stroke="#ff8228" stroke-width="2"/>');
    } else if (style === 'alien') {
      // Sweeping xeno mandibles + glowing acid spore pod cluster
      sides.forEach(function (sd) {
        out.push('<circle cx="' + f1(sd[0]) + '" cy="' + f1(sd[1]) + '" r="18" fill="#8cff3c" opacity="0.28" stroke="#a6ff58" stroke-width="2"/>');
        out.push('<circle cx="' + f1(sd[0] - 8) + '" cy="' + f1(sd[1] - 6) + '" r="8" fill="#a8ff56"/>');
        out.push('<circle cx="' + f1(sd[0] + 10) + '" cy="' + f1(sd[1] + 6) + '" r="6" fill="#c870ff"/>');
        out.push('<path d="M' + f1(sd[0]) + ' ' + f1(sd[1] - 18) + 'Q' + f1(sd[0] + sd[2] * 26) + ' ' + f1(sd[1] - 32) + ' ' + f1(sd[0] + sd[2] * 34) + ' ' + f1(sd[1] - 12) + '" fill="none" stroke="#9cff44" stroke-width="2.6" stroke-linecap="round"/>');
      });
    } else if (style === 'night') {
      // Luminous crescent moons + twinkling stars!
      sides.forEach(function (sd) {
        out.push(vCrescent(sd[0], sd[1], 28, '#fff0b0', th.colors.titleFill));
        out.push(vStar4(sd[0] + sd[2] * 24, sd[1] - 16, 9, '#f8e69a', ''));
        out.push(vStar4(sd[0] - sd[2] * 22, sd[1] + 16, 6, '#e2ebff', ''));
      });
      out.push(vStar4(mx, y - 4, 10, '#fff2b0', '#7080bb'));
    } else if (style === 'blood') {
      // Thick dripping glossy crimson drops hanging from the bottom edge of the banner
      var nD = Math.max(6, Math.floor((w - 80) / 96));
      for (var bi = 0; bi < nD; bi++) {
        var bx = x + 48 + (w - 96) * bi / Math.max(1, nD - 1), bl = 14 + (bi % 3) * 8;
        out.push('<path d="M' + f1(bx - 7) + ' ' + f1(y2 - 4) + 'C' + f1(bx - 2) + ' ' + f1(y2 + bl * 0.25) + ' ' + f1(bx - 1.8) + ' ' + f1(y2 + bl * 0.55) + ' ' + f1(bx - 4.5) + ' ' + f1(y2 + bl * 0.78) +
          'A4.5 4.5 0 1 0 ' + f1(bx + 4.5) + ' ' + f1(y2 + bl * 0.78) + 'C' + f1(bx + 1.8) + ' ' + f1(y2 + bl * 0.55) + ' ' + f1(bx + 2) + ' ' + f1(y2 + bl * 0.25) + ' ' + f1(bx + 7) + ' ' + f1(y2 - 4) + 'Z" fill="#d91426" stroke="#ff7a82" stroke-width="0.8"/>');
        out.push('<circle cx="' + f1(bx - 1.5) + '" cy="' + f1(y2 + bl * 0.76) + '" r="1.4" fill="#ffd6da"/>');
      }
      sides.forEach(function (sd) {
        out.push(vDrop(sd[0], sd[1] + 2, 22, '#cc1022', '#ff8088', '#ffd8dc'));
      });
    } else if (style === 'bones') {
      // Upright sculpted ivory skulls flanking banner with eerie teal eyes!
      sides.forEach(function (sd) {
        out.push(vSkull(sd[0], sd[1], 56, '#ebe1c5', '#202624', '#7ff5d4'));
      });
    } else if (style === 'barbarian') {
      // Projecting chopped timber log ends + leather straps + curved ivory war tusks!
      [x - 10, x2 - 8].forEach(function (lx) {
        out.push('<rect x="' + f1(lx) + '" y="' + f1(y + 18) + '" width="18" height="' + f1(h - 36) + '" rx="3" fill="#7c4a22" stroke="#221206" stroke-width="2"/>');
        out.push('<line x1="' + f1(lx + 2) + '" y1="' + f1(y + 28) + '" x2="' + f1(lx + 16) + '" y2="' + f1(y + 42) + '" stroke="#d09446" stroke-width="3"/>');
        out.push('<line x1="' + f1(lx + 16) + '" y1="' + f1(y + 28) + '" x2="' + f1(lx + 2) + '" y2="' + f1(y + 42) + '" stroke="#d09446" stroke-width="3"/>');
      });
      sides.forEach(function (sd) {
        out.push('<path d="M' + f1(sd[0] - 18) + ' ' + f1(sd[1] + 18) + 'Q' + f1(sd[0] - 26) + ' ' + f1(sd[1] - 12) + ' ' + f1(sd[0] - 4) + ' ' + f1(sd[1] - 22) + 'Q' + f1(sd[0] - 12) + ' ' + f1(sd[1] - 4) + ' ' + f1(sd[0] - 6) + ' ' + f1(sd[1] + 16) + 'Z" fill="#efe2c2" stroke="#3a2814" stroke-width="1.6"/>');
        out.push('<path d="M' + f1(sd[0] + 18) + ' ' + f1(sd[1] + 18) + 'Q' + f1(sd[0] + 26) + ' ' + f1(sd[1] - 12) + ' ' + f1(sd[0] + 4) + ' ' + f1(sd[1] - 22) + 'Q' + f1(sd[0] + 12) + ' ' + f1(sd[1] - 4) + ' ' + f1(sd[0] + 6) + ' ' + f1(sd[1] + 16) + 'Z" fill="#efe2c2" stroke="#3a2814" stroke-width="1.6"/>');
      });
    }
    return out.join('');
  }

  // ------------------------------------------------------------------ title icons (built-in, self-drawn vector icons for the title banner)
  // Each icon is drawn in a 64x64 box. Palette slots: M = main (title colour), A = accent, D = dark detail, L = light highlight,
  // O = dark outline. Icons are neutral, self-drawn symbols; they are not copies of any official logo or emblem.
  var TITLE_ICON_LIST = [];
  var TITLE_ICONS = {};
  function tiDef(id, label, group, draw) { var o = { id: id, label: label, group: group, draw: draw }; TITLE_ICONS[id] = o; TITLE_ICON_LIST.push(o); }
  function tiPath(d, o) {
    o = o || {};
    var s = '<path d="' + d + '" fill="' + (o.f || 'none') + '"';
    if (o.s) s += ' stroke="' + o.s + '" stroke-width="' + (o.w || 2) + '" stroke-linejoin="round" stroke-linecap="' + (o.cap || 'round') + '"';
    if (o.op != null) s += ' opacity="' + o.op + '"';
    if (o.dash) s += ' stroke-dasharray="' + o.dash + '"';
    return s + '/>';
  }
  function tiCircle(cx, cy, r, o) { o = o || {}; return '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="' + (o.f || 'none') + '"' + (o.s ? ' stroke="' + o.s + '" stroke-width="' + (o.w || 2) + '"' : '') + (o.op != null ? ' opacity="' + o.op + '"' : '') + '/>'; }
  function tiEllipse(cx, cy, rx, ry, rot, o) { o = o || {}; return '<ellipse cx="' + cx + '" cy="' + cy + '" rx="' + rx + '" ry="' + ry + '"' + (rot ? ' transform="rotate(' + rot + ' ' + cx + ' ' + cy + ')"' : '') + ' fill="' + (o.f || 'none') + '"' + (o.s ? ' stroke="' + o.s + '" stroke-width="' + (o.w || 2) + '"' : '') + '/>'; }
  function tiRect(x, y, w, h, o) { o = o || {}; return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '"' + (o.rx ? ' rx="' + o.rx + '"' : '') + ' fill="' + (o.f || 'none') + '"' + (o.s ? ' stroke="' + o.s + '" stroke-width="' + (o.w || 2) + '"' : '') + '/>'; }
  function tiLine(x1, y1, x2, y2, col, w, dash) { return '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + col + '" stroke-width="' + (w || 2) + '" stroke-linecap="round"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + '/>'; }
  function tiPoly(pts, o) { o = o || {}; return '<polygon points="' + pts + '" fill="' + (o.f || 'none') + '"' + (o.s ? ' stroke="' + o.s + '" stroke-width="' + (o.w || 2) + '" stroke-linejoin="round"' : '') + '/>'; }
  function tiStar(cx, cy, r, n, inner, rot) { var p = []; for (var i = 0; i < n * 2; i++) { var a = (rot || -90) * Math.PI / 180 + i * Math.PI / n, rr = i % 2 ? r * inner : r; p.push((cx + Math.cos(a) * rr).toFixed(1) + ',' + (cy + Math.sin(a) * rr).toFixed(1)); } return p.join(' '); }
  function tiGearPath(cx, cy, rOut, rIn, teeth) {
    var p = [], step = Math.PI * 2 / teeth;
    for (var i = 0; i < teeth; i++) {
      var a = i * step - Math.PI / 2;
      [[a - step * 0.30, rIn], [a - step * 0.18, rOut], [a + step * 0.18, rOut], [a + step * 0.30, rIn]].forEach(function (q) { p.push((cx + Math.cos(q[0]) * q[1]).toFixed(1) + ',' + (cy + Math.sin(q[0]) * q[1]).toFixed(1)); });
    }
    return 'M' + p.join('L') + 'Z';
  }

  // ---- Warcraft III races
  tiDef('wc3-human', 'Castle keep with pennant', 'Warcraft III', function (P) {
    return tiRect(20, 22, 24, 36, { f: P.M, s: P.O, w: 2 }) +
      tiRect(8, 28, 12, 30, { f: P.M, s: P.O, w: 2 }) + tiRect(44, 28, 12, 30, { f: P.M, s: P.O, w: 2 }) +
      tiPoly('18,22 20,15 24,22 28,15 32,22 36,15 40,22 44,15 46,22', { f: P.M, s: P.O, w: 2 }) +
      tiPoly('7,28 9,22 12,28 15,22 17,28 20,22 21,28', { f: P.M, s: P.O, w: 1.8 }) +
      tiPoly('43,28 45,22 48,28 51,22 54,28 57,22 57,28', { f: P.M, s: P.O, w: 1.8 }) +
      tiPath('M26 58V44a6 6 0 0 1 12 0v14Z', { f: P.D }) +
      tiRect(29.5, 28, 5, 9, { f: P.D, rx: 2.5 }) + tiRect(11.5, 34, 5, 8, { f: P.D, rx: 2.5 }) + tiRect(47.5, 34, 5, 8, { f: P.D, rx: 2.5 }) +
      tiLine(32, 16, 32, 3, P.M, 2.2) + tiPoly('33,3 46,7 33,11', { f: P.A, s: P.O, w: 1.4 });
  });
  tiDef('wc3-orc', 'Battle axe', 'Warcraft III', function (P) {
    return tiPath('M29 6h6l1 52h-8Z', { f: P.A, s: P.O, w: 2 }) +
      tiLine(29.5, 44, 34.5, 44, P.O, 1.6) + tiLine(29.5, 49, 34.5, 49, P.O, 1.6) +
      tiPath('M29 12C20 10 10 15 6 26c6-3 13-3 23 1Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M35 12c9-2 19 3 23 14-6-3-13-3-23 1Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M30 6l2-4 2 4Z', { f: P.M, s: P.O, w: 1.6 }) +
      tiPath('M28 58h8l-4 4Z', { f: P.M, s: P.O, w: 1.6 });
  });
  tiDef('wc3-nightelf', 'Crescent moon with leaf', 'Warcraft III', function (P) {
    return tiCircle(27, 32, 27, { f: P.M, s: P.O, w: 2 }) +
      tiCircle(38, 28, 23, { f: P.B }) +
      tiPath('M40 52C34 42 37 28 52 20c5 12 1 26-12 32Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPath('M41 50C44 41 47 31 51 22', { s: P.D, w: 1.6 }) +
      tiPath('M43 43l-4-1M45 36l-4-1M45 43l4-3M47 36l4-3', { s: P.D, w: 1.2 });
  });
  tiDef('wc3-undead', 'Skull', 'Warcraft III', function (P) {
    return tiPath('M32 4C18 4 9 14 9 27c0 7 3 12 7 15v8c0 3 2 5 5 5h22c3 0 5-2 5-5v-8c4-3 7-8 7-15C55 14 46 4 32 4Z', { f: P.M, s: P.O, w: 2 }) +
      tiEllipse(21.5, 29, 6.5, 7.5, 0, { f: P.D }) + tiEllipse(42.5, 29, 6.5, 7.5, 0, { f: P.D }) +
      tiPath('M32 36l-4 8h8Z', { f: P.D }) +
      tiLine(26, 47, 26, 55, P.D, 1.8) + tiLine(32, 47, 32, 55, P.D, 1.8) + tiLine(38, 47, 38, 55, P.D, 1.8) + tiLine(20, 47, 44, 47, P.D, 1.6);
  });
  tiDef('wc3-naga', 'Trident with waves', 'Warcraft III', function (P) {
    return tiLine(32, 24, 32, 52, P.A, 4) +
      tiPath('M32 4l-4 8 4 8 4-8Z', { f: P.M, s: P.O, w: 1.6 }) +
      tiPath('M14 8v12c0 8 8 12 18 12 10 0 18-4 18-12V8l-5 6v6c0 4-5 7-13 7s-13-3-13-7v-6Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M4 56c5-5 9-5 14 0s9 5 14 0 9-5 14 0 9 5 14 0', { s: P.M, w: 3 });
  });

  // ---- StarCraft: Brood War
  tiDef('bw-terran', 'Marine helmet', 'Brood War', function (P) {
    return tiPath('M12 34C12 16 20 7 32 7s20 9 20 27v6H12Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M16 36h32v9c0 3-2 5-5 5H21c-3 0-5-2-5-5Z', { f: P.D, s: P.O, w: 1.8 }) +
      tiLine(20, 40.5, 44, 40.5, P.A, 2.4) +
      tiRect(6, 32, 7, 16, { f: P.A, s: P.O, w: 1.8, rx: 2 }) + tiRect(51, 32, 7, 16, { f: P.A, s: P.O, w: 1.8, rx: 2 }) +
      tiPath('M22 50h20l-3 8H25Z', { f: P.M, s: P.O, w: 1.8 }) +
      tiLine(32, 8, 32, 20, P.D, 2);
  });
  tiDef('bw-zerg', 'Hydralisk head with neck hood', 'Brood War', function (P) {
    return tiPath('M32 61C20 61 9 55 5 44 1 33 4 20 12 12L8 3l11 6c4-3 8-5 13-5s9 2 13 5l11-6-4 9c8 8 11 21 7 32-4 11-15 17-27 17Z', { f: P.A, s: P.O, w: 2 }) +
      tiPath('M4 36 0 33M60 36l4-3M6 46 1 47M58 46l5 1', { s: P.A, w: 2.6 }) +
      tiPath('M32 15c-7 0-11 6-10 15l2 12c1 6 4 11 8 14 4-3 7-8 8-14l2-12c1-9-3-15-10-15Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M25 27l6 3M39 27l-6 3', { s: P.D, w: 2.6 }) +
      tiPath('M28 40c2 3 6 3 8 0', { s: P.D, w: 2 }) +
      tiPath('M14 20c3-4 7-7 11-8M50 20c-3-4-7-7-11-8', { s: P.D, w: 1.6, op: 0.6 });
  });
  tiDef('bw-protoss', 'Radiant crystal', 'Brood War', function (P) {
    return tiPoly('32,4 46,20 42,46 32,60 22,46 18,20', { f: P.M, s: P.O, w: 2 }) +
      tiPoly('32,4 32,60 22,46 18,20', { f: P.L, op: 0.35 }) +
      tiPath('M18 20h28M22 46h20M32 4v56', { s: P.D, w: 1.5 }) +
      tiLine(8, 14, 13, 18, P.A, 2.4) + tiLine(56, 14, 51, 18, P.A, 2.4) + tiLine(5, 32, 12, 32, P.A, 2.4) + tiLine(59, 32, 52, 32, P.A, 2.4);
  });

  // ---- StarCraft II melee
  tiDef('sc2-terran', 'Marine helmet with T visor', 'StarCraft II melee', function (P) {
    return tiPath('M11 36C11 17 20 6 32 6s21 11 21 30v12c0 5-3 8-8 8H19c-5 0-8-3-8-8Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M16 30h32v10c0 6-5 10-16 10s-16-4-16-10Z', { f: P.D, s: P.O, w: 1.8 }) +
      tiPath('M20 34h24v3H35v9h-6v-9h-9Z', { f: P.A }) +
      tiPath('M24 8c3-2 13-2 16 0', { s: P.L, w: 2, op: 0.6 });
  });
  tiDef('sc2-zerg', 'Zergling head', 'StarCraft II melee', function (P) {
    return tiPath('M20 8C8 10 4 22 10 30c-4 4-2 10 4 10l6 12 6-4 6 8 6-8 6 4 6-12c6 0 8-6 4-10 6-8 2-20-10-22-4 6-8 8-12 8s-8-2-12-8Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M17 28l9 4M47 28l-9 4', { s: P.D, w: 3 }) +
      tiPath('M24 42l3 6M40 42l-3 6', { s: P.D, w: 2.2 }) +
      tiPath('M27 36h10', { s: P.D, w: 2 }) +
      tiPath('M20 8l-6-5M44 8l6-5', { s: P.A, w: 3 });
  });
  tiDef('sc2-protoss', 'Winged crystal pylon', 'StarCraft II melee', function (P) {
    return tiPath('M4 30C10 18 18 14 26 18l-4 8c-6 0-10 3-14 8Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPath('M60 30c-6-12-14-16-22-12l4 8c6 0 10 3 14 8Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPoly('32,6 41,22 37,48 32,58 27,48 23,22', { f: P.M, s: P.O, w: 2 }) +
      tiLine(32, 8, 32, 56, P.D, 1.5) +
      tiPath('M22 60h20', { s: P.M, w: 3 });
  });

  // ---- StarCraft II campaigns
  tiDef('wol-terran', 'Dog tags', 'StarCraft II campaigns', function (P) {
    var chain = '';
    for (var i = 0; i < 9; i++) { var a = Math.PI + i * Math.PI / 8; chain += tiCircle(32 + Math.cos(a) * 24, 26 + Math.sin(a) * 20, 2.2, { f: P.A }); }
    return chain +
      '<g transform="rotate(-14 28 40)">' + tiRect(16, 22, 22, 36, { f: P.M, s: P.O, w: 2, rx: 8 }) + tiCircle(27, 29, 2.4, { f: P.D }) + tiLine(21, 38, 33, 38, P.D, 1.8) + tiLine(21, 44, 33, 44, P.D, 1.8) + tiLine(21, 50, 29, 50, P.D, 1.8) + '</g>' +
      '<g transform="rotate(14 38 40)">' + tiRect(28, 24, 22, 36, { f: P.A, s: P.O, w: 2, rx: 8 }) + tiCircle(39, 31, 2.4, { f: P.D }) + tiLine(33, 40, 45, 40, P.D, 1.8) + tiLine(33, 46, 45, 46, P.D, 1.8) + tiLine(33, 52, 41, 52, P.D, 1.8) + '</g>';
  });
  tiDef('hots-zerg', 'Swarm heart', 'StarCraft II campaigns', function (P) {
    return tiPath('M32 58C14 46 6 36 6 24 6 14 13 8 21 8c5 0 9 3 11 7 2-4 6-7 11-7 8 0 15 6 15 16 0 12-8 22-26 34Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M32 18c-3 8-3 18 0 30M22 16c-2 8 0 18 6 28M42 16c2 8 0 18-6 28', { s: P.D, w: 2 }) +
      tiPath('M14 12L6 4M50 12l8-8', { s: P.A, w: 3.2 }) +
      tiCircle(32, 30, 4, { f: P.A, s: P.O, w: 1.4 });
  });
  tiDef('lotv-protoss', 'Void crystal with orbit ring', 'StarCraft II campaigns', function (P) {
    return '<g transform="rotate(-24 32 34)">' + tiEllipse(32, 34, 29, 10, 0, { s: P.A, w: 3 }) + '</g>' +
      tiPoly('32,3 43,24 32,61 21,24', { f: P.M, s: P.O, w: 2 }) +
      tiLine(32, 5, 32, 59, P.D, 1.5) + tiPath('M21 24h22', { s: P.D, w: 1.5 }) +
      tiCircle(57, 22, 3, { f: P.A }) ;
  });
  tiDef('nco-terran', 'Sniper scope crosshair', 'StarCraft II campaigns', function (P) {
    return tiCircle(32, 32, 26, { f: P.D, s: P.M, w: 4 }) +
      tiCircle(32, 32, 18, { s: P.A, w: 1.6, op: 0.9 }) +
      tiLine(32, 8, 32, 25, P.M, 2.4) + tiLine(32, 39, 32, 56, P.M, 2.4) + tiLine(8, 32, 25, 32, P.M, 2.4) + tiLine(39, 32, 56, 32, P.M, 2.4) +
      tiLine(27, 22, 27, 25, P.A, 1.6) + tiLine(37, 22, 37, 25, P.A, 1.6) +
      tiCircle(32, 32, 2.6, { f: P.A });
  });

  // ---- StarCraft II co-op
  tiDef('coop-abathur', 'DNA double helix', 'StarCraft II co-op', function (P) {
    var rungs = '';
    for (var y = 10; y <= 54; y += 7.3) { var ph = (y - 6) / 52 * Math.PI * 2; var x1 = 32 + Math.sin(ph) * 16, x2 = 32 - Math.sin(ph) * 16; if (Math.abs(x1 - x2) > 5) rungs += tiLine(x1.toFixed(1), y, x2.toFixed(1), y, P.A, 2.4); }
    return rungs +
      tiPath('M16 6c0 14 32 18 32 26S16 44 16 58', { s: P.M, w: 4 }) +
      tiPath('M48 6c0 14-32 18-32 26s32 12 32 26', { s: P.M, w: 4 });
  });
  tiDef('coop-alarak', 'Psionic wrist blades', 'StarCraft II co-op', function (P) {
    return tiPath('M14 60 22 34 50 4c2 12-2 24-12 34L30 60Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M34 60l6-20c8-8 14-18 16-28 4 12 0 26-10 36l-4 12Z', { f: P.A, s: P.O, w: 2 }) +
      tiPath('M24 32l14-20', { s: P.L, w: 1.8, op: 0.6 });
  });
  tiDef('coop-artanis', 'Winged spear', 'StarCraft II co-op', function (P) {
    return tiPath('M6 40C12 26 22 22 28 28l-4 6c-6-2-12 1-18 6Z', { f: P.A, s: P.O, w: 1.6 }) +
      tiPath('M58 40c-6-14-16-18-22-12l4 6c6-2 12 1 18 6Z', { f: P.A, s: P.O, w: 1.6 }) +
      tiLine(32, 22, 32, 61, P.A, 3.4) +
      tiPoly('32,2 40,14 32,26 24,14', { f: P.M, s: P.O, w: 2 }) +
      tiLine(32, 4, 32, 24, P.D, 1.4);
  });
  tiDef('coop-karax', 'Solar forge (sun over anvil)', 'StarCraft II co-op', function (P) {
    var rays = '';
    for (var i = 0; i < 9; i++) { var a = Math.PI + i * Math.PI / 8; rays += tiLine((32 + Math.cos(a) * 17).toFixed(1), (30 + Math.sin(a) * 17).toFixed(1), (32 + Math.cos(a) * 25).toFixed(1), (30 + Math.sin(a) * 25).toFixed(1), P.A, 2.6); }
    return rays + tiPath('M18 30a14 14 0 0 1 28 0Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPath('M6 38h52c0 6-6 9-12 9h-4l2 7h6v6H14v-6h6l2-7h-4C12 47 6 44 6 38Z', { f: P.M, s: P.O, w: 2 });
  });
  tiDef('coop-kerrigan', 'Queen of Blades crest', 'StarCraft II co-op', function (P) {
    return tiPath('M30 60C16 52 6 38 4 18c8 8 14 16 18 26 2-12 0-26-4-40 10 10 14 24 14 40Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M34 60c14-8 24-22 26-42-8 8-14 16-18 26-2-12 0-26 4-40-10 10-14 24-14 40Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M32 26c-4 8-4 20 0 34 4-14 4-26 0-34Z', { f: P.A, s: P.O, w: 1.6 });
  });
  tiDef('coop-raynor', 'Marshal star badge', 'StarCraft II co-op', function (P) {
    return tiCircle(32, 32, 29, { f: P.A, s: P.O, w: 2 }) + tiCircle(32, 32, 23, { s: P.D, w: 1.6 }) +
      tiPoly(tiStar(32, 33, 20, 5, 0.42), { f: P.M, s: P.O, w: 2 }) +
      tiCircle(32, 33, 4, { f: P.A });
  });
  tiDef('coop-swann', 'Wrench', 'StarCraft II co-op', function (P) {
    return '<g transform="rotate(40 32 32)">' +
      tiPath('M22 4a14 14 0 1 0 20 0l-6 10h-8Z', { f: P.M, s: P.O, w: 2 }) +
      tiRect(27, 20, 10, 30, { f: P.M, s: P.O, w: 2 }) +
      tiCircle(32, 54, 7, { f: P.M, s: P.O, w: 2 }) + tiCircle(32, 54, 2.6, { f: P.D }) + '</g>';
  });
  tiDef('coop-vorazun', 'Hooded shadow with crescent', 'StarCraft II co-op', function (P) {
    return tiPath('M32 3c-11 0-18 9-18 21 0 6-1 12-4 18l-5 16h54l-5-16c-3-6-4-12-4-18C50 12 43 3 32 3Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M32 11c-7 0-11 6-11 15 0 9 4 15 11 15s11-6 11-15c0-9-4-15-11-15Z', { f: P.D }) +
      tiPath('M37 17a10 10 0 1 0 0 19 7.6 7.6 0 1 1 0-19Z', { f: P.A }) +
      tiPath('M17 42c9 4 21 4 30 0', { s: P.D, w: 1.8, op: 0.7 });
  });
  tiDef('coop-zagara', 'Brood eggs with spines', 'StarCraft II co-op', function (P) {
    return tiPath('M6 58 3 34M12 58l3-30M58 58l3-24M52 58l-3-30', { s: P.A, w: 3 }) +
      tiPath('M8 58C8 44 13 34 21 34s13 10 13 24Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M30 58c0-14 5-24 13-24s13 10 13 24Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M19 40C19 24 24 12 32 12s13 12 13 28c0 8-5 14-13 14s-13-6-13-14Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M4 59h56', { s: P.A, w: 3.2 }) +
      tiCircle(28, 24, 3, { f: P.L, op: 0.65 }) + tiCircle(17, 44, 2.2, { f: P.L, op: 0.5 }) + tiCircle(39, 44, 2.2, { f: P.L, op: 0.5 });
  });
  tiDef('coop-nova', 'Ghost visor', 'StarCraft II co-op', function (P) {
    return tiPath('M14 10c0 22 2 36 18 48 16-12 18-26 18-48-10 4-26 4-36 0Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M17 22c8 4 22 4 30 0l-1 8c-8 4-20 4-28 0Z', { f: P.A, s: P.O, w: 1.4 }) +
      tiLine(26, 40, 38, 40, P.D, 2) + tiLine(28, 46, 36, 46, P.D, 2);
  });
  tiDef('coop-stukov', 'Infested claw', 'StarCraft II co-op', function (P) {
    return tiPath('M18 60V40C10 36 6 26 8 14c6 6 9 12 12 18V8c0-3 5-3 5 0v22V5c0-3 5-3 5 0v25V9c0-3 5-3 5 0v25l3-12c1-3 6-2 5 2l-4 18c-1 8-4 13-6 18Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M20 44c6 2 14 2 20-1M22 52c6 2 12 2 16-1', { s: P.A, w: 2.2 }) +
      tiCircle(40, 16, 3, { f: P.A }) + tiCircle(12, 44, 2.4, { f: P.A });
  });
  tiDef('coop-fenix', 'Phoenix rising', 'StarCraft II co-op', function (P) {
    return tiPath('M32 30C24 22 14 20 4 24c6 4 10 8 12 14-4 0-8 1-11 3 8 4 16 4 22 0Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPath('M32 30c8-8 18-10 28-6-6 4-10 8-12 14 4 0 8 1 11 3-8 4-16 4-22 0Z', { f: P.A, s: P.O, w: 1.8 }) +
      tiPath('M32 8c-5 6-7 14-5 22l-3 12c-2 6 1 12 8 18 7-6 10-12 8-18l-3-12c2-8 0-16-5-22Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M28 6l4-4 4 4-4 3Z', { f: P.A }) +
      tiPath('M26 44c2 6 4 10 6 14 2-4 4-8 6-14', { s: P.D, w: 1.6 });
  });
  tiDef('coop-dehaka', 'Primal beast head', 'StarCraft II co-op', function (P) {
    return tiPath('M14 22C6 16 4 8 8 3c6 4 10 9 12 15M50 22c8-6 10-14 6-19-6 4-10 9-12 15', { f: P.A, s: P.O, w: 2 }) +
      tiPath('M32 12c-14 0-22 10-22 22 0 8 4 14 9 18l5 9h16l5-9c5-4 9-10 9-18 0-12-8-22-22-22Z', { f: P.M, s: P.O, w: 2 }) +
      tiPath('M17 31l9 3M47 31l-9 3', { s: P.D, w: 3 }) +
      tiEllipse(27, 44, 2.2, 3, 0, { f: P.D }) + tiEllipse(37, 44, 2.2, 3, 0, { f: P.D }) +
      tiPath('M24 53l3 5 3-5 4 5 3-5 3 5 3-5', { s: P.D, w: 1.8 });
  });
  tiDef('coop-han-horner', 'Mercenary starship', 'StarCraft II co-op', function (P) {
    return tiPath('M32 3c5 6 8 16 8 28l16 12v6l-16-5v8l6 6v4l-14-4-14 4v-4l6-6v-8L8 49v-6l16-12c0-12 3-22 8-28Z', { f: P.M, s: P.O, w: 2 }) +
      tiEllipse(32, 22, 3.5, 7, 0, { f: P.A, s: P.O, w: 1.4 }) +
      tiPath('M28 60l4 3 4-3', { s: P.A, w: 2.4 });
  });
  tiDef('coop-tychus', 'Revolver', 'StarCraft II co-op', function (P) {
    return tiPath('M4 20h50v8H40l-2 4H24l-4 18c0 3-2 4-5 4h-6c-2 0-3-2-2-4l6-18H6c-2 0-2-2-2-4Z', { f: P.M, s: P.O, w: 2 }) +
      tiCircle(31, 28, 8, { f: P.A, s: P.O, w: 2 }) + tiCircle(31, 28, 2.4, { f: P.D }) +
      tiLine(54, 24, 60, 24, P.A, 3) +
      tiPath('M40 18v-4h6v4', { s: P.M, w: 2.4 }) +
      tiLine(24, 36, 20, 40, P.D, 2);
  });
  tiDef('coop-zeratul', 'Curved warp blade', 'StarCraft II co-op', function (P) {
    return tiPath('M8 56C10 34 22 14 50 6c-6 12-8 20-6 28-8-2-16 4-22 12-4 4-8 8-14 10Z', { f: P.A, s: P.O, w: 2 }) +
      tiPath('M14 52C18 36 28 22 44 12', { s: P.L, w: 2, op: 0.7 }) +
      tiPath('M6 44 20 58l-6 5L2 51Z', { f: P.M, s: P.O, w: 2 }) +
      tiCircle(8, 58, 4, { f: P.M, s: P.O, w: 1.8 });
  });
  tiDef('coop-stetmann', 'Gear with mecha claw', 'StarCraft II co-op', function (P) {
    return tiPath(tiGearPath(26, 38, 24, 18, 8), { f: P.M, s: P.O, w: 2 }) +
      tiCircle(26, 38, 9, { f: P.D, s: P.O, w: 1.6 }) +
      tiPath('M40 22 50 8l8 4-6 12 8 6-4 8-10-4Z', { f: P.A, s: P.O, w: 2 }) +
      tiPath('M56 30c6 2 7 8 3 12', { s: P.A, w: 3.4 }) +
      tiCircle(26, 38, 3.5, { f: P.A });
  });
  tiDef('coop-mengsk', 'Royal crown', 'StarCraft II co-op', function (P) {
    return tiPath('M8 22l10 12 14-22 14 22 10-12-4 30H12Z', { f: P.M, s: P.O, w: 2 }) +
      tiRect(10, 52, 44, 7, { f: P.A, s: P.O, w: 2, rx: 2 }) +
      tiCircle(8, 20, 3.4, { f: P.A, s: P.O, w: 1.4 }) + tiCircle(56, 20, 3.4, { f: P.A, s: P.O, w: 1.4 }) + tiCircle(32, 10, 3.6, { f: P.A, s: P.O, w: 1.4 }) +
      tiCircle(22, 44, 3, { f: P.A }) + tiCircle(32, 44, 3, { f: P.A }) + tiCircle(42, 44, 3, { f: P.A });
  });

  /** true if the value names a built-in title icon */
  function isTitleIconId(v) { return typeof v === 'string' && Object.prototype.hasOwnProperty.call(TITLE_ICONS, v); }
  /** true if the value looks like an image reference (data URI, URL, blob or a file path) */
  function isTitleIconImage(v) { return typeof v === 'string' && (/^(data:image\/|https?:\/\/|blob:)/.test(v) || /[\/\\]/.test(v) || /\.(png|jpe?g|webp|svg|gif)$/i.test(v)); }
  /** palette for built-in title icons, derived from the theme so they work on every design */
  function titleIconPalette(th) {
    var c = th.colors;
    return { M: c.title, A: c.subtitle || c.title, D: mix(c.titleFill, '#000000', 0.45), L: '#ffffff', O: mix(c.titleFill, '#000000', 0.6), B: c.titleFill };
  }
  /** SVG of a built-in title icon placed at (x, y) with the given size */
  function titleIconSVG(id, x, y, size, th) {
    var ic = TITLE_ICONS[id]; if (!ic) return '';
    var P = titleIconPalette(th), k = size / 64;
    return '<g class="ttm-title-icon" data-title-icon="' + esc(id) + '" transform="translate(' + f1(x) + ' ' + f1(y) + ') scale(' + k.toFixed(4) + ')">' + ic.draw(P) + '</g>';
  }


  Ctx.prototype.title = function (L) {
    var doc = this.doc, th = this.th, c = th.colors, t = doc.title, r = L.title;
    if (!r) return '';
    var frameId = t.frame || th.frame, fr = frameDef(doc, frameId), bw = th.titleFrameWidth, fi = fr ? bw * fr.fillInset : 0;
    var customFrT = isCustomFrame(doc, frameId);
    var shT = activeShape(doc, th, frameId);
    var spT = (!customFrT && shT !== 'rect') ? shapeOutlinePath(shT, r.x + fi, r.y + fi, r.w - 2 * fi, r.h - 2 * fi) : '';
    var spTF = (!customFrT && shT !== 'rect') ? shapeOutlinePath(shT, r.x, r.y, r.w, r.h) : '';
    var clipT = (!customFrT && shT !== 'rect') ? ('ttm-ts-' + (this.n++)) : '';
    if (clipT) this.defs.push('<clipPath id="' + clipT + '"><path d="' + spTF + '"/></clipPath>');
    var out = ['<g class="ttm-title" data-kind="title" data-id="title">'];
    var gid = 'ttm-title-g';
    this.defs.push('<linearGradient id="' + gid + '" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="' + mix(c.titleFill, c.title, 0.22) + '"/><stop offset="0.55" stop-color="' + c.titleFill + '"/><stop offset="1" stop-color="' + mix(c.titleFill, c.title, 0.12) + '"/></linearGradient>');
    if (spT) {
      out.push('<path d="' + spT + '" transform="translate(2 5)" fill="#000" opacity="0.45"/>');
      out.push('<path d="' + spT + '" fill="url(#' + gid + ')"/>');
    } else {
      out.push('<rect x="' + f1(r.x + fi + 2) + '" y="' + f1(r.y + fi + 5) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="6" fill="#000" opacity="0.4"/>');
      out.push('<rect x="' + f1(r.x + fi) + '" y="' + f1(r.y + fi) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="5" fill="url(#' + gid + ')"/>');
    }
    var fs = titleFontSize(doc), x = r.x + bw + 26, mid = r.y + r.h / 2;
    if (t.emblem) {
      var es = r.h - 2 * bw - 8, ecx = x + es / 2;
      this.defs.push('<clipPath id="ttm-emblem"><circle cx="' + f1(ecx) + '" cy="' + f1(mid) + '" r="' + f1(es / 2) + '"/></clipPath>');
      out.push('<circle cx="' + f1(ecx) + '" cy="' + f1(mid) + '" r="' + f1(es / 2 + 3) + '" fill="' + c.title + '"/>');
      out.push('<image x="' + f1(ecx - es / 2) + '" y="' + f1(mid - es / 2) + '" width="' + f1(es) + '" height="' + f1(es) + '" preserveAspectRatio="xMidYMid slice" clip-path="url(#ttm-emblem)" href="' + esc(t.emblem) + '"/>');
      x += es + 22;
    }
    var ti = doc.titleIcon;
    if (ti && (isTitleIconId(ti) || isTitleIconImage(ti))) {
      var ts = Math.round((r.h - 2 * fi) * 0.66), tix = x, tiy = mid - ts / 2;
      if (isTitleIconId(ti)) out.push(titleIconSVG(ti, tix, tiy, ts, th));
      else {
        var cid = 'ttm-titleicon-clip-' + (this.n++);
        this.defs.push('<clipPath id="' + cid + '"><rect x="' + f1(tix) + '" y="' + f1(tiy) + '" width="' + f1(ts) + '" height="' + f1(ts) + '" rx="' + f1(ts * 0.14) + '"/></clipPath>');
        out.push('<image class="ttm-title-icon" data-title-icon="custom" x="' + f1(tix) + '" y="' + f1(tiy) + '" width="' + f1(ts) + '" height="' + f1(ts) + '" preserveAspectRatio="xMidYMid meet" clip-path="url(#' + cid + ')" href="' + esc(ti) + '"/>');
      }
      x += ts + 22;
    }
    var center = t.align === 'center', ax = center ? r.x + r.w / 2 : x, anchor = center ? 'middle' : 'start';
    var ty = t.subtitle ? mid + fs * 0.12 : mid + fs * 0.34;
    out.push(this.text(ax + 2, ty + 3, t.text, { family: th.fonts.title, size: fs, weight: 700, anchor: anchor, fill: '#000', opacity: 0.55 }));
    out.push(this.text(ax, ty, t.text, { family: th.fonts.title, size: fs, weight: 700, anchor: anchor, fill: c.title }));
    if (t.subtitle) out.push(this.text(ax, ty + 27, t.subtitle, { family: th.fonts.body, size: 18, anchor: anchor, fill: c.subtitle }));
    if (fr) {
      var frT = this.nineSlice(frameId, r.x, r.y, r.w, r.h, bw);
      out.push(clipT ? '<g clip-path="url(#' + clipT + ')">' + frT + '</g>' : frT);
    }
    if (!customFrT && th.bannerStyle) out.push(bannerDecorSVG(th.bannerStyle, r, th, center, !!this.opts.designPreview));
    if (this.opts.editor && this.opts.selected === 'title') out.push('<rect class="ttm-sel" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="8"/>');
    out.push('</g>');
    return out.join('');
  };

  Ctx.prototype.levels = function (L) {
    var doc = this.doc, th = this.th, c = th.colors, tl = doc.techLevels, self = this;
    if (!L.levels.length) return { bands: '', blocks: '' };
    var bands = [], blocks = [];
    var frameId = th.frame, fr = frameDef(doc, frameId), bw = Math.round(th.boxFrameWidth * 0.85), fi = fr ? bw * fr.fillInset : 0;
    L.levels.forEach(function (lv, i) {
      if (i % 2 === 1) bands.push('<rect x="' + f1(L.treeLeft) + '" y="' + f1(lv.y) + '" width="' + f1(L.treeRight - L.treeLeft) + '" height="' + f1(lv.h) + '" fill="' + (lv.color || c.band) + '"/>');
      else if (lv.color) bands.push('<rect x="' + f1(L.treeLeft) + '" y="' + f1(lv.y) + '" width="' + f1(L.treeRight - L.treeLeft) + '" height="' + f1(lv.h) + '" fill="' + lv.color + '"/>');
      if (i > 0) bands.push('<line x1="' + f1(MARGIN) + '" y1="' + f1(lv.y) + '" x2="' + f1(L.treeRight) + '" y2="' + f1(lv.y) + '" stroke="' + c.bandLine + '" stroke-width="1.4" stroke-dasharray="10 7"/>');
      var r = { x: lv.x, y: lv.y + 5, w: lv.w, h: lv.h - 10 };
      var out = ['<g class="ttm-level" data-kind="level" data-id="' + i + '">'];
      var customFrL = isCustomFrame(doc, frameId);
      var shL = activeShape(doc, th, frameId);
      var spL = (!customFrL && shL !== 'rect') ? shapeOutlinePath(shL, r.x + fi, r.y + fi, r.w - 2 * fi, r.h - 2 * fi) : '';
      var spLF = (!customFrL && shL !== 'rect') ? shapeOutlinePath(shL, r.x, r.y, r.w, r.h) : '';
      var clipL = (!customFrL && shL !== 'rect') ? ('ttm-ls-' + i + '-' + (self.n++)) : '';
      if (clipL) self.defs.push('<clipPath id="' + clipL + '"><path d="' + spLF + '"/></clipPath>');
      if (spL) {
        out.push('<path d="' + spL + '" transform="translate(2 4)" fill="#000" opacity="0.4"/>');
        out.push('<path d="' + spL + '" fill="' + c.levelFill + '"/>');
      } else out.push('<rect x="' + f1(r.x + fi) + '" y="' + f1(r.y + fi) + '" width="' + f1(r.w - 2 * fi) + '" height="' + f1(r.h - 2 * fi) + '" rx="5" fill="' + c.levelFill + '"/>');
      var tw = r.w - 2 * bw - 16, size = 19, f, lines;
      // r6 (Sasbe): tier labels show only the tier itself (first line), never the unlocking building names
      var lvName = String(lv.name == null ? '' : lv.name).split('\n')[0].trim();
      for (; size >= 12; size--) { f = fontCss(th.fonts.title, size, 700); lines = wrap(lvName, tw, f).lines; if (lines.length * size * 1.25 <= r.h - 2 * bw - 10 && !lines.some(function (l) { return /-$/.test(l); })) break; }
      var lh = size * 1.25, y0 = r.y + r.h / 2 - lines.length * lh / 2 + size * 0.95;
      lines.forEach(function (l, k) { out.push(self.text(r.x + r.w / 2, y0 + k * lh, l, { family: th.fonts.title, size: size, weight: 700, anchor: 'middle', fill: c.levelText })); });
      if (fr) {
        var frL = self.nineSlice(frameId, r.x, r.y, r.w, r.h, bw);
        out.push(clipL ? '<g clip-path="url(#' + clipL + ')">' + frL + '</g>' : frL);
      }
      if (!customFrL && shL !== 'rect') out.push(shapeOrnaments(shL, r, th, 'level'));
      if (self.opts.editor && self.opts.selected === 'level:' + i) out.push('<rect class="ttm-sel" x="' + f1(r.x - 4) + '" y="' + f1(r.y - 4) + '" width="' + f1(r.w + 8) + '" height="' + f1(r.h + 8) + '" rx="8"/>');
      out.push('</g>');
      blocks.push(out.join(''));
    });
    if (tl.heading && L.levels.length) {
      blocks.push(this.text(MARGIN + tl.width / 2, L.levels[0].y - 8, tl.heading.toUpperCase(), { family: th.fonts.body, size: 12, weight: 700, anchor: 'middle', spacing: 1.5, fill: c.muted }));
    }
    return { bands: bands.join(''), blocks: blocks.join('') };
  };

  Ctx.prototype.labels = function (routes, L) {
    var th = this.th, out = [], placed = [], self = this;
    var obst = Object.keys(L.nodes).map(function (k) { return L.nodes[k]; }).concat(Object.keys(L.boxes).map(function (k) { return L.boxes[k]; }));
    function hit(r) {
      return obst.concat(placed).some(function (o) { return r.x < o.x + o.w && o.x < r.x + r.w && r.y < o.y + o.h && o.y < r.y + r.h; });
    }
    routes.forEach(function (rt) {
      if (!rt.e.label && !rt.e.orGroup) return;
      var lab = rt.e.label || 'OR';
      var st = edgeStyle(self.doc, rt.e.kind, th);
      var f = fontCss(th.fonts.body, 11.5, 700), w = measure(lab, f) + 14, h = 19;
      var segs = [];
      for (var i = 0; i < rt.points.length - 1; i++) {
        var a = rt.points[i], b = rt.points[i + 1];
        segs.push({ a: a, b: b, len: Math.hypot(b.x - a.x, b.y - a.y) });
      }
      segs.sort(function (p, q) { return q.len - p.len; });
      var best = null;
      for (var s = 0; s < segs.length && !best; s++) {
        var sg = segs[s];
        for (var tpos = 0.5; tpos > 0.1 && !best; tpos -= 0.13) {
          [tpos, 1 - tpos].forEach(function (tt) {
            if (best) return;
            var cx = sg.a.x + (sg.b.x - sg.a.x) * tt, cy = sg.a.y + (sg.b.y - sg.a.y) * tt;
            var r = { x: cx - w / 2, y: cy - h / 2, w: w, h: h };
            if (!hit(r)) best = r;
          });
        }
      }
      if (!best) { var sg0 = segs[0]; best = { x: (sg0.a.x + sg0.b.x) / 2 - w / 2, y: (sg0.a.y + sg0.b.y) / 2 - h / 2, w: w, h: h }; self.warnings.push('label "' + lab + '" (' + rt.e.from + ' -> ' + rt.e.to + ') overlaps something'); }
      placed.push(best);
      out.push('<g class="ttm-label" data-kind="edge" data-id="' + rt.idx + '"><rect x="' + f1(best.x) + '" y="' + f1(best.y) + '" width="' + f1(w) + '" height="' + h + '" rx="9.5" fill="' + th.colors.labelFill + '" stroke="' + st.color + '" stroke-width="1.2"/>' +
        self.text(best.x + w / 2, best.y + 13.4, lab, { family: th.fonts.body, size: 11.5, weight: 700, anchor: 'middle', fill: st.color }) + '</g>');
    });
    return out.join('');
  };


  /** r6 (Sasbe): edges that the placement already makes obvious ("position = requirement").
   *  Returns '' if the edge is NOT implied, otherwise a short reason code. */
  function tierInfo(doc) {
    var tl = doc.techLevels, starts = [];
    if (tl && tl.show !== false && tl.levels && tl.levels.length) {
      var acc = 0;
      tl.levels.forEach(function (l) { starts.push(acc); acc += Math.max(1, Math.floor(l.rowSpan || 1)); });
      return { starts: starts, end: acc };
    }
    return { starts: [], end: 0 };
  }
  function impliedReason(doc, e, byId, groupsById, TI) {
    var nodes = doc.nodes || [], edges = doc.edges || [];
    var a = byId[e.from], b = byId[e.to];
    var kind = e.kind || 'unlocks';
    // never hide edges carrying an explicit annotation (e.g. "Lv 2–3", "2× any") or OR grouping
    if ((e.label && String(e.label).trim()) || e.orGroup) return '';
    // benefit lines of general upgrades are replaced by the badges on the units
    if (kind === 'affects' && a && b && a.badgeSymbol && (b.upgradeBadges || []).indexOf(a.id) >= 0) return 'badge';
    // edge into a group frame: implied if the requirement holds for every member
    var g = groupsById[e.to];
    if (a && g) {
      var mem = (g.members || []).map(function (m) { return byId[m]; }).filter(Boolean);
      if (!mem.length) return '';
      var all = mem.every(function (m) { return impliedPair(doc, a, m, kind, byId, TI) !== ''; });
      if (all && mem.every(function (m) { return producerLink(impliedPair(doc, a, m, kind, byId, TI), kind); })) return '';
      return all ? 'group' : '';
    }
    if (!a || !b) return '';
    var r = impliedPair(doc, a, b, kind, byId, TI);
    return producerLink(r, kind) ? '' : r;
  }
  /** #128: producer -> trained unit/hero and research building/unit -> upgrade lines are always drawn,
   *  even when the placement (unit under its producer, upgrade under its building or unit) or a requirement chip also implies them.
   *  Tier-row, chip, badge and prerequisite (unlocks) implications stay hidden as before. */
  function producerLink(r, kind) {
    if (kind !== 'trains' && kind !== 'researches' && kind !== 'morphs') return false;
    return r === 'under-producer' || r === 'under-research' || r === 'under-unit' || r === 'beside' || r === 'chip' || r === 'tier';
  }
  function tierOf(TI, row) {
    var t = -1;
    for (var i = 0; i < TI.starts.length; i++) if (row >= TI.starts[i]) t = i;
    return t;
  }
  function impliedPair(doc, a, b, kind, byId, TI) {
    var nodes = doc.nodes || [];
    if (kind === 'affects') return (a.badgeSymbol && (b.upgradeBadges || []).indexOf(a.id) >= 0) ? 'badge' : '';
    if (['unlocks', 'trains', 'researches', 'morphs'].indexOf(kind) < 0) return '';
    // r8: explicit requirement chip (n.badge) on target replaces a cross-tree prerequisite edge
    if (b.badge && (kind === 'unlocks' || kind === 'trains' || kind === 'researches' || kind === 'morphs')) {
      var bt = String(b.badge).trim().toLowerCase();
      var an = String(a.name || '').trim().toLowerCase(), aid = String(a.id || '').trim().toLowerCase();
      if (bt === aid || bt === an || (bt.length >= 2 && an.indexOf(bt) === 0)) return 'chip';
      if ((bt === 'eb' && /engineering bay/.test(an)) || (bt === 'fc' && /fusion core/.test(an)) || (bt === 'bar' && /barracks/.test(an)) || (bt === 'fac' && /factory/.test(an)) || (bt === 'sp' && /starport/.test(an)) || (bt === 'ip' && /infestation pit/.test(an)) || (bt === 'pool' && /spawning pool/.test(an))
        || (bt === 'lm' && /lumber mill/.test(an))
        || (bt === 'bs' && /blacksmith/.test(an))
        || (bt === 'gy' && /graveyard/.test(an))
        || (bt === 'acad' && /academy/.test(an))
        || (bt === 'cc' && /command center/.test(an))
        || (bt === 'wm' && /war mill/.test(an))
        || (bt === 'sl' && /spirit lodge/.test(an))
        || (bt === 'bea' && /beastiary/.test(an))
        || (bt === 'aow' && /ancient of war/.test(an))
        || (bt === 'aol' && /ancient of lore/.test(an))
        || (bt === 'aowd' && /ancient of wind/.test(an))
        || (bt === 'hh' && /hunter.?s hall/.test(an))
        || (bt === 'tol' && /tree of life/.test(an))
        || (bt === 'toa' && /tree of ages/.test(an))
        || (bt === 'toe' && /tree of eternity/.test(an))
        || (bt === 'th' && /town hall/.test(an))
        || (bt === 'gh' && /great hall/.test(an))
        || (bt === 'sh' && /stronghold/.test(an))
        || (bt === 'fort' && /fortress/.test(an))
        || (bt === 'nec' && /necropolis/.test(an))
        || (bt === 'hod' && /halls of the dead/.test(an))
        || (bt === 'bc' && /black citadel/.test(an))
        || (bt === 'evo' && /evolution chamber/.test(an))
        || (bt === 'bn' && /baneling nest/.test(an))
        || (bt === 'rw' && /roach warren/.test(an))
        || (bt === 'hd' && /hydralisk den/.test(an))
        || (bt === 'ld' && /lurker den/.test(an))
        || (bt === 'st' && /stargate/.test(an))
        || (bt === 'rb' && /robotics/.test(an))
        || (bt === 'tw' && /twilight/.test(an))
        || (bt === 'gw' && /gateway/.test(an))
        || (bt === 'cyb' && /cybernetics/.test(an))
        || (bt === 'arm' && /armory/.test(an))
        || (bt === 'ga' && /ghost academy/.test(an))
        || (bt === 'pw' && /primal warden/.test(an))
        || (bt === 'tot' && /temple of tides/.test(an))
        || (bt === 'sfp' && /strike fighter/.test(an))
        || (bt === 'eso' && /earthsplitter/.test(an))
        || (bt === 'cf' && /core forge/.test(an))
        || (bt === 'ac' && /assault cluster/.test(an))
        || (bt === 'dl' && /defensive lattice/.test(an))
        || (bt === 'aok' && /altar of kings/.test(an))
        || (bt === 'av' && /arcane vault/.test(an))
        || (bt === 'aoe' && /altar of elders/.test(an))
        || (bt === 'aown' && /ancient of wonders/.test(an))
        || (bt === 'aod' && /altar of darkness/.test(an))
        || (bt === 'tor' && /tomb of relics/.test(an))
        || (bt === 'zr' && /zerg research/.test(an))
        || (bt === 'pr' && /protoss research/.test(an))
        || (bt === 'tl' && /tech lab/.test(an))
        || (bt === 'lm' && /lumber mill/.test(an))
        || (bt === 'bs' && /blacksmith/.test(an))
        || (bt === 'gy' && /graveyard/.test(an))
      ) return 'chip';
      // Match multi-word initials or comma-separated badge tokens (e.g. "CC, EB")
      var parts = bt.split(/[,/·]+/).map(function (s) { return s.trim(); }).filter(Boolean);
      if (parts.length > 1 && parts.some(function (pt) { return pt === aid || pt === an || (pt.length >= 2 && an.indexOf(pt) === 0); })) return 'chip';
    }
    // (d) unit -> its research directly beside it (same row, adjacent, only abilities in between)
    if (a.type === 'unit' && b.type === 'ability' && a.row === b.row) {
      var lo = Math.min(a.col + (a.w || 1) - 1, b.col + (b.w || 1) - 1), hi = Math.max(a.col, b.col);
      var blocked = nodes.some(function (n) { return n !== a && n !== b && n.row === a.row && n.col > lo && n.col < hi && n.type !== 'ability'; });
      var adj = nodes.some(function (n) { return n !== a && n !== b && n.row === a.row && n.col > lo && n.col < hi; });
      if (!blocked) return 'beside';
    }
    // (d2) unit -> its research directly under it (same column, lower row in same tier, only abilities/empty between)
    if (a.type === 'unit' && b.type === 'ability' && b.col === a.col && b.row > a.row) {
      var teU = Infinity;
      if (TI.starts.length) { var tu = tierOf(TI, a.row); teU = TI.starts[tu + 1] != null ? TI.starts[tu + 1] : TI.end; }
      var clearBelow = b.row < teU;
      for (var rr = a.row + 1; rr < b.row && clearBelow; rr++) (function (rw) { if (nodes.some(function (n) { return n.col === a.col && n.row === rw && n.type !== 'ability'; })) clearBelow = false; })(rr);
      if (clearBelow) return 'under-unit';
    }
    if (a.type === 'building') {
      // (b) building -> its research row directly under it (below, starting in the building column or right of it, same tier band)
      if (b.type === 'ability' && b.row > a.row && b.col >= a.col) {
        var te = Infinity;
        if (TI.starts.length) { var tb = tierOf(TI, a.row); te = TI.starts[tb + 1] != null ? TI.starts[tb + 1] : TI.end; }
        // the next building to the right in the same building row bounds this building's columns
        // bounded by the next building to the right on the building row, unless that building is itself researched/unlocked
        // from this building (e.g. Forge -> Photon Cannon standing behind the Forge upgrades)
        var nextCol = Infinity, nextB = null;
        nodes.forEach(function (n) { if (n.type === 'building' && n.row === a.row && n.col > a.col && n.col < nextCol) { nextCol = n.col; nextB = n; } });
        if (nextB && (doc.edges || []).some(function (x) { return x.from === a.id && x.to === nextB.id; })) nextCol = Infinity;
        // a research that sits below a unit in the same column within the same tier (only abilities/empty between) belongs to that unit, not to the building
        var underUnit = nodes.some(function (n) {
          if (n.type !== 'unit' || n.col !== b.col || n.row >= b.row || n.row <= a.row) return false;
          for (var rr2 = n.row + 1; rr2 < b.row; rr2++) {
            if (nodes.some(function (x) { return x.col === b.col && x.row === rr2 && x.type !== 'ability'; })) return false;
          }
          return true;
        });
        if (b.row < te && b.col < nextCol && !underUnit) return 'under-research';
      }
      // (c) producing building -> unit directly under it in its column
      if (b.type === 'unit' && b.col === a.col && b.row > a.row) {
        var betweenB = nodes.some(function (n) { return n.type === 'building' && n !== a && n.col === a.col && n.row > a.row && n.row < b.row; });
        if (!betweenB) return 'under-producer';
      }
      // (a) tier building -> anything in its tier (the leftmost building of the tier start row is the tier building)
      if (TI.starts.length) {
        var t = tierOf(TI, a.row);
        if (t >= 0 && TI.starts[t] === a.row) {
          var left = nodes.filter(function (n) { return n.type === 'building' && n.row === a.row; }).sort(function (x, y) { return x.col - y.col; })[0];
          // r8 (t1595 / Sasbe): the leftmost building of a tier start row is the tier requirement for every
          // building ON that tier start row (documented explicitly in the Legend). Nodes on other rows get short
          // edges, a group frame, or an explicit top-right requirement chip (n.badge) instead of cross-tree lines.
          if (left && left.id === a.id && b.row === a.row && b.type === 'building') return 'tier-row';
          if (left && left.id === a.id && tierOf(TI, b.row) === t && Math.abs((a.col || 0) - (b.col || 0)) <= 1 && Math.abs((a.row || 0) - (b.row || 0)) <= 1) return 'tier';
        }
      }
    }
    return '';
  }
  function impliedContext(doc) {
    var byId = {}, groupsById = {};
    (doc.nodes || []).forEach(function (n) { byId[n.id] = n; });
    (doc.groups || []).forEach(function (g) { groupsById[g.id] = g; });
    return { byId: byId, groupsById: groupsById, TI: tierInfo(doc) };
  }
  /** returns a copy of doc whose edge list contains only the edges that are drawn */
  function visibleEdgeDoc(doc) {
    if (doc.showImpliedEdges === true) return doc;
    var c = impliedContext(doc), d = Object.assign({}, doc);
    // keep the index of each edge in doc.edges: the editor addresses connections by that index (data-id),
    // so dropping implied edges must not renumber the remaining ones
    d.edges = [];
    (doc.edges || []).forEach(function (e, i) {
      if (impliedReason(doc, e, c.byId, c.groupsById, c.TI)) return;
      var cp = Object.assign({}, e); cp._ttmIndex = i; d.edges.push(cp);
    });
    return d;
  }

  /** renders a document to an SVG string. opts: {editor, selected, embedFonts} -> {svg, width, height, warnings, layout} */
  function render(docIn, opts) {
    opts = opts || {};
    var doc = normalize(docIn), th = themeOf(doc), ctx = new Ctx(doc, th, opts);
    var L = computeLayout(doc, th);
    // editor: draw every connection (also ones implied by position) so each can be clicked, changed or deleted
    var routes = routeEdges(opts.editor ? doc : visibleEdgeDoc(doc), L);
    var c = th.colors, W = L.W, H = L.H;
    var body = [];
    ctx.defs.push('<linearGradient id="ttm-bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + c.bgTop + '"/><stop offset="1" stop-color="' + c.bgBottom + '"/></linearGradient>');
    ctx.defs.push('<radialGradient id="ttm-vig" cx="0.5" cy="0.45" r="0.75"><stop offset="0.55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="' + c.vignette + '"/></radialGradient>');
    body.push('<rect class="ttm-bg" data-kind="bg" width="' + W + '" height="' + H + '" fill="url(#ttm-bg)"/>');
    body.push(bgLayerSVG(ctx, th, W, H));
    body.push('<rect width="' + W + '" height="' + H + '" fill="url(#ttm-vig)" pointer-events="none"/>');
    var lv = ctx.levels(L);
    body.push(lv.bands);
    if (opts.editor && opts.showGrid) {
      var gl = [];
      for (var gx = 0; gx < L.cols + 3; gx++) for (var gy = 0; gy < L.rows + 3; gy++)
        gl.push('<rect x="' + f1(L.cx(gx)) + '" y="' + f1(L.cy(gy)) + '" width="' + L.cell.cw + '" height="' + L.cell.rh + '" class="ttm-gridcell"/>');
      body.push('<g pointer-events="none">' + gl.join('') + '</g>');
    }
    body.push(ctx.title(L));
    body.push(lv.blocks);
    (doc.groups || []).forEach(function (g) { if (L.groups[g.id]) body.push(ctx.group(g, L.groups[g.id])); });
    var edgeOut = [], icEd = impliedContext(doc);
    if (doc.bundleEdges !== false && !opts.editor) {
      var bOrder = [], bMap = {};
      routes.forEach(function (rt) {
        var bk = rt.bundleKey || (rt.e.from + '|' + (rt.e.kind || 'unlocks') + '|' + (rt.e.orGroup || ''));
        if (!bMap[bk]) { bMap[bk] = []; bOrder.push(bk); }
        bMap[bk].push(rt);
      });
      bOrder.forEach(function (bk) {
        var grp = bMap[bk], r0 = grp[0];
        var st = edgeStyle(doc, r0.e.kind, th);
        if (r0.e.orGroup) st = merge(st, { dash: '2 5', cap: 'round', width: Math.max(2.4, st.width || 2) });
        edgeOut.push('<g class="ttm-edge ttm-edge-bundle' + (r0.e.orGroup ? ' ttm-edge-or' : '') + '" data-kind="edge-bundle" data-bundle="' + esc(bk) + '">' + ctx.edgeBundle(grp, st) + '</g>');
      });
    } else {
      routes.forEach(function (rt) {
        var st = edgeStyle(doc, rt.e.kind, th);
        if (rt.e.orGroup) st = merge(st, { dash: '2 5', cap: 'round', width: Math.max(2.4, st.width || 2) });
        var impliedEd = opts.editor && doc.showImpliedEdges !== true && !!impliedReason(doc, rt.e, icEd.byId, icEd.groupsById, icEd.TI);
        var selEd = opts.editor && opts.selectedEdge != null && opts.selectedEdge === rt.idx;
        edgeOut.push('<g class="ttm-edge' + (rt.e.orGroup ? ' ttm-edge-or' : '') + (impliedEd ? ' ttm-edge-implied' : '') + (selEd ? ' ttm-edge-selected' : '') + '" data-kind="edge" data-id="' + rt.idx + '">' +
          (selEd ? '<path class="ttm-edge-selhalo" d="M' + rt.points.map(function (p) { return f1(p.x) + ' ' + f1(p.y); }).join(' L') + '" fill="none" stroke="#ffe27a" stroke-opacity="0.55" stroke-width="11" stroke-linejoin="round" stroke-linecap="round" pointer-events="none"/>' : '') +
          ctx.edgePath(rt.points, st) +
          (opts.editor ? '<path class="ttm-edge-hit" d="M' + rt.points.map(function (p) { return f1(p.x) + ' ' + f1(p.y); }).join(' L') + '" fill="none" stroke="transparent" stroke-width="18" pointer-events="stroke"/>' : '') + '</g>');
      });
    }
    body.push('<g class="ttm-edges">' + edgeOut.join('') + '</g>');
    doc.boxes.forEach(function (b) { body.push(ctx.box(b, L.boxes[b.id])); });
    doc.nodes.forEach(function (n) { body.push(ctx.node(n, L.nodes[n.id])); });
    body.push(ctx.labels(routes, L));
    if (opts.editor) (doc.groups || []).forEach(function (g) { if (L.groups[g.id]) body.push(ctx.groupControls(g, L.groups[g.id])); });
    var style = '';
    if (opts.embedFonts) {
      var fams = [th.fonts.title, th.fonts.body], css = [];
      fams.forEach(function (fam) { (FONT_FILES[fam] || []).forEach(function (ff) {
        var src = ASSETS.fonts[ff.file]; if (!src) return;
        css.push('@font-face{font-family:"' + fam + '";font-weight:' + ff.weight + ';src:url(' + src + ') format("truetype");}');
      }); });
      style = '<style>' + css.join('') + '</style>';
    }
    var svg = '<svg xmlns="' + SVGNS + '" xmlns:xlink="' + XLINK + '" class="ttm-svg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">' +
      '<defs>' + style + ctx.defs.join('') + '</defs>' + body.join('') + '</svg>';
    var warnings = L.warnings.concat(ctx.warnings);
    return { svg: svg, width: W, height: H, warnings: warnings, layout: L, routes: routes, doc: doc };
  }

  /** geometric self-check used by the CLI and tests: overlapping nodes/boxes, edges crossing nodes */
  function checkLayout(res) {
    var L = res.layout, probs = [];
    var items = Object.keys(L.nodes).map(function (k) { return { id: k, r: L.nodes[k] }; }).concat(Object.keys(L.boxes).map(function (k) { return { id: k, r: L.boxes[k] }; }));
    for (var i = 0; i < items.length; i++) for (var j = i + 1; j < items.length; j++) {
      var a = items[i].r, b = items[j].r;
      if (a.x < b.x + b.w - 1 && b.x < a.x + a.w - 1 && a.y < b.y + b.h - 1 && b.y < a.y + a.h - 1) probs.push('overlap: ' + items[i].id + ' / ' + items[j].id);
    }
    res.routes.forEach(function (rt) {
      for (var s = 0; s < rt.points.length - 1; s++) {
        var p = rt.points[s], q = rt.points[s + 1];
        items.forEach(function (it) {
          if (it.id === rt.e.from || it.id === rt.e.to) return;
          var r = it.r, lo, hi;
          if (Math.abs(p.x - q.x) < 0.5) { lo = Math.min(p.y, q.y); hi = Math.max(p.y, q.y); if (p.x > r.x + 2 && p.x < r.x + r.w - 2 && hi > r.y + 2 && lo < r.y + r.h - 2) probs.push('edge ' + rt.e.from + '->' + rt.e.to + ' crosses ' + it.id); }
          else { lo = Math.min(p.x, q.x); hi = Math.max(p.x, q.x); if (p.y > r.y + 2 && p.y < r.y + r.h - 2 && hi > r.x + 2 && lo < r.x + r.w - 2) probs.push('edge ' + rt.e.from + '->' + rt.e.to + ' crosses ' + it.id); }
        });
      }
    });
    // r7: detect ambiguous collinear overlaps between DIFFERENT edge bundles (within 1.5 px, > 10 px overlap)
    var segs = [];
    res.routes.forEach(function (rt) {
      var bk = rt.bundleKey || (rt.e.from + '|' + (rt.e.kind || 'unlocks') + '|' + (rt.e.orGroup || ''));
      for (var s = 0; s < rt.points.length - 1; s++) {
        var p = rt.points[s], q = rt.points[s + 1];
        if (Math.hypot(q.x - p.x, q.y - p.y) < 10) continue;
        if (Math.abs(p.y - q.y) < 0.5) segs.push({ bk: bk, e: rt.e, h: true, pos: (p.y + q.y) / 2, lo: Math.min(p.x, q.x), hi: Math.max(p.x, q.x) });
        else if (Math.abs(p.x - q.x) < 0.5) segs.push({ bk: bk, e: rt.e, h: false, pos: (p.x + q.x) / 2, lo: Math.min(p.y, q.y), hi: Math.max(p.y, q.y) });
      }
    });
    for (var si = 0; si < segs.length; si++) {
      for (var sj = si + 1; sj < segs.length; sj++) {
        var A = segs[si], B = segs[sj];
        if (A.bk === B.bk || A.h !== B.h) continue;
        if (Math.abs(A.pos - B.pos) < 1.5) {
          var ov = Math.min(A.hi, B.hi) - Math.max(A.lo, B.lo);
          if (ov > 10) probs.push('bundle-overlap: ' + A.e.from + '->' + A.e.to + ' overlaps ' + B.e.from + '->' + B.e.to + ' (' + Math.round(ov) + ' px)');
        }
      }
    }
    return probs.filter(function (v, i, a) { return a.indexOf(v) === i; });
  }

  /** r4 layout rules (Sasbe): tier start rows hold only buildings, no larva nodes/edges in Zerg trees,
      requirement edges not overly long, OR alternatives declared consistently and annotated compactly. */
  function checkRules(doc) {
    var probs = [], nodes = doc.nodes || [], edges = doc.edges || [], byId = {};
    nodes.forEach(function (n) { byId[n.id] = n; });
    var nm = function (n) { return String((n && n.name) || '').replace(/\n/g, ' '); };
    var isLegend = function (n) { return /^badgelegend_/.test(n.id); };
    // tier start rows
    var tl = doc.techLevels, starts = [];
    if (tl && tl.show !== false && tl.levels && tl.levels.length) {
      var acc = 0;
      tl.levels.forEach(function (l) { starts.push(acc); acc += Math.max(1, Math.floor(l.rowSpan || 1)); });
    }
    if (starts.length > 1 || (starts.length === 1 && tl.levels.length === 1 && Math.floor(tl.levels[0].rowSpan || 1) > 1)) {
      nodes.forEach(function (n) {
        if (isLegend(n) || n.type === 'building') return;
        if (n.type === 'unit' && starts.indexOf(n.row) >= 0) probs.push('rule tier-start-units: unit "' + nm(n) + '" (' + n.id + ') is on the first row of tier ' + (starts.indexOf(n.row) + 1) + ' (row ' + n.row + '); the first row of a tier holds only buildings');
      });
    }
    // larva nodes / larva edges
    var larvaIds = {};
    nodes.forEach(function (n) { if (n.type === 'unit' && /^larva$/i.test(nm(n).trim())) larvaIds[n.id] = 1; });
    nodes.forEach(function (n) { if (larvaIds[n.id]) probs.push('rule larva-edges: larva node "' + nm(n) + '" (' + n.id + ') should not be a tree node; use a "Larva Production" ability at the hall and a larva badge on larva-produced units');
    });
    edges.forEach(function (e, i) {
      if (larvaIds[e.from] || larvaIds[e.to]) probs.push('rule larva-edges: edge ' + e.from + '->' + e.to + ' (edges[' + i + ']) touches the larva node');
    });
    // Compute visible edges up front so long-requirement & r8 checks inspect only actually drawn edges
    var ic = impliedContext(doc);
    var visE = (doc.showImpliedEdges === true) ? edges : edges.filter(function (e) { return !impliedReason(doc, e, ic.byId, ic.groupsById, ic.TI); });
    // long requirement edges (grid distance, drawn edges only)
    var LONG_COLS = 6, LONG_ROWS = 6;
    visE.forEach(function (e, i) {
      if (['unlocks', 'requires', undefined, ''].indexOf(e.kind) < 0) return;
      var a = byId[e.from], b = byId[e.to];
      if (!a || !b || isLegend(a) || isLegend(b)) return;
      var dc = Math.abs((a.col || 0) - (b.col || 0)), dr = Math.abs((a.row || 0) - (b.row || 0));
      // False-positive exclusion (documented in SCHEMA.md): a straight vertical requirement edge whose two
      // nodes share the same column (dc === 0) is a legitimate layout - tiers run top to bottom and a unit or
      // building unlocked in a later tier sits in the column of its earlier prerequisite, so the edge is a
      // straight vertical line that never crosses the tree sideways. Only edges that also shift sideways
      // (dc > 0) can be "overly long" in the sense of the rule, so the row limit applies only when dc > 0.
      // The thresholds themselves are unchanged.
      if (dc === 0) return;
      if (dc > LONG_COLS || dr > LONG_ROWS) probs.push('rule long-requirement: ' + nm(a) + ' -> ' + nm(b) + ' (edges[' + i + ']) spans ' + dc + ' columns / ' + dr + ' rows; put the prerequisite close to what it unlocks');
    });
    // OR alternatives
    var groups = {};
    edges.forEach(function (e, i) {
      if (e.label && String(e.label).trim().split(/\s+/).length > 2) probs.push('rule or-consistency: edge ' + e.from + '->' + e.to + ' label "' + e.label + '" has more than two words');
      if (e.orGroup) (groups[e.orGroup] = groups[e.orGroup] || []).push(e);
      else if (e.label && /^or$/i.test(String(e.label).trim())) probs.push('rule or-consistency: edge ' + e.from + '->' + e.to + ' is labelled OR but has no orGroup');
    });
    Object.keys(groups).forEach(function (g) {
      var es = groups[g], tos = {}, labels = {};
      es.forEach(function (e) { tos[e.to] = 1; if (e.label) labels[e.label] = 1; });
      if (es.length < 2) probs.push('rule or-consistency: alternative group "' + g + '" has only one edge');
      if (Object.keys(tos).length > 1) probs.push('rule or-consistency: alternative group "' + g + '" mixes targets ' + Object.keys(tos).join(', '));
      if (Object.keys(labels).length > 1) probs.push('rule or-consistency: alternative group "' + g + '" uses different labels (' + Object.keys(labels).join(' / ') + ')');
    });
    // morph units next to their source units (same tier, grid distance)
    edges.forEach(function (e, i) {
      if (e.kind !== 'morphs') return;
      var a = byId[e.from], b = byId[e.to];
      if (!a || !b || a.type !== 'unit' || b.type !== 'unit') return;
      var dc = Math.abs((a.col || 0) - (b.col || 0)), dr = Math.abs((a.row || 0) - (b.row || 0));
      if (dc + dr > 3 && dr <= 3) probs.push('rule morph-adjacency: morph "' + nm(a) + '" -> "' + nm(b) + '" (' + dc + ' columns / ' + dr + ' rows apart); morph units sit directly next to their source units');
    });

    // r6 strict rules (Sasbe): tier labels only "Tier N", no badge-only nodes, no abilities on tier start rows,
    // unit researches directly under their unit, building researches under their building (never directly under a unit).
    if (tl && tl.show !== false && tl.levels && tl.levels.length) {
      tl.levels.forEach(function (l, i) {
        var raw = String((l && l.name) || '');
        if (/\n/.test(raw.trim())) probs.push('rule r6-tier-label: level ' + (i + 1) + ' label "' + raw.replace(/\n/g, ' / ') + '" has extra lines; keep only the tier label');
        if (raw.trim() && !/^Tier\s+\d+(?:\.5)?$/i.test(raw.trim())) probs.push('rule r6-tier-label: level ' + (i + 1) + ' label "' + raw.trim() + '" must use format "Tier N" or "Tier N.5"');
        nodes.forEach(function (n) {
          if (n.type !== 'building') return;
          var bn = nm(n).trim();
          if (bn.length >= 3 && raw.trim().toLowerCase() !== ('tier ' + (i + 1)) && raw.toLowerCase().indexOf(bn.toLowerCase()) >= 0) {
            probs.push('rule r6-tier-label: level ' + (i + 1) + ' label "' + raw.replace(/\n/g, ' / ') + '" contains building name "' + bn + '"');
          }
        });
      });
    }
    nodes.forEach(function (n) {
      if (isLegend(n) || (n.type === 'ability' && /^badge/i.test(String(n.tag || '').trim()))) {
        probs.push('rule r6-badge-node: duplicate badge-only node "' + nm(n) + '" (' + n.id + '); put badgeSymbol on the upgrade node itself');
      }
      if (starts.length && n.type === 'ability' && starts.indexOf(n.row) >= 0) {
        probs.push('rule r6-building-row: ability "' + nm(n) + '" (' + n.id + ') is on tier start row ' + n.row + '; the first row of a tier holds only buildings');
      }
    });
    // Per-research placement checks (skip when a group frame owns the research layout)
    var TIr = tierInfo(doc);
    var inSameBand = function (r1, r2) { return !TIr.starts.length || tierOf(TIr, r1) === tierOf(TIr, r2); };
    var unitAbove = function (a) {
      return nodes.some(function (n) {
        if (n.type !== 'unit' || n.col !== a.col || n.row >= a.row || !inSameBand(n.row, a.row)) return false;
        for (var rr = n.row + 1; rr < a.row; rr++) {
          if (nodes.some(function (x) { return x.col === a.col && x.row === rr && x.type !== 'ability'; })) return false;
        }
        return true;
      });
    };
    nodes.forEach(function (a) {
      if (a.type !== 'ability' || isLegend(a)) return;
      var usrc = edges.filter(function (e) { return e.to === a.id && (e.kind === 'researches') && byId[e.from] && byId[e.from].type === 'unit'; }).map(function (e) { return byId[e.from]; });
      var bsrc = edges.filter(function (e) { return e.to === a.id && (e.kind === 'researches') && byId[e.from] && byId[e.from].type === 'building'; }).map(function (e) { return byId[e.from]; });
      var affu = edges.filter(function (e) { return e.from === a.id && e.kind === 'affects' && byId[e.to] && byId[e.to].type === 'unit'; }).map(function (e) { return byId[e.to]; });
      if (usrc.length) {
        var okU = usrc.some(function (u) { return a.col === u.col && a.row > u.row; });
        if (!okU) probs.push('rule r6-unit-research: "' + nm(a) + '" (' + a.id + ') should sit directly under its unit ' + usrc.map(function (u) { return u.id; }).join('/'));
      } else if (!a.badgeSymbol && affu.length >= 1 && affu.length <= 3) {
        var okM = affu.some(function (u) { return a.col === u.col && a.row > u.row; });
        if (!okM) probs.push('rule r6-multi-unit-upgrade: "' + nm(a) + '" (' + a.id + ') benefits ' + affu.map(function (u) { return u.id; }).join(', ') + ' and should sit under one of them');
      } else if (bsrc.length) {
        var b = bsrc[0];
        var sameTier = inSameBand(b.row, a.row);
        if (sameTier && !(a.row > b.row && a.col >= b.col)) {
          probs.push('rule r6-building-research: "' + nm(a) + '" (' + a.id + ') should sit under its building ' + b.id);
        } else if (sameTier && unitAbove(a) && !affu.some(function (u) { return u.col === a.col && u.row < a.row; })) {
          probs.push('rule r6-building-research: "' + nm(a) + '" (' + a.id + ') sits directly under a unit in col ' + a.col + ' instead of directly under its building ' + b.id);
        }
      }
    });

    // r7 strict checks (Sasbe):
    // (1) r7-loose-node: every non-root node (any node that has >= 1 incoming non-affects requirement edge)
    //     must have a visible incoming edge, a visible incoming edge to a group frame containing it, or
    //     an unambiguous adjacent implied parent (never a hidden long cross-tier jump).
    // (ic, visE computed above)
    var visIn = {}, visGrpIn = {};
    visE.forEach(function (e) {
      if (e.kind === 'affects') return;
      visIn[e.to] = 1;
      var g = ic.groupsById[e.to];
      if (g) (g.members || []).forEach(function (m) { visGrpIn[m] = 1; });
    });
    nodes.forEach(function (n) {
      if (isLegend(n)) return;
      var reqIn = edges.filter(function (e) {
        if (e.kind === 'affects') return false;
        if (e.to === n.id) return true;
        var g = ic.groupsById[e.to];
        return !!(g && (g.members || []).indexOf(n.id) >= 0);
      });
      if (!reqIn.length) return; // true root node
      if (visIn[n.id] || visGrpIn[n.id]) return;
      // Otherwise check whether at least one incoming edge has an unambiguous adjacent implied parent
      var okImp = reqIn.some(function (e) {
        var r = impliedReason(doc, e, ic.byId, ic.groupsById, ic.TI);
        return r === 'under-unit' || r === 'under-research' || r === 'under-producer' || r === 'beside' || r === 'tier' || r === 'tier-row' || r === 'chip' || r === 'group';
      });
      if (!okImp) probs.push('rule r7-loose-node: "' + nm(n) + '" (' + n.id + ') has no visible edge or unambiguous adjacent parent');
    });
    // (2) r7-unbundled-edges: bundling must remain enabled when multiple edges share (from, kind, orGroup)
    if (doc.bundleEdges === false) {
      var bCnt = {};
      visE.forEach(function (e) { var k = e.from + '|' + (e.kind || 'unlocks') + '|' + (e.orGroup || ''); bCnt[k] = (bCnt[k] || 0) + 1; });
      if (Object.keys(bCnt).some(function (k) { return bCnt[k] >= 2; })) {
        probs.push('rule r7-unbundled-edges: doc.bundleEdges is false while multiple edges share the same source and kind');
      }
    }
    // r8 strict visual-clarity checks (Sasbe):
    // (1) r8-long-edge: any VISIBLE non-vertical (dc > 0) edge spanning > 3 columns or > 3 rows is flagged,
    //     because long diagonal/cross-tree lines turn the diagram into an unreadable tangle.
    //     Use tier-row placement, adjacent buildings, group frames, or n.badge chips instead.
    var totalLen = 0, visCount = 0;
    visE.forEach(function (e, i) {
      if (e.kind === 'affects') return;
      var a = byId[e.from], b = byId[e.to] || ic.groupsById[e.to];
      if (!a || !b) return;
      var bcol = b.col, brow = b.row;
      if (b.members && b.members.length) {
        var ms = b.members.map(function (m) { return byId[m]; }).filter(Boolean);
        if (!ms.length) return;
        bcol = ms.reduce(function (s, m) { return s + (m.col || 0); }, 0) / ms.length;
        brow = ms.reduce(function (s, m) { return s + (m.row || 0); }, 0) / ms.length;
      }
      var dc = Math.abs((a.col || 0) - bcol), dr = Math.abs((a.row || 0) - brow);
      totalLen += dc + dr; visCount++;
      var cleanTrainsRow = (e.kind === 'trains' && a.type === 'building' && b.type === 'unit' && dr <= 1 && !nodes.some(function (x) { return x.type === 'building' && x !== a && x.row === a.row && x.col > Math.min(a.col, bcol) && x.col < Math.max(a.col, bcol); }));
      if (!cleanTrainsRow && dc > 0 && (dc > 3 || dr > 3)) {
        probs.push('rule r8-long-edge: ' + nm(a) + ' -> ' + (b.name ? nm(b) : b.id) + ' spans ' + Math.round(dc * 10) / 10 + ' cols / ' + Math.round(dr * 10) / 10 + ' rows; place adjacent, use tier-row, group frame, or n.badge chip');
      }
    });
    // (2) r8-edge-budget: flag trees whose visible non-affects line tangle exceeds clarity budget
    // #128: explicit producer -> trained unit/hero and research -> upgrade lines never count against the budget,
    // so the budget can never be met by removing them. Budget edges = visible non-affects edges minus those lines.
    var budgetE = visE.filter(function (e) {
      var k = e.kind || 'unlocks';
      if (k !== 'trains' && k !== 'researches' && k !== 'morphs') return true;
      var ba = byId[e.from], bb = byId[e.to] || ic.groupsById[e.to];
      if (!ba || !bb) return true;
      if (k === 'trains' && ba.type === 'building') return false;
      if (k === 'researches' && (bb.type === 'ability' || ba.type === 'ability')) return false;
      if (k === 'morphs' && ba.type === 'unit' && bb.type === 'unit') return false;
      return true;
    });
    var bCount = 0, bLen = 0;
    budgetE.forEach(function (e) {
      if (e.kind === 'affects') return;
      var a = byId[e.from], b = byId[e.to] || ic.groupsById[e.to];
      if (!a || !b) return;
      var bcol = b.col, brow = b.row;
      if (b.members && b.members.length) {
        var ms = b.members.map(function (m) { return byId[m]; }).filter(Boolean);
        if (!ms.length) return;
        bcol = ms.reduce(function (s, m) { return s + (m.col || 0); }, 0) / ms.length;
        brow = ms.reduce(function (s, m) { return s + (m.row || 0); }, 0) / ms.length;
      }
      bLen += Math.abs((a.col || 0) - bcol) + Math.abs((a.row || 0) - brow); bCount++;
    });
    var avgLen = bCount ? bLen / bCount : 0;
    var nodeCnt = nodes.filter(function (n) { return !isLegend(n); }).length;
    if (bCount > 0 && (avgLen > 2.6 || bLen > Math.max(28, nodeCnt * 1.9))) {
      probs.push('rule r8-edge-budget: budget edges=' + bCount + ' (visible non-affects edges=' + visCount + ', explicit producer/research lines excluded), total Manhattan len=' + Math.round(bLen) + ', avg=' + avgLen.toFixed(2) + ' (limit: avg<=2.6, total<=' + Math.round(Math.max(24, nodeCnt * 1.8)) + ')');
    }
    // r8-addon-badge-node (Sasbe 13:24): any badge representing a building/add-on (techlab, reactor)
    // must correspond to THAT building appearing ONCE as a real node carrying the same badgeSymbol.
    [
      { sym: 'techlab', re: /tech lab/i, label: 'Tech Lab' },
      { sym: 'reactor', re: /\breactor\b/i, label: 'Reactor' }
    ].forEach(function (ad) {
      var used = nodes.some(function (n) { return (n.upgradeBadges || []).indexOf(ad.sym) >= 0; });
      if (!used) return;
      var found = nodes.filter(function (n) { return n.type === 'building' && (n.badgeSymbol === ad.sym || ad.re.test(nm(n))); });
      if (found.length === 0) probs.push('rule r8-addon-badge-node: badge "' + ad.sym + '" is used, but the ' + ad.label + ' building node is missing');
      else if (found.length > 1) probs.push('rule r8-addon-badge-node: ' + ad.label + ' appears ' + found.length + ' times (' + found.map(function (n) { return n.id; }).join(', ') + '); show it once with badgeSymbol "' + ad.sym + '"');
      else {
        var adNode = found[0];
        var adEdges = edges.filter(function (e) { return e.from === adNode.id || e.to === adNode.id; });
        if (adEdges.length) probs.push('rule r8-addon-badge-node: separated add-on node "' + nm(adNode) + '" (' + adNode.id + ') should have NO connection lines; the badge carries the link');
      }
    });
    // r8-same-req-same-tier (Sasbe 13:28): buildings with the exact same prerequisite building set
    // (unlocks + morphs) must sit in the same tier band. Half tiers use decimal format "Tier 1.5", "Tier 2.5".
    if (TIr.starts.length > 1) {
      var reqGroups = {};
      nodes.forEach(function (n) {
        if (n.type !== 'building' || n.badgeSymbol || isLegend(n)) return;
        var reqs = [];
        edges.forEach(function (e) {
          if (e.to !== n.id || (e.kind !== 'unlocks' && e.kind !== 'morphs')) return;
          var src = byId[e.from];
          if (src && src.type === 'building' && !src.badgeSymbol) {
            var rk = e.from + '(' + e.kind[0] + ')';
            if (reqs.indexOf(rk) < 0) reqs.push(rk);
          }
        });
        if (!reqs.length) return;
        reqs.sort();
        var key = reqs.join('+');
        (reqGroups[key] = reqGroups[key] || []).push({ n: n, t: tierOf(TIr, n.row) });
      });
      Object.keys(reqGroups).forEach(function (k) {
        var arr = reqGroups[k];
        var tiers = {};
        arr.forEach(function (x) { tiers[x.t] = 1; });
        if (Object.keys(tiers).length > 1) {
          var lvlName = function (t) { return (tl && tl.levels && tl.levels[t]) ? tl.levels[t].name : ('tier ' + (t + 1)); };
          probs.push('rule r8-same-req-same-tier: buildings sharing requirement [' + k + '] sit in different tiers: ' + arr.map(function (x) { return nm(x.n) + ' (' + lvlName(x.t) + ')'; }).join(', '));
        }
      });
    }
    // #128 hero placement: every hero of a classic race is trained at the Tier 1 altar and sits at that altar
    // (stacked under it, or side by side in the row directly under it), with a drawn trains line from the altar.
    // Tier 2 / Tier 3 unlock additional hero SLOTS; they do not assign specific heroes to later tiers.
    (function () {
      var heroes = nodes.filter(function (n) { return n.hero === true && !isLegend(n); });
      if (!heroes.length) return;
      var TIh = tierInfo(doc);
      var altars = nodes.filter(function (n) { return n.type === 'building' && (/altar/i.test(String(n.tag || '')) || /\baltar\b/i.test(String(n.name || ''))); });
      var t1Altars = altars.filter(function (n) { return !TIh.starts.length || tierOf(TIh, n.row) === 0; });
      if (!altars.length) { probs.push('rule hero-altar-tier1: the tree has heroes but no altar node'); return; }
      if (!t1Altars.length) probs.push('rule hero-altar-tier1: altar "' + nm(altars[0]) + '" is not in Tier 1');
      var altarIds = {}; t1Altars.forEach(function (a) { altarIds[a.id] = a; });
      var drawn = {};
      visE.forEach(function (e) {
        drawn[e.from + '>' + e.to] = 1;
        var g = ic.groupsById[e.to];
        if (g) (g.members || []).forEach(function (m) { drawn[e.from + '>' + m] = 1; });
      });
      heroes.forEach(function (h) {
        if (TIh.starts.length && tierOf(TIh, h.row) > 0) {
          var ti = tierOf(TIh, h.row);
          var tn = (tl && tl.levels && tl.levels[ti]) ? tl.levels[ti].name : ('tier ' + (ti + 1));
          probs.push('rule hero-altar-tier1: hero "' + nm(h) + '" (' + h.id + ') sits in ' + tn + '; all heroes belong at the Tier 1 altar (later tiers only add hero slots)');
        }
        var src = edges.filter(function (e) { return e.to === h.id && altarIds[e.from] && (e.kind || 'unlocks') !== 'affects'; });
        if (!src.length) { probs.push('rule hero-altar-tier1: hero "' + nm(h) + '" (' + h.id + ') has no trains line from the Tier 1 altar'); return; }
        var a = altarIds[src[0].from];
        if (!drawn[a.id + '>' + h.id]) probs.push('rule hero-altar-tier1: the line ' + nm(a) + ' -> ' + nm(h) + ' is not drawn');
        var stacked = h.col === a.col && h.row > a.row;
        var beside = h.row === a.row + 1 && h.col > a.col;
        if (!stacked && !beside) probs.push('rule hero-altar-tier1: hero "' + nm(h) + '" (' + h.id + ') is not placed at its altar "' + nm(a) + '" (stack heroes under the altar or place them side by side in the row directly under it)');
      });
    })();
    return probs;
  }

  function setAssets(a) { if (a && a.frames) Object.assign(ASSETS.frames, a.frames); if (a && a.fonts) Object.assign(ASSETS.fonts, a.fonts); }

  return {
    VERSION: VERSION, TITLE_ICONS: TITLE_ICON_LIST.map(function (o) { return { id: o.id, label: o.label, group: o.group }; }), PRESETS: PRESETS, SHAPES: SHAPES, EDGE_KINDS: EDGE_KINDS, NODE_TYPES: NODE_TYPES, BADGE_SYMBOLS: BADGE_SYMBOLS, BUILTIN_FRAMES: BUILTIN_FRAMES, RESOURCE_COLORS: RESOURCE_COLORS,
    normalize: normalize, migrate: migrate, defaultLinkKind: defaultLinkKind, linkEndKind: linkEndKind, addConnection: addConnection, validate: validate, groupBoundsFromMembers: groupBoundsFromMembers, groupPad: groupPad, render: render, prepare: prepare, checkLayout: checkLayout, checkRules: checkRules, computeLayout: computeLayout,
    themeOf: themeOf, setAssets: setAssets, setAssetBase: setAssetBase, ASSETS: ASSETS, util: { clone: clone, merge: merge, uid: uid, esc: esc, round2: round2 }
  };
});

/* Tech-Tree Maker - interactive editor, viewer, web component and iframe bridge. MIT License. */
(function (root) {
  'use strict';
  var TTM = root.TechTreeMaker;
  var U = TTM.util;
  var NEW_DOC = {
    format: 'tech-tree-maker', version: 1,
    title: { text: 'New Tech Tree', subtitle: 'Click any element to edit it' },
    theme: { preset: 'medieval' },
    grid: { colWidth: 250, rowHeight: 120, gapX: 64, gapY: 56, snap: true },
    techLevels: { show: true, width: 170, levels: [{ id: 'L1', name: 'Tier 1', rowSpan: 2 }, { id: 'L2', name: 'Tier 2', rowSpan: 2 }, { id: 'L3', name: 'Tier 3', rowSpan: 1 }] },
    nodes: [
      { id: 'hall', type: 'building', name: 'Town Hall', col: 0, row: 0, cost: { gold: 385, lumber: 185 } },
      { id: 'worker', type: 'unit', name: 'Worker', col: 1, row: 0, cost: { gold: 75, food: 1 } },
      { id: 'upgrade', type: 'ability', name: 'Better Tools', col: 0, row: 1, levels: 2 }
    ],
    edges: [{ from: 'hall', to: 'worker', kind: 'trains' }, { from: 'hall', to: 'upgrade', kind: 'researches' }],
    boxes: []
  };

  function h(tag, attrs, kids) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'class') el.className = attrs[k];
      else if (k === 'text') el.textContent = attrs[k];
      else if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== undefined && attrs[k] !== null && attrs[k] !== false) el.setAttribute(k, attrs[k] === true ? '' : attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c != null) el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return el;
  }
  function readFile(file, asText) {
    return new Promise(function (res, rej) {
      var fr = new FileReader();
      fr.onload = function () { res(fr.result); }; fr.onerror = rej;
      if (asText) fr.readAsText(file); else fr.readAsDataURL(file);
    });
  }
  function download(name, data, type) {
    if (root.ttmDesktop && root.ttmDesktop.saveFile) return root.ttmDesktop.saveFile(name, data, type);
    var blob = data instanceof Blob ? data : new Blob([data], { type: type });
    var a = h('a', { href: URL.createObjectURL(blob), download: name });
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  function slug(s) { return String(s || 'tech-tree').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'tech-tree'; }

  // ================================================================== Editor
  function Editor(el, opts) {
    opts = opts || {};
    this.el = el; this.opts = opts;
    this.mode = opts.mode === 'view' ? 'view' : 'edit';
    this.doc = TTM.normalize(opts.data || U.clone(NEW_DOC));
    this.zoom = opts.zoom || 1; this.sel = null; this.undo = []; this.redo = []; this.listeners = {};
    this.selEdge = null; this.linkKind = 'auto'; this.multi = []; this.connectMode = false; this.connectFrom = null; this.showGrid = false;
    this.build();
    this.refresh(true);
  }
  Editor.prototype.on = function (ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); return this; };
  Editor.prototype.emit = function (ev, d) { (this.listeners[ev] || []).forEach(function (f) { try { f(d); } catch (e) { console.error(e); } }); };
  Editor.prototype.getData = function () { return U.clone(this.doc); };
  Editor.prototype.setData = function (d, keepHistory) {
    if (!keepHistory) { this.undo = []; this.redo = []; }
    this.doc = TTM.normalize(d); this.sel = null; this.selEdge = null; this.multi = []; this.syncToolbar(); return this.refresh(true);
  };
  Editor.prototype.setMode = function (m) { this.mode = m === 'view' ? 'view' : 'edit'; this.build(); this.refresh(true); };
  Editor.prototype.commit = function (mut, silent) {
    this.undo.push(JSON.stringify(this.doc)); if (this.undo.length > 200) this.undo.shift(); this.redo = [];
    mut.call(this, this.doc);
    this.doc = TTM.normalize(this.doc);
    this.refresh(true);
    if (!silent) this.emit('change', this.getData());
  };
  Editor.prototype.doUndo = function () { if (!this.undo.length) return; this.redo.push(JSON.stringify(this.doc)); this.doc = JSON.parse(this.undo.pop()); this.syncToolbar(); this.refresh(true); this.emit('change', this.getData()); };
  Editor.prototype.doRedo = function () { if (!this.redo.length) return; this.undo.push(JSON.stringify(this.doc)); this.doc = JSON.parse(this.redo.pop()); this.syncToolbar(); this.refresh(true); this.emit('change', this.getData()); };

  Editor.prototype.build = function () {
    var self = this;
    this.el.innerHTML = '';
    this.el.classList.add('ttm-root');
    this.el.classList.toggle('ttm-view', this.mode === 'view');
    this.el.classList.toggle('ttm-edit', this.mode === 'edit');
    if (this.mode === 'edit' && this.opts.toolbar !== false) this.el.appendChild(this.buildToolbar());
    this.viewport = h('div', { class: 'ttm-viewport' });
    this.stage = h('div', { class: 'ttm-stage' });
    this.viewport.appendChild(this.stage);
    this.el.appendChild(this.viewport);
    if (this.mode === 'edit') {
      this.status = h('div', { class: 'ttm-status' });
      this.el.appendChild(this.status);
    }
    this.modalHost = h('div', { class: 'ttm-modal-host' });
    this.el.appendChild(this.modalHost);
    this.stage.addEventListener('pointerdown', function (e) { self.onPointerDown(e); });
    this.viewport.addEventListener('wheel', function (e) {
      if (!e.ctrlKey) return; e.preventDefault(); self.setZoom(self.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1));
    }, { passive: false });
    if (!this._keys) {
      this._keys = function (e) { self.onKey(e); };
      document.addEventListener('keydown', this._keys);
    }
  };
  Editor.prototype.destroy = function () { document.removeEventListener('keydown', this._keys); this.el.innerHTML = ''; };

  Editor.prototype.buildToolbar = function () {
    var self = this;
    function btn(label, title, fn, cls) { return h('button', { type: 'button', class: 'ttm-btn ' + (cls || ''), title: title, onclick: fn, 'data-action': slug(label) }, [label]); }
    function group(label, kids) { return h('div', { class: 'ttm-group' }, [h('span', { class: 'ttm-group-label', text: label })].concat(kids)); }
    var fileIn = h('input', { type: 'file', accept: '.json,application/json', class: 'ttm-hidden', 'data-input': 'open', onchange: function (e) {
      var f = e.target.files[0]; if (!f) return;
      readFile(f, true).then(function (t) {
        try { var d = JSON.parse(t); var v = TTM.validate(d); if (!v.ok) self.toast('Opened with problems: ' + v.errors.slice(0, 3).join('; '), true); self.setData(d); self.emit('change', self.getData()); }
        catch (err) { self.toast('Not a valid JSON file: ' + err.message, true); }
      }); e.target.value = '';
    } });
    var frameIn = h('input', { type: 'file', accept: 'image/png', class: 'ttm-hidden', 'data-input': 'frame', onchange: function (e) {
      var f = e.target.files[0]; if (!f) return;
      readFile(f).then(function (url) { self.frameImportDialog(url, f.name); }); e.target.value = '';
    } });
    this.presetSel = h('select', { class: 'ttm-select', 'data-control': 'preset', title: 'Style preset', onchange: function (e) {
      var v = e.target.value; self.commit(function (d) { d.theme.preset = v; d.theme.frame = ''; });
    } }, Object.keys(TTM.PRESETS).map(function (k) { return h('option', { value: k, text: TTM.PRESETS[k].label }); }));
    this.frameSel = h('select', { class: 'ttm-select', 'data-control': 'frame', title: 'Box frame (PNG border)', onchange: function (e) {
      var v = e.target.value; self.commit(function (d) { d.theme.frame = v; });
    } });
    this.kindSel = h('select', { class: 'ttm-select', 'data-control': 'link-kind', title: 'Kind of new connections: Automatic picks the most logical kind from the two ends (building → unit: trains, building → building: unlocks, unit → unit: morphs into, building → ability: researches, unit → ability: casts, otherwise other). You can change it afterwards.', onchange: function (e) { self.linkKind = e.target.value; } },
      [h('option', { value: 'auto', text: 'Automatic (by type)' })].concat(Object.keys(TTM.EDGE_KINDS).map(function (k) { return h('option', { value: k, text: TTM.EDGE_KINDS[k].label }); })));
    this.kindSel.value = 'auto';
    this.connectBtn = btn('Connect', 'Connect mode: click a source node, then a target node (or drag from the round handle on a node)', function () {
      self.connectMode = !self.connectMode; self.connectFrom = null; self.connectBtn.classList.toggle('ttm-on', self.connectMode); self.refresh();
    });
    this.levelsBtn = btn('Tech levels', 'Show or hide the tech-level column on the left', function () { self.commit(function (d) { d.techLevels.show = !d.techLevels.show; }); });
    this.snapBtn = btn('Snap', 'Snap dragged items to the grid (hold Alt while dragging to place freely)', function () { self.commit(function (d) { d.grid.snap = !d.grid.snap; }); });
    this.gridBtn = btn('Grid', 'Show grid cells', function () { self.showGrid = !self.showGrid; self.gridBtn.classList.toggle('ttm-on', self.showGrid); self.refresh(); });
    this.zoomLbl = h('span', { class: 'ttm-zoom', text: '100%' });
    var bar = h('div', { class: 'ttm-toolbar' }, [
      group('File', [btn('New', 'Start a new tech tree', function () { if (confirm('Discard the current tree and start a new one?')) { self.setData(U.clone(NEW_DOC)); self.emit('change', self.getData()); } }),
        btn('Open', 'Open a tech-tree JSON file', function () { fileIn.click(); }), btn('Save', 'Save as JSON', function () { self.saveJSON(); }), fileIn]),
      group('Export', [btn('PDF', 'Export PDF (page grows with the tree)', function () { self.exportPDF(); }), btn('PNG', 'Export PNG (2x)', function () { self.exportPNG(); }), btn('SVG', 'Export SVG', function () { self.exportSVG(); })]),
      group('Edit', [btn('Undo', 'Undo (Ctrl+Z)', function () { self.doUndo(); }), btn('Redo', 'Redo (Ctrl+Y)', function () { self.doRedo(); })]),
      group('Add', [btn('+ Building', 'Add a building', function () { self.addNode('building'); }), btn('+ Unit', 'Add a unit', function () { self.addNode('unit'); }),
        btn('+ Ability', 'Add an ability, upgrade or research', function () { self.addNode('ability'); }), btn('+ Box', 'Add an extra text box', function () { self.addBox('text'); }),
        btn('+ Keywords', 'Add a keyword box (e.g. roles)', function () { self.addBox('keywords'); }), btn('+ Legend', 'Add an automatic legend', function () { self.addBox('legend'); }),
        btn('+ Level', 'Add a tech level', function () { self.addLevel(); }),
        btn('+ Group frame', 'Draw a group frame (rectangle) around the selected techs. Shift+click selects several techs.', function () { self.addGroup(); })]),
      group('Link', [this.kindSel, this.connectBtn]),
      group('Style', [this.presetSel, this.frameSel, btn('Import frame', 'Import a PNG frame: transparent centre, only the border is designed', function () { frameIn.click(); }), frameIn,
        btn('Title', 'Edit the title banner', function () { self.openPopup('title'); }),
        btn('Designs', 'Design selection: preview all style presets (with their design emblem) and pick one', function () { self.designPicker(); })],),
      group('View', [this.levelsBtn, this.snapBtn, this.gridBtn, btn('−', 'Zoom out', function () { self.setZoom(self.zoom / 1.2); }), this.zoomLbl,
        btn('+', 'Zoom in', function () { self.setZoom(self.zoom * 1.2); }), btn('Fit', 'Fit to window', function () { self.fit(); })])
    ]);
    this.toolbar = bar;
    this.syncToolbar();
    return bar;
  };
  Editor.prototype.syncToolbar = function () {
    if (!this.toolbar) return;
    var d = this.doc;
    this.presetSel.value = TTM.PRESETS[d.theme.preset] ? d.theme.preset : 'medieval';
    var opts = [h('option', { value: '', text: 'Frame: preset' })];
    Object.keys(TTM.BUILTIN_FRAMES).forEach(function (k) { opts.push(h('option', { value: k, text: 'Frame: ' + k })); });
    Object.keys(d.frames || {}).forEach(function (k) { if (!TTM.BUILTIN_FRAMES[k]) opts.push(h('option', { value: k, text: 'Frame: ' + k + ' (imported)' })); });
    this.frameSel.innerHTML = ''; opts.forEach(function (o) { this.frameSel.appendChild(o); }, this);
    this.frameSel.value = d.theme.frame || '';
    this.levelsBtn.classList.toggle('ttm-on', !!d.techLevels.show);
    this.snapBtn.classList.toggle('ttm-on', !!d.grid.snap);
  };

  Editor.prototype.refresh = function (prepare) {
    var self = this;
    var go = function () {
      var res = TTM.render(self.doc, { editor: self.mode === 'edit', selected: self.sel, selectedNodes: self.multi, selectedEdge: self.selEdge, showGrid: self.showGrid });
      self.last = res;
      self.stage.innerHTML = res.svg;
      self.svg = self.stage.firstChild;
      self.applyZoom();
      (self.multi || []).forEach(function (mid) {
        var gn = self.svg.querySelector('[data-kind="node"][data-id="' + CSS.escape(mid) + '"]'); if (gn) gn.classList.add('ttm-multi');
      });
      if (self.connectMode && self.connectFrom) {
        var g = self.svg.querySelector('[data-kind="node"][data-id="' + CSS.escape(self.connectFrom) + '"]'); if (g) g.classList.add('ttm-connect-src');
      }
      if (self.status) {
        var probs = res.warnings.concat(TTM.checkLayout(res));
        self.status.textContent = self.doc.nodes.length + ' nodes · ' + self.doc.edges.length + ' connections · canvas ' + res.width + ' × ' + res.height + ' px' +
          (probs.length ? ' · ⚠ ' + probs.length + ' layout hint(s): ' + probs.slice(0, 2).join(' | ') : ' · layout OK') +
          (self.connectMode ? (self.connectFrom ? ' · Connect: now click the TARGET node or group frame' : ' · Connect: click the SOURCE node or group frame') : '') +
          (self.multi && self.multi.length ? ' · ' + self.multi.length + ' tech(s) selected (add a group frame from the toolbar)' : '');
        self.status.classList.toggle('ttm-warn', probs.length > 0);
      }
      self.syncToolbar();
      self.emit('render', res);
      return res;
    };
    if (prepare) { this._ready = TTM.prepare(TTM.normalize(this.doc)).then(go); return this._ready; }
    return Promise.resolve(go());
  };
  Editor.prototype.whenReady = function () { return this._ready || Promise.resolve(); };
  Editor.prototype.applyZoom = function () {
    if (!this.svg || !this.last) return;
    this.svg.setAttribute('width', Math.round(this.last.width * this.zoom));
    this.svg.setAttribute('height', Math.round(this.last.height * this.zoom));
    if (this.zoomLbl) this.zoomLbl.textContent = Math.round(this.zoom * 100) + '%';
  };
  Editor.prototype.setZoom = function (z) { this.zoom = Math.max(0.15, Math.min(4, z)); this.applyZoom(); };
  Editor.prototype.fit = function () {
    if (!this.last) return;
    var vw = this.viewport.clientWidth - 24, vh = this.viewport.clientHeight - 24;
    this.setZoom(Math.min(vw / this.last.width, vh / this.last.height, 1.5));
  };

  // ---------------------------------------------------------------- pointer interaction
  Editor.prototype.svgPoint = function (e) {
    var r = this.svg.getBoundingClientRect();
    return { x: (e.clientX - r.left) / this.zoom, y: (e.clientY - r.top) / this.zoom };
  };
  Editor.prototype.hitNodeAt = function (p) {
    var L = this.last.layout, found = null;
    Object.keys(L.nodes).forEach(function (id) { var r = L.nodes[id]; if (p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h) found = id; });
    return found;
  };
  Editor.prototype.hitEndAt = function (p) {
    var n = this.hitNodeAt(p); if (n) return n;
    var L = this.last.layout, found = null, band = 10;
    Object.keys(L.groups || {}).forEach(function (id) {
      var r = L.groups[id];
      var inside = p.x >= r.x - band && p.x <= r.x + r.w + band && p.y >= r.y - band && p.y <= r.y + r.h + band;
      var deep = p.x > r.x + band && p.x < r.x + r.w - band && p.y > r.y + band && p.y < r.y + r.h - band;
      if (inside && !deep) found = id;
    });
    return found;
  };
  Editor.prototype.groupOf = function (id) { return (this.doc.groups || []).filter(function (g) { return g.id === id; })[0]; };
  Editor.prototype.startGroupDrag = function (e, id) {
    var self = this, g = this.groupOf(id); if (!g) return;
    if (this.connectMode) return this.connectClick(id);
    var start = this.svgPoint(e), c0 = g.col, r0 = g.row, moved = false, grid = this.doc.grid, pending = false;
    var snapshot = JSON.stringify(this.doc);
    var move = function (ev) {
      var p = self.svgPoint(ev), dx = p.x - start.x, dy = p.y - start.y;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
      moved = true;
      var nc = c0 + dx / (grid.colWidth + grid.gapX), nr = r0 + dy / (grid.rowHeight + grid.gapY);
      if (grid.snap && !ev.altKey) { nc = Math.round(nc * 4) / 4; nr = Math.round(nr * 4) / 4; }
      g.col = U.round2(nc); g.row = U.round2(nr);
      if (!pending) { pending = true; requestAnimationFrame(function () { pending = false; self.sel = id; self.refresh(); }); }
    };
    var up = function () {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
      if (!moved) { self.multi = []; self.sel = id; self.refresh(); self.openPopup('group', id); return; }
      self.undo.push(snapshot); self.redo = []; self.sel = id;
      self.refresh(); self.emit('change', self.getData());
    };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  };
  Editor.prototype.startGroupResize = function (e, id, dir) {
    var self = this, g = this.groupOf(id); if (!g) return;
    e.stopPropagation();
    var start = this.svgPoint(e), c0 = g.col, r0 = g.row, w0 = g.w, h0 = g.h, grid = this.doc.grid, pending = false, moved = false;
    var snapshot = JSON.stringify(this.doc);
    var move = function (ev) {
      var p = self.svgPoint(ev), dx = (p.x - start.x) / (grid.colWidth + grid.gapX), dy = (p.y - start.y) / (grid.rowHeight + grid.gapY);
      if (Math.abs(p.x - start.x) + Math.abs(p.y - start.y) >= 2) moved = true;
      var snap = grid.snap && !ev.altKey, q = function (v) { return snap ? Math.round(v * 4) / 4 : v; };
      var c = c0, r = r0, w = w0, h = h0, minW = 0.2, minH = 0.2;
      if (dir.indexOf('e') >= 0) w = Math.max(minW, q(w0 + dx));
      if (dir.indexOf('s') >= 0) h = Math.max(minH, q(h0 + dy));
      if (dir.indexOf('w') >= 0) { var nc = q(c0 + dx); nc = Math.min(nc, c0 + w0 - minW); c = nc; w = c0 + w0 - nc; }
      if (dir.indexOf('n') >= 0) { var nr = q(r0 + dy); nr = Math.min(nr, r0 + h0 - minH); r = nr; h = r0 + h0 - nr; }
      g.col = U.round2(c); g.row = U.round2(r); g.w = U.round2(w); g.h = U.round2(h);
      if (!pending) { pending = true; requestAnimationFrame(function () { pending = false; self.refresh(); }); }
    };
    var up = function () {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
      if (moved) { self.undo.push(snapshot); self.redo = []; }
      self.refresh(); if (moved) self.emit('change', self.getData());
    };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  };
  Editor.prototype.addGroup = function () {
    var ids = this.multi.length ? this.multi.slice() : (this.sel && this.doc.nodes.some(function (n) { return n.id === this.sel; }, this) ? [this.sel] : []);
    if (!ids.length) { this.toast('Select techs first (Shift+click to select several), then add a group frame', true); return; }
    var gid = U.uid('group', this.allIds()), d = this.doc;
    var b = TTM.groupBoundsFromMembers(d, { members: ids });
    this.commit(function (dd) { dd.groups = dd.groups || []; dd.groups.push({ id: gid, label: '', members: ids, col: b.col, row: b.row, w: b.w, h: b.h }); });
    this.multi = []; this.sel = gid; this.refresh();
    this.toast('Group frame added around ' + ids.length + ' tech(s). Drag its border to move, drag a square handle to resize.');
  };
  Editor.prototype.onPointerDown = function (e) {
    if (e.button !== 0) return;
    var t = e.target.closest('[data-kind]');
    if (!t || !this.svg) return;
    var kind = t.getAttribute('data-kind'), id = t.getAttribute('data-id'), self = this;
    if (this.mode === 'view') { if (kind === 'node') this.openPopup('node', id, true); return; }
    e.preventDefault();
    this.selEdge = null;
    if (kind === 'handle') return this.startLinkDrag(e, id);
    if (kind === 'group-resize') return this.startGroupResize(e, id, t.getAttribute('data-dir'));
    if (kind === 'group') return this.startGroupDrag(e, id);
    if (kind === 'node' && e.shiftKey && !this.connectMode) {
      var ix = this.multi.indexOf(id);
      if (ix >= 0) this.multi.splice(ix, 1); else this.multi.push(id);
      this.sel = this.multi.length ? this.multi[this.multi.length - 1] : null;
      this.refresh(); return;
    }
    if (kind === 'node' || kind === 'box') {
      var list = kind === 'node' ? this.doc.nodes : this.doc.boxes;
      var item = list.filter(function (n) { return n.id === id; })[0];
      if (!item) return;
      var start = this.svgPoint(e), c0 = item.col, r0 = item.row, moved = false, g = this.doc.grid, pending = false;
      var snapshot = JSON.stringify(this.doc);
      var move = function (ev) {
        var p = self.svgPoint(ev), dx = p.x - start.x, dy = p.y - start.y;
        if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
        moved = true;
        var nc = Math.max(0, c0 + dx / (g.colWidth + g.gapX)), nr = Math.max(0, r0 + dy / (g.rowHeight + g.gapY));
        if (g.snap && !ev.altKey) { nc = Math.round(nc); nr = Math.round(nr); }
        item.col = U.round2(nc); item.row = U.round2(nr);
        if (!pending) { pending = true; requestAnimationFrame(function () { pending = false; self.sel = id; self.refresh(); }); }
      };
      var up = function () {
        window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
        if (!moved) {
          if (self.connectMode && (kind === 'node')) return self.connectClick(id);
          self.multi = [];
          self.sel = id; self.refresh(); self.openPopup(kind, id); return;
        }
        self.undo.push(snapshot); self.redo = [];
        self.refresh(); self.emit('change', self.getData());
      };
      window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
      return;
    }
    if (kind === 'title') { this.sel = 'title'; this.refresh(); return this.openPopup('title'); }
    if (kind === 'level') { this.sel = 'level:' + id; this.refresh(); return this.openPopup('level', +id); }
    if (kind === 'edge') return this.edgeClick(e, +id);
    if (kind === 'bg') {
      this.sel = null; this.multi = []; if (this.connectMode) this.connectFrom = null; this.refresh();
      if (!e.shiftKey) return;
    }
  };
  Editor.prototype.connectClick = function (id) {
    if (!this.connectFrom) { this.connectFrom = id; this.refresh(); return; }
    if (this.connectFrom !== id) this.addEdge(this.connectFrom, id, this.linkKind);
    this.connectFrom = null; this.refresh();
  };
  Editor.prototype.startLinkDrag = function (e, from) {
    var self = this, p0 = this.svgPoint(e);
    var line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    line.setAttribute('class', 'ttm-temp-link');
    line.setAttribute('x1', p0.x); line.setAttribute('y1', p0.y); line.setAttribute('x2', p0.x); line.setAttribute('y2', p0.y);
    this.svg.appendChild(line);
    var move = function (ev) { var p = self.svgPoint(ev); line.setAttribute('x2', p.x); line.setAttribute('y2', p.y); };
    var up = function (ev) {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
      line.remove();
      var to = self.hitEndAt(self.svgPoint(ev));
      if (to && to !== from) self.addEdge(from, to, self.linkKind);
    };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  };
  Editor.prototype.onKey = function (e) {
    if (!this.el.isConnected) return;
    var tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select') {
      if (e.key === 'Escape') this.closePopup();
      // a selected connection stays deletable while its dialog is open (except while typing in a text field)
      if ((e.key === 'Delete' || e.key === 'Backspace') && tag === 'select' && this.selEdge != null && this.modal && this.modal.querySelector('[data-action="delete"]') && this.modal.querySelector('select[name="from"]')) {
        e.preventDefault(); var di = this.selEdge; this.closePopup(); this.deleteEdge(di);
      }
      return;
    }
    if (e.key === 'Escape') { this.closePopup(); this.connectFrom = null; return; }
    if (this.mode !== 'edit') return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? this.doRedo() : this.doUndo(); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); this.doRedo(); }
    else if ((e.key === 'Delete' || e.key === 'Backspace') && this.selEdge != null && !this.modal) { e.preventDefault(); this.deleteEdge(this.selEdge); }
    else if ((e.key === 'Delete' || e.key === 'Backspace') && this.sel && !this.modal) { e.preventDefault(); this.deleteItem(this.sel); }
  };


  /** index of the selected connection, or null */
  Editor.prototype.edgeSelKey = function (i) { return 'edge:' + i; };
  Editor.prototype.deleteEdge = function (i) {
    if (!(i >= 0 && i < this.doc.edges.length)) { this.selEdge = null; return; }
    this.commit(function (d) { d.edges.splice(i, 1); });
    this.selEdge = null; this.refresh();
  };
  /** all connections whose line lies under (or within a few px of) the pointer, topmost first */
  Editor.prototype.edgesAtPoint = function (e, fallbackId) {
    var ids = [], list = document.elementsFromPoint ? document.elementsFromPoint(e.clientX, e.clientY) : [e.target];
    list.forEach(function (el) {
      var g = el.closest && el.closest('[data-kind="edge"]');
      if (!g) return;
      var i = +g.getAttribute('data-id');
      if (ids.indexOf(i) < 0) ids.push(i);
    });
    if (!ids.length && fallbackId != null) ids.push(fallbackId);
    return ids.filter(function (i) { return i >= 0; });
  };
  Editor.prototype.selectEdge = function (i) {
    this.selEdge = i; this.sel = null; this.multi = [];
    this.refresh();
    this.openPopup('edge', i);
  };
  Editor.prototype.edgeClick = function (e, id) {
    var ids = this.edgesAtPoint(e, id), self = this;
    if (ids.length <= 1) return this.selectEdge(ids.length ? ids[0] : id);
    // several connections share this spot: let the user pick which one
    var d = this.doc;
    var nameOf = function (x) { var n = d.nodes.filter(function (q) { return q.id === x; })[0]; if (n) return n.name || n.id; var g = self.groupOf(x); return g ? 'frame ' + (g.label || g.id) : x; };
    var rows = ids.map(function (i) {
      var ed = d.edges[i]; if (!ed) return null;
      var k = (TTM.EDGE_KINDS[ed.kind] && TTM.EDGE_KINDS[ed.kind].label) || ed.kind;
      return h('button', { type: 'button', class: 'ttm-btn ttm-edge-pick', 'data-edge-index': i, onclick: function () { self.closePopup(); self.selectEdge(i); } },
        [nameOf(ed.from) + ' → ' + nameOf(ed.to) + '  (' + k + (ed.label ? ', ' + ed.label : '') + ')']);
    }).filter(Boolean);
    this.modalShell('Several connections here', [h('p', { class: 'ttm-hint', text: 'Choose the connection you want to edit:' })].concat(rows), [
      h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel'])]);
  };

  // ---------------------------------------------------------------- model operations
  Editor.prototype.allIds = function () { var m = {}; this.doc.nodes.forEach(function (n) { m[n.id] = 1; }); this.doc.boxes.forEach(function (b) { m[b.id] = 1; }); (this.doc.groups || []).forEach(function (g) { m[g.id] = 1; }); return m; };
  Editor.prototype.freeCell = function (w) {
    var occ = {}, d = this.doc;
    d.nodes.concat(d.boxes).forEach(function (n) { for (var c = 0; c < (n.w || 1); c++) for (var r = 0; r < (typeof n.h === 'number' ? n.h : 1); r++) occ[Math.round(n.col + c) + ',' + Math.round(n.row + r)] = 1; });
    for (var r = 0; r < 200; r++) for (var c = 0; c < 12; c++) {
      var ok = true; for (var k = 0; k < (w || 1); k++) if (occ[(c + k) + ',' + r]) ok = false;
      if (ok) return { col: c, row: r };
    }
    return { col: 0, row: 0 };
  };
  Editor.prototype.addNode = function (type) {
    var id = U.uid(type, this.allIds()), cell = this.freeCell(1), self = this;
    var names = { building: 'New Building', unit: 'New Unit', ability: 'New Ability' };
    this.commit(function (d) { d.nodes.push({ id: id, type: type, name: names[type], col: cell.col, row: cell.row }); });
    this.sel = id; this.refresh().then(function () { self.openPopup('node', id); });
  };
  Editor.prototype.addBox = function (kind) {
    var id = U.uid(kind === 'legend' ? 'legend' : 'box', this.allIds()), cell = this.freeCell(2), self = this;
    var b = { id: id, kind: kind, col: cell.col, row: cell.row, w: 2, h: 'auto', title: kind === 'legend' ? 'Legend' : kind === 'keywords' ? 'Role' : 'Notes', text: kind === 'text' ? 'Write anything here.\n- Bullet lines start with "- "' : '' };
    if (kind === 'keywords') b.items = ['Melee', 'Ranged', 'Support'];
    this.commit(function (d) { d.boxes.push(b); });
    this.sel = id; this.refresh().then(function () { if (kind !== 'legend') self.openPopup('box', id); });
  };
  Editor.prototype.addLevel = function (after) {
    var self = this;
    this.commit(function (d) {
      var n = d.techLevels.levels.length + 1, taken = {}; d.techLevels.levels.forEach(function (l) { taken[l.id] = 1; });
      var lv = { id: U.uid('L', taken), name: 'Level ' + n, rowSpan: 1 };
      if (after == null) d.techLevels.levels.push(lv); else d.techLevels.levels.splice(after + 1, 0, lv);
      d.techLevels.show = true;
    });
    var idx = after == null ? this.doc.techLevels.levels.length - 1 : after + 1;
    this.refresh().then(function () { self.openPopup('level', idx); });
  };
  /** kind chosen for a new connection: an explicitly chosen kind, otherwise the automatic default for the two ends */
  Editor.prototype.newLinkKind = function (from, to, kind) {
    if (kind && kind !== 'auto') return kind;
    return TTM.defaultLinkKind(this.doc, from, to);
  };
  Editor.prototype.addEdge = function (from, to, kind) {
    kind = this.newLinkKind(from, to, kind);
    var exists = this.doc.edges.some(function (e) { return e.from === from && e.to === to && e.kind === kind; });
    if (exists) { this.toast('This connection already exists'); return; }
    this.commit(function (d) { d.edges.push({ from: from, to: to, kind: kind }); });
    this.toast('Connected ' + from + ' → ' + to + ' (' + ((TTM.EDGE_KINDS[kind] && TTM.EDGE_KINDS[kind].label) || kind) + ')');
  };
  Editor.prototype.deleteItem = function (id) {
    if (id === 'title' || String(id).indexOf('level:') === 0) return;
    this.commit(function (d) {
      d.nodes = d.nodes.filter(function (n) { return n.id !== id; });
      d.boxes = d.boxes.filter(function (b) { return b.id !== id; });
      (d.groups || []).forEach(function (g) { g.members = (g.members || []).filter(function (m) { return m !== id; }); });
      d.groups = (d.groups || []).filter(function (g) { return g.id !== id; });
      d.edges = d.edges.filter(function (e) { return e.from !== id && e.to !== id; });
      d.nodes.forEach(function (n) { if (Array.isArray(n.upgradeBadges)) n.upgradeBadges = n.upgradeBadges.filter(function (m) { return m !== id; }); });
    });
    this.sel = null; this.multi = []; this.refresh();
  };
  Editor.prototype.renameId = function (oldId, newId) {
    this.doc.edges.forEach(function (e) { if (e.from === oldId) e.from = newId; if (e.to === oldId) e.to = newId; });
    (this.doc.groups || []).forEach(function (g) { g.members = (g.members || []).map(function (m) { return m === oldId ? newId : m; }); });
    this.doc.nodes.forEach(function (n) { if (Array.isArray(n.upgradeBadges)) n.upgradeBadges = n.upgradeBadges.map(function (m) { return m === oldId ? newId : m; }); });
  };

  // ---------------------------------------------------------------- popups
  Editor.prototype.toast = function (msg, bad) {
    var t = h('div', { class: 'ttm-toast' + (bad ? ' ttm-bad' : ''), text: msg });
    this.el.appendChild(t); setTimeout(function () { t.classList.add('ttm-gone'); }, 2600); setTimeout(function () { t.remove(); }, 3200);
  };
  Editor.prototype.closePopup = function () { if (this.modal) { this.modal.remove(); this.modal = null; } };
  Editor.prototype.modalShell = function (title, body, buttons) {
    this.closePopup();
    var self = this;
    var m = h('div', { class: 'ttm-modal-back', onpointerdown: function (e) { if (e.target === m) self.closePopup(); } }, [
      h('div', { class: 'ttm-modal', role: 'dialog', 'aria-label': title }, [
        h('div', { class: 'ttm-modal-head' }, [h('h3', { text: title }), h('button', { type: 'button', class: 'ttm-x', title: 'Close', onclick: function () { self.closePopup(); } }, ['×'])]),
        h('div', { class: 'ttm-modal-body' }, body),
        h('div', { class: 'ttm-modal-foot' }, buttons)
      ])
    ]);
    this.modalHost.appendChild(m); this.modal = m;
    var first = m.querySelector('input,textarea,select'); if (first) setTimeout(function () { first.focus(); }, 30);
    return m;
  };
  function field(label, input, hint) {
    return h('label', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: label }), input, hint ? h('span', { class: 'ttm-hint', text: hint }) : null]);
  }
  function inp(name, value, type, extra) { return h('input', Object.assign({ name: name, type: type || 'text', value: value == null ? '' : value, class: 'ttm-input' }, extra || {})); }
  function area(name, value, rows) { var t = h('textarea', { name: name, rows: rows || 3, class: 'ttm-input' }); t.value = value || ''; return t; }
  function sel(name, value, options) {
    var s = h('select', { name: name, class: 'ttm-input' }, options.map(function (o) { return h('option', { value: o[0], text: o[1] }); }));
    s.value = value == null ? '' : value; return s;
  }
  /** Title icon: choose a built-in icon, import/enter a custom image, or none. */
  Editor.prototype.titleIconField = function (value) {
    var self = this, list = TTM.TITLE_ICONS || [], th = TTM.themeOf(this.doc);
    var builtin = {}; list.forEach(function (o) { builtin[o.id] = 1; });
    var mode0 = !value ? 'none' : (builtin[value] ? 'builtin' : 'custom');
    var mode = sel('titleIconMode', mode0, [['none', 'None'], ['builtin', 'Built-in icon'], ['custom', 'Custom image']]);
    mode.setAttribute('data-control', 'title-icon-mode');
    var groups = [], byGroup = {};
    list.forEach(function (o) { if (!byGroup[o.group]) { byGroup[o.group] = []; groups.push(o.group); } byGroup[o.group].push(o); });
    var iconSel = h('select', { name: 'titleIcon', class: 'ttm-input', 'data-control': 'title-icon' }, groups.map(function (g) {
      return h('optgroup', { label: g }, byGroup[g].map(function (o) { return h('option', { value: o.id, text: o.id + ' - ' + o.label }); }));
    }));
    iconSel.value = mode0 === 'builtin' ? value : (list[0] ? list[0].id : '');
    var img = this.imageField('Custom title icon image', mode0 === 'custom' ? value : '');
    var prev = h('span', { class: 'ttm-titleicon-preview', style: 'display:inline-flex;align-items:center;justify-content:center;width:56px;height:56px;border-radius:8px;border:1px solid #444;background:' + (th.colors.titleFill || '#222') + ';flex:none' });
    function current() { return mode.value === 'builtin' ? iconSel.value : (mode.value === 'custom' ? img.get() : ''); }
    function show() {
      iconSel.style.display = mode.value === 'builtin' ? '' : 'none';
      img.el.style.display = mode.value === 'custom' ? '' : 'none';
      var v = current(); prev.innerHTML = '';
      if (builtin[v]) {
        var svg = TTM.render({ format: 'tech-tree-maker', version: 1, titleIcon: v, title: { text: ' ' }, theme: { preset: self.doc.theme.preset }, nodes: [] }).svg;
        // take the whole title-icon group, including nested <g> elements (e.g. rotated parts of wol-terran, lotv-protoss, coop-swann)
        var st = svg.indexOf('<g class="ttm-title-icon"'), m = null;
        if (st >= 0) {
          var re = /<g\b|<\/g>/g, depth = 0, t; re.lastIndex = st;
          while ((t = re.exec(svg))) { depth += t[0] === '<g' ? 1 : -1; if (depth === 0) { m = [svg.slice(st, t.index + t[0].length)]; break; } }
        }
        if (m) prev.innerHTML = '<svg viewBox="0 0 64 64" width="50" height="50">' + m[0].replace(/transform="translate\([^)]*\) scale\(([^)]*)\)"/, 'transform="scale($1)"') + '</svg>';
      } else if (v) { var im = h('img', { src: v, alt: '', style: 'max-width:50px;max-height:50px' }); prev.appendChild(im); }
    }
    mode.addEventListener('change', show); iconSel.addEventListener('change', show);
    img.el.addEventListener('input', function () { setTimeout(show, 0); }); img.el.addEventListener('change', function () { setTimeout(show, 50); });
    img.el.addEventListener('click', function () { setTimeout(show, 300); });
    var wrapEl = h('div', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: 'Title icon (optional)' }),
      h('div', { class: 'ttm-img-row' }, [prev, h('div', { class: 'ttm-img-ctl' }, [mode, iconSel])]), img.el,
      h('span', { class: 'ttm-hint', text: 'Shown at the left of the title banner. Built-in icons follow the colours of the design.' })]);
    show();
    return { el: wrapEl, get: current };
  };
  Editor.prototype.imageField = function (label, value) {
    var self = this, preview = h('img', { class: 'ttm-img-preview', alt: '' });
    var url = inp('image', value && value.slice(0, 5) === 'data:' ? '' : value, 'text', { placeholder: 'https://… or leave empty' });
    var holder = { value: value || '' };
    function show() { preview.src = holder.value || ''; preview.style.display = holder.value ? '' : 'none'; }
    url.addEventListener('input', function () { holder.value = url.value.trim(); show(); });
    var file = h('input', { type: 'file', accept: 'image/*', class: 'ttm-hidden', 'data-input': 'image', onchange: function (e) {
      var f = e.target.files[0]; if (!f) return;
      readFile(f).then(function (d) { holder.value = d; url.value = ''; show(); });
    } });
    var wrapEl = h('div', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: label }),
      h('div', { class: 'ttm-img-row' }, [preview, h('div', { class: 'ttm-img-ctl' }, [url, h('div', {}, [
        h('button', { type: 'button', class: 'ttm-btn', onclick: function () { file.click(); } }, ['Upload image…']),
        h('button', { type: 'button', class: 'ttm-btn', onclick: function () { holder.value = ''; url.value = ''; show(); } }, ['Clear']), file])])])]);
    show();
    return { el: wrapEl, get: function () { return holder.value; } };
  };
  /** Design selection UI: a gallery of all presets. Only here the per-design banner emblem is shown. */
  Editor.prototype.designPicker = function () {
    var self = this, cur = this.doc.theme.preset;
    var cards = Object.keys(TTM.PRESETS).map(function (k) {
      var d = U.clone(self.doc); d.theme.preset = k; d.theme.frame = '';
      var svg = '';
      try { var res = TTM.render(d, { designPreview: true }); svg = res.svg; } catch (e) { svg = ''; }
      var card = h('button', { type: 'button', class: 'ttm-design-card' + (k === cur ? ' ttm-on' : ''), 'data-design': k, title: TTM.PRESETS[k].label, onclick: function () {
        self.closePopup(); self.commit(function (dd) { dd.theme.preset = k; dd.theme.frame = ''; });
      } }, [h('span', { class: 'ttm-design-thumb' }), h('span', { class: 'ttm-design-name', text: TTM.PRESETS[k].label })]);
      card.firstChild.innerHTML = svg;
      var s = card.firstChild.querySelector('svg');
      if (s) { var vb = (s.getAttribute('viewBox') || '0 0 800 600').split(/\s+/).map(Number); s.setAttribute('viewBox', '0 0 ' + vb[2] + ' ' + Math.min(vb[3], Math.round(vb[2] * 0.42))); s.removeAttribute('width'); s.removeAttribute('height'); }
      return card;
    });
    this.modalShell('Design selection', [h('div', { class: 'ttm-design-grid' }, cards)], [
      h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Close'])]);
  };
  Editor.prototype.frameOptions = function () {
    var o = [['', '(preset default)']];
    Object.keys(TTM.BUILTIN_FRAMES).forEach(function (k) { o.push([k, k]); });
    Object.keys(this.doc.frames || {}).forEach(function (k) { if (!TTM.BUILTIN_FRAMES[k]) o.push([k, k + ' (imported)']); });
    return o;
  };
  function costRows(cost) {
    var wrapEl = h('div', { class: 'ttm-kv' });
    function row(k, v) {
      var r = h('div', { class: 'ttm-kv-row' }, [inp('ck', k, 'text', { placeholder: 'gold', list: 'ttm-res-list' }), inp('cv', v, 'text', { placeholder: '135' }),
        h('button', { type: 'button', class: 'ttm-btn', title: 'Remove', onclick: function () { r.remove(); } }, ['×'])]);
      wrapEl.insertBefore(r, addB);
    }
    var addB = h('button', { type: 'button', class: 'ttm-btn', onclick: function () { row('', ''); } }, ['+ cost / stat value']);
    wrapEl.appendChild(addB);
    wrapEl.appendChild(h('datalist', { id: 'ttm-res-list' }, Object.keys(TTM.RESOURCE_COLORS).map(function (k) { return h('option', { value: k }); })));
    if (cost && typeof cost === 'object') Object.keys(cost).forEach(function (k) { row(k, cost[k]); });
    return { el: wrapEl, get: function () {
      var out = {};
      wrapEl.querySelectorAll('.ttm-kv-row').forEach(function (r) {
        var k = r.children[0].value.trim(), v = r.children[1].value.trim();
        if (k) out[k] = /^-?\d+(\.\d+)?$/.test(v) ? parseFloat(v) : v;
      });
      return out;
    } };
  }

  Editor.prototype.openPopup = function (kind, id, readOnly) {
    var self = this, d = this.doc;
    if (kind === 'group') return this.groupPopup(id);
    if (kind === 'node') {
      var n = d.nodes.filter(function (x) { return x.id === id; })[0]; if (!n) return;
      if (readOnly) return this.infoPopup(n);
      var img = this.imageField('Image (shown inside the ' + ({ building: 'chamfered square', unit: 'round crest', ability: 'hexagon' })[n.type] + ')', n.image);
      var cost = costRows(n.cost && typeof n.cost === 'object' ? n.cost : {});
      var costStr = typeof n.cost === 'string' ? n.cost : '';
      var others = d.nodes.filter(function (x) { return x.id !== n.id; }).map(function (x) { return [x.id, x.name + ' (' + x.id + ')']; })
        .concat((d.groups || []).filter(function (x) { return (x.members || []).indexOf(n.id) < 0; }).map(function (x) { return [x.id, 'frame ' + (x.label || x.id)]; }));
      var kinds = Object.keys(Object.assign({}, TTM.EDGE_KINDS, d.edgeStyles || {})).map(function (k) { return [k, k]; });
      var conns = h('div', { class: 'ttm-conns' });
      var pendingEdges = d.edges.map(function (e, i) { return { i: i, e: U.clone(e), del: false }; }).filter(function (x) { return x.e.from === n.id || x.e.to === n.id; });
      var newEdges = [];
      function drawConns() {
        conns.innerHTML = '';
        pendingEdges.concat(newEdges).forEach(function (pe) {
          if (pe.del) return;
          var out = pe.e.from === n.id, other = out ? pe.e.to : pe.e.from;
          var on = d.nodes.filter(function (x) { return x.id === other; })[0] || (function () { var gg = self.groupOf(other); return gg ? { name: 'frame ' + (gg.label || gg.id) } : null; })();
          var ks = sel('kind', pe.e.kind, kinds); ks.addEventListener('change', function () { pe.e.kind = ks.value; });
          conns.appendChild(h('div', { class: 'ttm-conn' }, [h('span', { text: out ? 'this → ' : '← ' }), h('b', { text: on ? on.name : other }), h('span', { text: out ? '' : ' → this' }), ks,
            h('button', { type: 'button', class: 'ttm-btn', title: 'Remove connection', onclick: function () { pe.del = true; drawConns(); } }, ['×'])]));
        });
        if (!conns.children.length) conns.appendChild(h('span', { class: 'ttm-hint', text: 'No connections yet.' }));
      }
      drawConns();
      var tgt = sel('target', '', [['', '— choose node —']].concat(others)), dir = sel('dir', 'out', [['out', 'this → node'], ['in', 'node → this']]), nk = sel('nkind', self.linkKind, [['auto', 'Automatic (by type)']].concat(kinds));
      nk.value = self.linkKind;
      var nkTouched = false; nk.addEventListener('change', function () { nkTouched = true; });
      function suggestKind() {
        if (nkTouched || self.linkKind !== 'auto' || !tgt.value) return;
        nk.value = dir.value === 'out' ? TTM.defaultLinkKind(d, n.id, tgt.value) : TTM.defaultLinkKind(d, tgt.value, n.id);
      }
      tgt.addEventListener('change', suggestKind); dir.addEventListener('change', suggestKind);
      var addConn = h('div', { class: 'ttm-conn-add' }, [dir, tgt, nk, h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'add-connection', onclick: function () {
        if (!tgt.value) return;
        var e = dir.value === 'out' ? { from: n.id, to: tgt.value } : { from: tgt.value, to: n.id };
        e.kind = self.newLinkKind(e.from, e.to, nk.value);
        newEdges.push({ e: e, del: false, isNew: true }); drawConns();
      } }, ['Add'])]);
      var f = {
        name: inp('name', n.name), id: inp('id', n.id), type: sel('type', n.type, [['building', 'Building'], ['unit', 'Unit'], ['ability', 'Ability / Upgrade / Research']]),
        tag: inp('tag', n.tag, 'text', { placeholder: 'e.g. WORKER, DEFENCE, RESEARCH' }), hero: inp('hero', '', 'checkbox'), levels: inp('levels', n.levels || '', 'number', { min: 0, step: 1 }),
        badge: inp('badge', n.badge, 'text', { placeholder: 'e.g. +3' }), stats: area('stats', (n.stats || []).join('\n'), 3), description: area('description', n.description, 3),
        w: inp('w', n.w, 'number', { min: 0.5, step: 0.5 }), hh: inp('h', n.h, 'number', { min: 0.5, step: 0.5 }), frame: sel('frame', n.frame, this.frameOptions()),
        accent: inp('accent', n.accent, 'text', { placeholder: '#ffaa00 (empty = type colour)' }), costStr: inp('coststr', costStr, 'text', { placeholder: 'free text instead of values (optional)' })
      };
      // ---- upgrade badges: an upgrade (ability) node chooses its badge symbol; any node lists the upgrades it benefits from
      var symSel = sel('badgesymbol', n.badgeSymbol || '', [['', '— none (generic chevron) —']].concat(Object.keys(TTM.BADGE_SYMBOLS).map(function (k) { return [k, TTM.BADGE_SYMBOLS[k].label]; })));
      var symPreview = h('span', { class: 'ttm-badge-preview', style: 'display:inline-flex;width:30px;height:30px;vertical-align:middle;margin-left:8px' });
      function drawSymPreview() {
        var k = symSel.value || 'chevron', d = TTM.BADGE_SYMBOLS[k] || {};
        symPreview.innerHTML = '<svg viewBox="0 0 24 24" width="30" height="30"><circle cx="12" cy="12" r="11.5" fill="#11141b" stroke="#d9c58f" stroke-width="1"/>' +
          '<g transform="translate(3 3) scale(0.75)">' + (d.fill ? '<path d="' + d.fill + '" fill="#f3e6c4"' + (d.hole === true ? ' fill-rule="evenodd"' : '') + '/>' + (d.hole === true ? '<circle cx="12" cy="12" r="3.4" fill="#11141b"/>' : '') + (d.hole === 'eye' ? '<circle cx="12" cy="12" r="3.2" fill="#11141b"/>' : '') : '') +
          (d.stroke ? '<path d="' + d.stroke + '" fill="none" stroke="#f3e6c4" stroke-width="2.2" stroke-linecap="round"/>' : '') + '</g></svg>';
      }
      symSel.addEventListener('change', drawSymPreview); drawSymPreview();
      var symbolField = n.type === 'ability' ? h('div', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: 'Upgrade badge symbol' }), symSel, symPreview,
        h('span', { class: 'ttm-hint', text: 'shown on the nodes that list this upgrade as an upgrade badge' })]) : null;
      var badgeList = (n.upgradeBadges || []).slice();
      var badgeBox = h('div', { class: 'ttm-conns', 'data-list': 'upgrade-badges' });
      var upOpts = this.doc.nodes.filter(function (x) { return x.id !== n.id && x.type === 'ability'; });
      var badgeSel = sel('upgradebadge', '', [['', '— choose upgrade —']].concat(upOpts.map(function (x) { return [x.id, x.name + ' (' + x.id + ')']; })));
      function drawBadges() {
        badgeBox.innerHTML = '';
        if (!badgeList.length) badgeBox.appendChild(h('span', { class: 'ttm-hint', text: 'No upgrade badges.' }));
        badgeList.forEach(function (id, i) {
          var u = self.doc.nodes.filter(function (x) { return x.id === id; })[0];
          badgeBox.appendChild(h('div', { class: 'ttm-conn' }, [h('b', { text: u ? u.name : id }), h('span', { class: 'ttm-hint', text: u ? (u.badgeSymbol || 'chevron') : 'missing' }),
            h('button', { type: 'button', class: 'ttm-btn', title: 'Remove upgrade badge', 'data-action': 'remove-upgrade-badge', onclick: function () { badgeList.splice(i, 1); drawBadges(); } }, ['×'])]));
        });
      }
      drawBadges();
      var badgeField = h('div', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: 'Upgrade badges (small icons of the upgrades this node benefits from)' }), badgeBox,
        h('div', { class: 'ttm-conn-add' }, [badgeSel, h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'add-upgrade-badge', onclick: function () {
          if (badgeSel.value && badgeList.indexOf(badgeSel.value) < 0) badgeList.push(badgeSel.value); drawBadges();
        } }, ['Add'])])]);
      f.hero.checked = !!n.hero;
      this.modalShell('Edit ' + (TTM.NODE_TYPES[n.type] || 'node'), [
        h('div', { class: 'ttm-cols' }, [field('Name', f.name), field('Id', f.id, 'unique key used by connections')]),
        h('div', { class: 'ttm-cols' }, [field('Type (icon shape)', f.type), field('Tag line', f.tag, 'empty = type name')]),
        img.el,
        h('div', { class: 'ttm-cols3' }, [field('Levels', f.levels, 'multi-level upgrade'), field('Badge', f.badge), field('Hero', f.hero)]),
        field('Costs / values', cost.el, 'keys like gold, lumber, food, minerals, gas, supply, time, mana'), field('Cost text', f.costStr),
        field('Stats (one per line)', f.stats), field('Description', f.description),
        h('div', { class: 'ttm-cols3' }, [field('Width (cells)', f.w), field('Height (cells)', f.hh), field('Frame', f.frame)]), field('Accent colour', f.accent),
        symbolField, badgeField,
        h('div', { class: 'ttm-field' }, [h('span', { class: 'ttm-field-label', text: 'Connections' }), conns, addConn])
      ], [
        h('button', { type: 'button', class: 'ttm-btn ttm-danger', 'data-action': 'delete', onclick: function () { self.closePopup(); self.deleteItem(n.id); } }, ['Delete']),
        h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'duplicate', onclick: function () {
          var nid = U.uid(n.id + '_', self.allIds()), cell = self.freeCell(1);
          self.closePopup(); self.commit(function (dd) { var c = U.clone(n); c.id = nid; c.col = cell.col; c.row = cell.row; dd.nodes.push(c); });
        } }, ['Duplicate']),
        h('span', { class: 'ttm-spacer' }),
        h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
          var newId = f.id.value.trim() || n.id;
          if (newId !== n.id && self.allIds()[newId]) { self.toast('Id "' + newId + '" is already used', true); return; }
          var c = cost.get();
          self.closePopup();
          self.commit(function (dd) {
            var t = dd.nodes.filter(function (x) { return x.id === n.id; })[0];
            pendingEdges.forEach(function (pe) { if (pe.del) dd.edges[pe.i] = null; else dd.edges[pe.i].kind = pe.e.kind; });
            dd.edges = dd.edges.filter(Boolean);
            newEdges.forEach(function (ne) { if (!ne.del) dd.edges.push(ne.e); });
            if (newId !== n.id) { self.renameId(n.id, newId); t.id = newId; }
            t.name = f.name.value.trim() || 'Unnamed'; t.type = f.type.value; t.tag = f.tag.value.trim(); t.hero = f.hero.checked;
            t.levels = parseInt(f.levels.value, 10) || 0; t.badge = f.badge.value.trim(); t.image = img.get();
            t.cost = f.costStr.value.trim() ? f.costStr.value.trim() : c;
            t.stats = f.stats.value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean);
            t.description = f.description.value.trim();
            t.w = parseFloat(f.w.value) || 1; t.h = parseFloat(f.hh.value) || 1; t.frame = f.frame.value; t.accent = f.accent.value.trim();
            t.upgradeBadges = badgeList.slice(); if (n.type === 'ability') t.badgeSymbol = symSel.value;
          });
          self.sel = newId; self.refresh();
        } }, ['Apply'])
      ]);
      return;
    }
    if (kind === 'box') {
      var b = d.boxes.filter(function (x) { return x.id === id; })[0]; if (!b) return;
      var g = { title: inp('title', b.title), kind: sel('kind', b.kind, [['text', 'Text'], ['keywords', 'Keywords (chips)'], ['legend', 'Legend (automatic)']]),
        text: area('text', b.text, 5), items: area('items', (b.items || []).join('\n'), 3), w: inp('w', b.w, 'number', { min: 1, step: 0.5 }),
        h: inp('h', b.h === 'auto' ? '' : b.h, 'number', { min: 0.5, step: 0.5, placeholder: 'auto' }), frame: sel('frame', b.frame, this.frameOptions()), accent: inp('accent', b.accent) };
      this.modalShell('Edit box', [field('Title', g.title), field('Kind', g.kind), field('Text', g.text, 'lines starting with "- " become bullets'), field('Keywords (one per line)', g.items),
        h('div', { class: 'ttm-cols3' }, [field('Width (cells)', g.w), field('Height (cells)', g.h, 'empty = auto'), field('Frame', g.frame)]), field('Accent colour', g.accent)], [
        h('button', { type: 'button', class: 'ttm-btn ttm-danger', 'data-action': 'delete', onclick: function () { self.closePopup(); self.deleteItem(b.id); } }, ['Delete']),
        h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
          self.closePopup();
          self.commit(function (dd) {
            var t = dd.boxes.filter(function (x) { return x.id === b.id; })[0];
            t.title = g.title.value; t.kind = g.kind.value; t.text = g.text.value; t.items = g.items.value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean);
            t.w = parseFloat(g.w.value) || 2; t.h = g.h.value ? parseFloat(g.h.value) : 'auto'; t.frame = g.frame.value; t.accent = g.accent.value.trim();
          });
        } }, ['Apply'])]);
      return;
    }
    if (kind === 'title') {
      var t = d.title, em = this.imageField('Emblem image (optional)', t.emblem);
      var tiField = this.titleIconField(d.titleIcon || '');
      var k = { text: inp('text', t.text), subtitle: inp('subtitle', t.subtitle), align: sel('align', t.align, [['left', 'Left'], ['center', 'Centered']]),
        height: inp('height', t.height, 'number', { min: 60, step: 2 }), frame: sel('frame', t.frame, this.frameOptions()) };
      this.modalShell('Edit title banner', [field('Title', k.text, 'empty title = no banner'), field('Subtitle', k.subtitle), tiField.el, em.el,
        h('div', { class: 'ttm-cols3' }, [field('Alignment', k.align), field('Height (px)', k.height), field('Frame', k.frame)])], [
        h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
          self.closePopup();
          self.commit(function (dd) { dd.title.text = k.text.value; dd.title.subtitle = k.subtitle.value; dd.title.emblem = em.get(); dd.titleIcon = tiField.get(); dd.title.align = k.align.value; dd.title.height = parseFloat(k.height.value) || 118; dd.title.frame = k.frame.value; });
        } }, ['Apply'])]);
      return;
    }
    if (kind === 'level') {
      var lv = d.techLevels.levels[id]; if (!lv) return;
      var q = { name: inp('name', lv.name), span: inp('rowSpan', lv.rowSpan, 'number', { min: 1, step: 1 }), color: inp('color', lv.color, 'text', { placeholder: 'band colour, e.g. rgba(255,255,255,0.05)' }),
        width: inp('width', d.techLevels.width, 'number', { min: 80, step: 10 }), heading: inp('heading', d.techLevels.heading, 'text', { placeholder: 'e.g. TECH' }) };
      this.modalShell('Edit tech level ' + (id + 1), [field('Name', q.name, 'free text, e.g. "Tier 2 · Lair"'), field('Rows covered (row span)', q.span, 'how many grid rows this level spans'),
        field('Band colour', q.color), h('div', { class: 'ttm-cols' }, [field('Column width (px)', q.width), field('Column heading', q.heading)])], [
        h('button', { type: 'button', class: 'ttm-btn ttm-danger', 'data-action': 'delete', onclick: function () { self.closePopup(); self.commit(function (dd) { dd.techLevels.levels.splice(id, 1); }); self.sel = null; } }, ['Delete']),
        h('button', { type: 'button', class: 'ttm-btn', onclick: function () { if (id > 0) { self.closePopup(); self.commit(function (dd) { var a = dd.techLevels.levels; a.splice(id - 1, 0, a.splice(id, 1)[0]); }); } } }, ['Move up']),
        h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); self.addLevel(id); } }, ['Add level below']),
        h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
          self.closePopup();
          self.commit(function (dd) { var l = dd.techLevels.levels[id]; l.name = q.name.value; l.rowSpan = Math.max(1, parseInt(q.span.value, 10) || 1); l.color = q.color.value.trim();
            dd.techLevels.width = Math.max(80, parseFloat(q.width.value) || 170); dd.techLevels.heading = q.heading.value; });
        } }, ['Apply'])]);
      return;
    }
    if (kind === 'edge') {
      var e = d.edges[id]; if (!e) return;
      this.selEdge = id;
      var kinds2 = Object.keys(Object.assign({}, TTM.EDGE_KINDS, d.edgeStyles || {})).map(function (k) { return [k, (TTM.EDGE_KINDS[k] && TTM.EDGE_KINDS[k].label) || k]; });
      var ends = d.nodes.map(function (x) { return [x.id, (x.name || x.id) + ' (' + x.id + ')']; })
        .concat((d.groups || []).map(function (x) { return [x.id, 'frame ' + (x.label || x.id)]; }));
      var z = { from: sel('from', e.from, ends), to: sel('to', e.to, ends), kind: sel('kind', e.kind, kinds2), label: inp('label', e.label, 'text', { placeholder: 'optional, e.g. "morph (egg)"' }) };
      var applyEdge = function () {
        var nf = z.from.value, nt = z.to.value;
        if (!nf || !nt || nf === nt) { self.toast('A connection needs two different ends', true); return; }
        self.closePopup();
        self.commit(function (dd) { var x = dd.edges[id]; if (!x) return; x.from = nf; x.to = nt; x.kind = z.kind.value; x.label = z.label.value.trim(); });
        self.selEdge = id; self.refresh();
      };
      this.modalShell('Edit connection', [field('From', z.from), field('To', z.to), field('Kind', z.kind), field('Label', z.label),
        h('p', { class: 'ttm-hint', text: 'Delete / Backspace removes the selected connection. Ctrl+Z undoes.' })], [
        h('button', { type: 'button', class: 'ttm-btn ttm-danger', 'data-action': 'delete', onclick: function () { self.closePopup(); self.deleteEdge(id); } }, ['Delete']),
        h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'reverse', onclick: function () {
          self.closePopup(); self.commit(function (dd) { var x = dd.edges[id]; if (!x) return; var t2 = x.from; x.from = x.to; x.to = t2; }); self.selEdge = id; self.refresh();
        } }, ['Reverse']),
        h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: applyEdge }, ['Apply'])]);
      return;
    }
  };
  Editor.prototype.groupPopup = function (id) {
    var self = this, d = this.doc, g = this.groupOf(id); if (!g) return;
    var f = { label: inp('label', g.label, 'text', { placeholder: 'optional' }), id: inp('id', g.id),
      col: inp('col', g.col, 'number', { step: 0.05 }), row: inp('row', g.row, 'number', { step: 0.05 }),
      w: inp('w', g.w, 'number', { min: 0.2, step: 0.05 }), hh: inp('h', g.h, 'number', { min: 0.2, step: 0.05 }),
      color: inp('color', g.color, 'text', { placeholder: 'e.g. #7fe0c0 (empty = theme colour)' }),
      dash: sel('dash', g.dash || 'dashed', [['dashed', 'Dashed'], ['solid', 'Solid'], ['dotted', 'Dotted']]) };
    var mem = {};
    var memBox = h('div', { class: 'ttm-members' }, d.nodes.map(function (n) {
      var cb = inp('m_' + n.id, '', 'checkbox'); cb.checked = (g.members || []).indexOf(n.id) >= 0; mem[n.id] = cb;
      return h('label', { class: 'ttm-member' }, [cb, h('span', { text: ' ' + n.name + ' (' + n.id + ')' })]);
    }));
    var kinds = Object.keys(Object.assign({}, TTM.EDGE_KINDS, d.edgeStyles || {})).map(function (k) { return [k, k]; });
    var nameOf = function (x) { var n = d.nodes.filter(function (q) { return q.id === x; })[0]; if (n) return n.name; var gg = self.groupOf(x); return gg ? 'frame ' + (gg.label || gg.id) : x; };
    var pending = d.edges.map(function (e, i) { return { i: i, e: U.clone(e), del: false }; }).filter(function (x) { return x.e.from === g.id || x.e.to === g.id; });
    var newEdges = [], conns = h('div', { class: 'ttm-conns' });
    function drawConns() {
      conns.innerHTML = '';
      pending.concat(newEdges).forEach(function (pe) {
        if (pe.del) return;
        var out = pe.e.from === g.id, other = out ? pe.e.to : pe.e.from;
        var ks = sel('kind', pe.e.kind, kinds); ks.addEventListener('change', function () { pe.e.kind = ks.value; });
        conns.appendChild(h('div', { class: 'ttm-conn' }, [h('span', { text: out ? 'this frame → ' : '← ' }), h('b', { text: nameOf(other) }), h('span', { text: out ? '' : ' → this frame' }), ks,
          h('button', { type: 'button', class: 'ttm-btn', title: 'Remove connection', onclick: function () { pe.del = true; drawConns(); } }, ['×'])]));
      });
      if (!conns.children.length) conns.appendChild(h('span', { class: 'ttm-hint', text: 'No connections yet.' }));
    }
    drawConns();
    var targets = d.nodes.filter(function (n) { return (g.members || []).indexOf(n.id) < 0; }).map(function (n) { return [n.id, n.name + ' (' + n.id + ')']; })
      .concat((d.groups || []).filter(function (x) { return x.id !== g.id; }).map(function (x) { return [x.id, 'frame ' + (x.label || x.id)]; }));
    var tgt = sel('target', '', [['', '— choose node or frame —']].concat(targets)), dir = sel('dir', 'in', [['in', 'node → this frame'], ['out', 'this frame → node']]), nk = sel('nkind', self.linkKind, [['auto', 'Automatic (by type)']].concat(kinds));
    nk.value = self.linkKind;
    var nkTouched = false; nk.addEventListener('change', function () { nkTouched = true; });
    function suggestKind() {
      if (nkTouched || self.linkKind !== 'auto' || !tgt.value) return;
      nk.value = dir.value === 'out' ? TTM.defaultLinkKind(d, g.id, tgt.value) : TTM.defaultLinkKind(d, tgt.value, g.id);
    }
    tgt.addEventListener('change', suggestKind); dir.addEventListener('change', suggestKind);
    var addConn = h('div', { class: 'ttm-conn-add' }, [dir, tgt, nk, h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'add-connection', onclick: function () {
      if (!tgt.value) return;
      var ne = dir.value === 'out' ? { from: g.id, to: tgt.value } : { from: tgt.value, to: g.id };
      ne.kind = self.newLinkKind(ne.from, ne.to, nk.value);
      newEdges.push({ e: ne, del: false }); drawConns();
    } }, ['Add'])]);
    this.modalShell('Edit group frame', [
      h('div', { class: 'ttm-cols' }, [field('Label (optional)', f.label), field('Id', f.id, 'used by connections')]),
      h('div', { class: 'ttm-cols' }, [field('Column', f.col), field('Row', f.row)]),
      h('div', { class: 'ttm-cols' }, [field('Width (cells)', f.w), field('Height (cells)', f.h)]),
      h('div', { class: 'ttm-cols' }, [field('Colour', f.color), field('Border', f.dash)]),
      field('Member techs', memBox, 'used by "Fit to members"'),
      h('p', { class: 'ttm-field-label', text: 'Connections' }), conns, addConn
    ], [
      h('button', { type: 'button', class: 'ttm-btn ttm-danger', 'data-action': 'delete', onclick: function () { self.closePopup(); self.deleteItem(g.id); } }, ['Delete frame']),
      h('button', { type: 'button', class: 'ttm-btn', 'data-action': 'fit-members', onclick: function () {
        var ms = Object.keys(mem).filter(function (k) { return mem[k].checked; });
        var b = TTM.groupBoundsFromMembers(self.doc, { members: ms });
        self.closePopup(); if (!b) { self.toast('No member techs selected', true); return; }
        self.commit(function (dd) { var t = dd.groups.filter(function (x) { return x.id === g.id; })[0]; t.members = ms; t.col = b.col; t.row = b.row; t.w = b.w; t.h = b.h; });
      } }, ['Fit to members']),
      h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
      h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
        var newId = f.id.value.trim() || g.id;
        if (newId !== g.id && self.allIds()[newId]) { self.toast('Id "' + newId + '" is already used', true); return; }
        self.closePopup();
        self.commit(function (dd) {
          var t = dd.groups.filter(function (x) { return x.id === g.id; })[0];
          pending.forEach(function (pe) { if (pe.del) dd.edges[pe.i] = null; else dd.edges[pe.i].kind = pe.e.kind; });
          dd.edges = dd.edges.filter(Boolean);
          newEdges.forEach(function (ne) { if (!ne.del) dd.edges.push(ne.e); });
          if (newId !== g.id) { self.renameId(g.id, newId); t.id = newId; }
          t.label = f.label.value.trim(); t.members = Object.keys(mem).filter(function (k) { return mem[k].checked; });
          t.col = parseFloat(f.col.value) || 0; t.row = parseFloat(f.row.value) || 0; t.w = parseFloat(f.w.value) || 1; t.h = parseFloat(f.hh.value) || 1;
          t.color = f.color.value.trim(); t.dash = f.dash.value === 'dashed' ? '' : f.dash.value;
        });
        self.sel = newId; self.refresh();
      } }, ['Apply'])
    ]);
  };
  Editor.prototype.infoPopup = function (n) {
    var self = this, rows = [];
    if (n.image) rows.push(h('img', { class: 'ttm-img-preview', src: n.image, alt: '' }));
    rows.push(h('p', { class: 'ttm-hint', text: (n.tag || TTM.NODE_TYPES[n.type]) + (n.levels > 1 ? ' · ' + n.levels + ' levels' : '') }));
    if (n.cost && typeof n.cost === 'object') rows.push(h('p', { text: Object.keys(n.cost).map(function (k) { return k + ': ' + n.cost[k]; }).join(' · ') }));
    else if (n.cost) rows.push(h('p', { text: n.cost }));
    (n.stats || []).forEach(function (s) { rows.push(h('p', { text: s })); });
    if (n.description) rows.push(h('p', { text: n.description }));
    this.modalShell(n.name, rows, [h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn ttm-primary', onclick: function () { self.closePopup(); } }, ['Close'])]);
  };
  /** imports a hollow-centre PNG border and checks that its centre is transparent */
  Editor.prototype.frameImportDialog = function (url, fileName) {
    var self = this;
    var im = new Image();
    im.onload = function () {
      var W = im.naturalWidth, H = im.naturalHeight, c = document.createElement('canvas'); c.width = W; c.height = H;
      var cx = c.getContext('2d'); cx.drawImage(im, 0, 0);
      var guess = Math.round(Math.min(W, H) / 3.2);
      function centreAlpha(sl) {
        var x0 = Math.min(W - 1, sl + 2), y0 = Math.min(H - 1, sl + 2), w = Math.max(1, W - 2 * sl - 4), hh = Math.max(1, H - 2 * sl - 4);
        var data = cx.getImageData(x0, y0, w, hh).data, opaque = 0;
        for (var i = 3; i < data.length; i += 4) if (data[i] > 8) opaque++;
        return opaque / (data.length / 4);
      }
      var name = inp('name', slug(fileName.replace(/\.png$/i, '')) || 'custom', 'text');
      var slice = inp('slice', guess, 'number', { min: 4, max: Math.floor(Math.min(W, H) / 2) - 1 });
      var useTheme = inp('use', '', 'checkbox'); useTheme.checked = true;
      var info = h('p', { class: 'ttm-hint' });
      function upd() { var a = centreAlpha(parseInt(slice.value, 10) || guess); info.textContent = W + ' × ' + H + ' px · centre ' + (a < 0.02 ? 'transparent ✓' : Math.round(a * 100) + ' % opaque - the centre should be transparent (only the border designed)'); info.classList.toggle('ttm-bad', a >= 0.02); }
      slice.addEventListener('input', upd); upd();
      var prev = h('img', { src: url, class: 'ttm-frame-preview', alt: '' });
      self.modalShell('Import PNG frame', [prev, info, field('Frame name', name), field('Corner slice (px in the PNG)', slice, 'corners of this size are never stretched (9-slice)'), field('Use as frame for the whole tree', useTheme)], [
        h('span', { class: 'ttm-spacer' }), h('button', { type: 'button', class: 'ttm-btn', onclick: function () { self.closePopup(); } }, ['Cancel']),
        h('button', { type: 'button', class: 'ttm-btn ttm-primary', 'data-action': 'apply', onclick: function () {
          var nm = slug(name.value) || 'custom', sl = parseInt(slice.value, 10) || guess;
          self.closePopup();
          self.commit(function (dd) { dd.frames = dd.frames || {}; dd.frames[nm] = { src: url, slice: sl, size: [W, H], repeat: 'round', fillInset: 0.5 }; if (useTheme.checked) dd.theme.frame = nm; });
          self.toast('Frame "' + nm + '" imported');
        } }, ['Import'])]);
    };
    im.src = url;
  };

  // ---------------------------------------------------------------- export
  Editor.prototype.exportSVGString = function () { return TTM.render(this.doc, { embedFonts: true }); };
  Editor.prototype.saveJSON = function () { download(slug(this.doc.title.text) + '.json', JSON.stringify(this.doc, null, 2), 'application/json'); };
  Editor.prototype.exportSVG = function () { var r = this.exportSVGString(); download(slug(this.doc.title.text) + '.svg', r.svg, 'image/svg+xml'); return r; };
  Editor.prototype.exportPNG = function (scale) {
    var r = this.exportSVGString(), name = slug(this.doc.title.text) + '.png';
    scale = scale || 2;
    return new Promise(function (res) {
      var img = new Image();
      img.onload = function () {
        var c = document.createElement('canvas'); c.width = Math.round(r.width * scale); c.height = Math.round(r.height * scale);
        var ctx = c.getContext('2d'); ctx.scale(scale, scale); ctx.drawImage(img, 0, 0);
        c.toBlob(function (b) { download(name, b, 'image/png'); res(b); }, 'image/png');
      };
      img.src = URL.createObjectURL(new Blob([r.svg], { type: 'image/svg+xml' }));
    });
  };
  /** PDF: page size = exact tree size (grows down and right without limit). Desktop: native printToPDF. Web: print dialog with an exact @page size. */
  Editor.prototype.exportPDF = function () {
    var r = this.exportSVGString(), name = slug(this.doc.title.text) + '.pdf';
    if (root.ttmDesktop && root.ttmDesktop.exportPDF) return root.ttmDesktop.exportPDF({ svg: r.svg, width: r.width, height: r.height, name: name });
    var html = printHTML(r);
    var fr = document.createElement('iframe');
    fr.style.cssText = 'position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0';
    document.body.appendChild(fr);
    var dd = fr.contentWindow.document; dd.open(); dd.write(html); dd.close();
    var go = function () { try { fr.contentWindow.focus(); fr.contentWindow.print(); } catch (e) { console.error(e); } setTimeout(function () { fr.remove(); }, 60000); };
    (fr.contentWindow.document.fonts ? fr.contentWindow.document.fonts.ready : Promise.resolve()).then(function () { setTimeout(go, 250); });
    return Promise.resolve({ width: r.width, height: r.height });
  };
  function printHTML(r) {
    return '<!doctype html><html><head><meta charset="utf-8"><title>Tech tree</title><style>@page{size:' + r.width + 'px ' + r.height + 'px;margin:0}html,body{margin:0;padding:0;background:#000}svg{display:block}' +
      '*{-webkit-print-color-adjust:exact;print-color-adjust:exact}</style></head><body>' + r.svg + '</body></html>';
  }

  // ================================================================== public API
  function mount(el, opts) {
    if (typeof el === 'string') el = document.querySelector(el);
    var ed = new Editor(el, opts || {});
    if (opts && opts.onChange) ed.on('change', opts.onChange);
    return ed;
  }
  if (typeof customElements !== 'undefined' && !customElements.get('tech-tree-maker')) {
    customElements.define('tech-tree-maker', class extends HTMLElement {
      static get observedAttributes() { return ['src', 'mode']; }
      connectedCallback() { this.init(); }
      attributeChangedCallback() { if (this.editor) this.init(); }
      init() {
        var self = this, src = this.getAttribute('src'), mode = this.getAttribute('mode') || 'view';
        var opts = { mode: mode, toolbar: this.getAttribute('toolbar') !== 'false' };
        var go = function (data) { opts.data = data; if (self.editor) self.editor.destroy(); self.editor = mount(self, opts); self.editor.on('change', function (d) { self.dispatchEvent(new CustomEvent('change', { detail: d })); }); self.editor.whenReady().then(function () { if (mode === 'view' && self.hasAttribute('fit')) self.editor.fit(); self.dispatchEvent(new CustomEvent('ready')); }); };
        var inline = this.querySelector('script[type="application/json"]');
        if (inline) go(JSON.parse(inline.textContent));
        else if (src) fetch(src).then(function (r) { return r.json(); }).then(go).catch(function (e) { self.textContent = 'Could not load tech tree: ' + e.message; });
        else go(undefined);
      }
    });
  }
  /** iframe bridge: parent page talks to web/index.html?embed=1 via postMessage */
  function bridge(ed) {
    window.addEventListener('message', function (ev) {
      var m = ev.data || {};
      if (m.type === 'ttm:load') ed.setData(m.data);
      else if (m.type === 'ttm:get') ev.source.postMessage({ type: 'ttm:data', data: ed.getData(), requestId: m.requestId }, '*');
      else if (m.type === 'ttm:mode') ed.setMode(m.mode);
      else if (m.type === 'ttm:export') { if (m.format === 'pdf') ed.exportPDF(); else if (m.format === 'png') ed.exportPNG(); else ed.exportSVG(); }
    });
    ed.on('change', function (d) { if (window.parent !== window) window.parent.postMessage({ type: 'ttm:change', data: d }, '*'); });
    if (window.parent !== window) window.parent.postMessage({ type: 'ttm:ready' }, '*');
  }
  TTM.mount = mount; TTM.Editor = Editor; TTM.bridge = bridge; TTM.NEW_DOC = NEW_DOC; TTM.printHTML = printHTML;
})(window);
