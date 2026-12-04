#!/usr/bin/env python3
"""Contribution Queen.

Draws his real GitHub contribution graph and puts a wooden chess queen on it.
She travels the board in legal queen moves (rank, file or diagonal, any
distance; two straight legs when one will not do) and captures the squares as
she lands on them. She eats them from his lightest contribution day to his
heaviest, so his biggest day is the last square standing.

Usage: chess_eater.py USER OUT_DIR [contributions.html]
"""
import os
import re
import sys
import urllib.request

user = sys.argv[1]
out = sys.argv[2]
src = sys.argv[3] if len(sys.argv) > 3 else None
if src:
    html = open(src, encoding="utf-8").read()
else:
    req = urllib.request.Request(
        "https://github.com/users/%s/contributions" % user,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")

# ---- read the real contribution calendar -----------------------------------
cells = {}  # (col, row) -> (date, level)
for m in re.finditer(r"<td\b[^>]*>", html):
    tag = m.group(0)
    if "contribution-day-component" not in tag:
        continue
    d = re.search(r'data-date="([^"]+)"', tag)
    i = re.search(r'id="contribution-day-component-(\d+)-(\d+)"', tag)
    lv = re.search(r'data-level="(\d)"', tag)
    if d and i and lv:
        # id is contribution-day-component-<row>-<column>
        cells[(int(i.group(2)), int(i.group(1)))] = (d.group(1), int(lv.group(1)))
if not cells:
    sys.exit("no contribution cells found")

counts = {}  # (col, row) -> exact contribution count
for m in re.finditer(
    r'<tool-tip[^>]*for="contribution-day-component-(\d+)-(\d+)"[^>]*>([^<]*)</tool-tip>',
    html,
):
    txt = m.group(3)
    if "No contributions" in txt:
        n = 0
    else:
        mm = re.match(r"\s*(\d+)", txt)
        n = int(mm.group(1)) if mm else 0
    counts[(int(m.group(2)), int(m.group(1)))] = n

ncols = max(c for c, r in cells) + 1

PAL = ["#161b22", "#01311f", "#034525", "#2ea043", "#56d364"]
BG = "#0d1117"
GOLD = "#ffd76a"

STEP, SIZE, PADX, PADY = 16, 12, 24, 30
W = PADX * 2 + ncols * STEP - (STEP - SIZE)
H = PADY * 2 + 7 * STEP - (STEP - SIZE)

SPEED = 232.0   # px per second, constant for every leg
DWELL = 0.09    # pause on the square she just took
FLASH = 0.24    # how long the taken square glows gold
LAST_DWELL = 1.15   # she holds the board's heaviest day a beat longer
LAST_FLASH = 1.35
HOLD = 1.6      # quiet beat after she leaves the board
START_X = PADX - 3 * STEP


def center(col, row):
    return (PADX + col * STEP + SIZE / 2.0, PADY + row * STEP + SIZE / 2.0)


def on_board(c, r):
    return 0 <= c < ncols and 0 <= r < 7


def legs(a, b):
    """Straight legs for a queen from a to b: one if aligned, else two."""
    (c1, r1), (c2, r2) = a, b
    if c1 == c2 or r1 == r2 or abs(c2 - c1) == abs(r2 - r1):
        return [a, b]
    best = None
    cands = []
    for cc, rr in ((c1, r2), (c2, r1)):
        cands.append((cc, rr))
    dc, dr = c2 - c1, r2 - r1
    for step in (1, -1):
        # diagonal out of a, meeting b's row
        cc = c1 + step * abs(dr)
        if on_board(cc, r2):
            cands.append((cc, r2))
        rr = r1 + step * abs(dc)
        if on_board(c2, rr):
            cands.append((c2, rr))
    for cc, rr in cands:
        if not on_board(cc, rr):
            continue
        d = abs(cc - c1) + abs(rr - r1) + abs(c2 - cc) + abs(r2 - rr)
        if best is None or d < best[0]:
            best = (d, (cc, rr))
    return [a, best[1], b]


def qdist(a, b):
    lg = legs(a, b)
    d = 0.0
    for (c1, r1), (c2, r2) in zip(lg, lg[1:]):
        d += ((c2 - c1) ** 2 + (r2 - r1) ** 2) ** 0.5
    return d


# ---- order the captures: lightest day first, heaviest day last --------------
lit = [(c, r) for (c, r), (d, lv) in cells.items() if lv > 0]
value = {}
for (c, r) in lit:
    value[(c, r)] = counts.get((c, r), cells[(c, r)][1])

order = []
remaining = sorted(lit, key=lambda p: (value[p], cells[p][0]))
groups = []
for p in remaining:
    if not groups or groups[-1][0] != value[p]:
        groups.append((value[p], []))
    groups[-1][1].append(p)

cur = None
for _, group in groups:
    todo = list(group)
    while todo:
        if cur is None:
            pick = min(todo, key=lambda p: (p[0], abs(p[1] - 3)))
        else:
            pick = min(todo, key=lambda p: (qdist(cur, p), value[p], p[1], p[0]))
        order.append(pick)
        todo.remove(pick)
        cur = pick

# ---- build the flight path -------------------------------------------------
pts = []  # (x, y, t, capture_cell or None)
t = 0.0
first = order[0]
fx, fy = center(*first)
pts.append((START_X, fy, 0.0, None))
pos = first
prev_xy = (START_X, fy)

for cell in order:
    if cell != pos:
        for i, leg in enumerate(legs(pos, cell)[1:]):
            x, y = center(*leg)
            d = ((x - prev_xy[0]) ** 2 + (y - prev_xy[1]) ** 2) ** 0.5
            t += d / SPEED
            pts.append((x, y, t, None))
            prev_xy = (x, y)
        pos = cell
    x, y = center(*cell)
    pts.append((x, y, t, cell))          # she lands and takes the square
    t += LAST_DWELL if cell == order[-1] else DWELL
    pts.append((x, y, t, None))          # and holds it a beat
    prev_xy = (x, y)

# leave the board along her own rank
lx, ly = center(*order[-1])
outx = PADX + ncols * STEP + 3 * STEP
t += abs(outx - lx) / SPEED
pts.append((outx, ly, t, None))
total = t + HOLD


def pct(time_s):
    return round(time_s / total * 100.0, 3)


captured_at = {}
for (x, y, tt, cell) in pts:
    if cell is not None:
        captured_at[cell] = tt

# ---- CSS ------------------------------------------------------------------
css = ["@keyframes qmove{"]
first_stop = True
for (x, y, tt, cell) in pts:
    css.append("%s%%{transform:translate(%.1fpx,%.1fpx)}" % (0 if first_stop else pct(tt), x, y))
    first_stop = False
css.append("100%%{transform:translate(%.1fpx,%.1fpx)}}" % (pts[-1][0], pts[-1][1]))
css.append(".q{animation:qmove %.2fs linear infinite}" % total)

rects = []
for (c, r) in sorted(cells, key=lambda k: (k[0], k[1])):
    date, lv = cells[(c, r)]
    x, y = PADX + c * STEP, PADY + r * STEP
    base = ('<rect x="%d" y="%d" width="%d" height="%d" rx="2" fill="%s"'
            % (x, y, SIZE, SIZE, PAL[lv]))
    if (c, r) in captured_at:
        a = pct(captured_at[(c, r)])
        b = pct(captured_at[(c, r)] + (LAST_FLASH if (c, r) == order[-1] else FLASH))
        css.append(
            "@keyframes e%d_%d{0%%,%s%%{fill:%s}%s%%{fill:%s}%s%%,100%%{fill:%s}}"
            % (c, r, a, PAL[lv], round(a + 0.005, 3), GOLD, b, PAL[0])
        )
        css.append(".c%d_%d{animation:e%d_%d %.2fs steps(1,end) infinite}"
                   % (c, r, c, r, total))
        rects.append(base + ' class="c%d_%d"/>' % (c, r))
    else:
        rects.append(base + "/>")

# ---- the queen ------------------------------------------------------------
QUEEN = (
    '<g class="q" style="filter:drop-shadow(0 0 3px rgba(255,215,106,0.75))" transform="translate(0,-0.3) scale(0.28)">'
    '<ellipse cx="0" cy="17.4" rx="12" ry="2.8" fill="#000" opacity="0.5"/>'
    # crown: five spikes with balls on the tips
    '<path d="M-9.6,-9.0 L-11.6,-14.6 L-6.9,-11.2 L-4.7,-15.8 L-2.3,-11.2 L0,-16.6 '
    'L2.3,-11.2 L4.7,-15.8 L6.9,-11.2 L11.6,-14.6 L9.6,-9.0 Z" '
    'fill="#f3e3c3" stroke="#3b2412" stroke-width="1.9" stroke-linejoin="round"/>'
    '<g fill="#f8ecd2" stroke="#3b2412" stroke-width="1.5">'
    '<circle cx="-11.6" cy="-15.4" r="2.1"/><circle cx="-4.7" cy="-16.6" r="2.1"/>'
    '<circle cx="0" cy="-17.4" r="2.3"/><circle cx="4.7" cy="-16.6" r="2.1"/>'
    '<circle cx="11.6" cy="-15.4" r="2.1"/></g>'
    # crown cup
    '<path d="M-9.4,-9.2 C-8.0,-6.6 -6.2,-4.6 -5.0,-2.6 L5.0,-2.6 C6.2,-4.6 8.0,-6.6 9.4,-9.2 Z" '
    'fill="#f3e3c3" stroke="#3b2412" stroke-width="1.9" stroke-linejoin="round"/>'
    # collar
    '<path d="M-6.4,-2.8 L6.4,-2.8 L5.2,1.2 L-5.2,1.2 Z" fill="#f8ecd2" '
    'stroke="#3b2412" stroke-width="1.9" stroke-linejoin="round"/>'
    # body
    '<path d="M-5.0,1.0 C-4.2,4.6 -5.4,8.2 -7.0,11.4 L7.0,11.4 C5.4,8.2 4.2,4.6 5.0,1.0 Z" '
    'fill="#f3e3c3" stroke="#3b2412" stroke-width="1.9" stroke-linejoin="round"/>'
    # plinth
    '<rect x="-8.2" y="11.2" width="16.4" height="3.4" rx="1.3" fill="#e8d3ab" '
    'stroke="#3b2412" stroke-width="1.7"/>'
    '<rect x="-11.4" y="14.2" width="22.8" height="4.6" rx="2" fill="#e0c79b" '
    'stroke="#3b2412" stroke-width="1.9"/>'
    '<path d="M-10.4,15.6 L10.4,15.6" stroke="#c9a227" stroke-width="1.1" opacity="0.85"/>'
    '</g>'
)

svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
    'viewBox="0 0 %d %d" role="img" '
    'aria-label="Contribution graph: a wooden chess queen moves in straight chess lines '
    'across his real contribution squares and captures them, from his lightest day to his heaviest">'
    '<style>%s</style><rect width="%d" height="%d" rx="12" fill="%s"/>%s%s</svg>'
) % (W, H, W, H, "".join(css), W, H, BG, "".join(rects), QUEEN)

os.makedirs(out, exist_ok=True)
open(os.path.join(out, "github-chess-dark.svg"), "w", encoding="utf-8").write(svg)
print("cells", len(cells), "cols", ncols, "lit", len(lit), "dur", round(total, 1))
