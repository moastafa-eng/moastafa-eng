#!/usr/bin/env python3
"""Builds an animated contribution graph where a wooden chess knight
moves across the real GitHub contribution squares and hides them.
Usage: chess_eater.py USER OUT_DIR   (fetches github.com/users/USER/contributions)
"""
import re, sys, urllib.request, os

user = sys.argv[1]
out = sys.argv[2]
src = sys.argv[3] if len(sys.argv) > 3 else None
if src:
    html = open(src, encoding="utf-8").read()
else:
    req = urllib.request.Request("https://github.com/users/%s/contributions" % user, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")

cells = {}
for m in re.finditer(r'<td[^>]*?data-date="([^"]+)"[^>]*?id="contribution-day-component-(\d+)-(\d+)"[^>]*?data-level="(\d)"', html):
    date, row, col, lvl = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    cells[(col, row)] = (date, lvl)
if not cells:
    sys.exit("no contribution cells found")
ncols = max(c for c, r in cells) + 1

PAL = {
    "dark": ["#161b22", "#01311f", "#034525", "#2ea043", "#56d364"],
    "light": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
}
STEP, SIZE, PADX, PADY = 16, 12, 24, 30
W = PADX * 2 + ncols * STEP - (STEP - SIZE)
H = PADY * 2 + 7 * STEP - (STEP - SIZE)
SPEED = 0.09  # seconds per square
CAP = 8       # lead-in squares before column 0

def center(col, row):
    return (PADX + col * STEP + SIZE / 2, PADY + row * STEP + SIZE / 2)

# boustrophedon path: down column 0, step right, up column 1, ...
wp = []  # (x, y, step_index)
steps = 0
wp.append((center(0, 0)[0] - 3 * STEP, center(0, 0)[1], 0))
visit = {}
for c in range(ncols):
    rows = list(range(7)) if c % 2 == 0 else list(range(6, -1, -1))
    for i, r in enumerate(rows):
        steps += 1
        visit[(c, r)] = steps
        x, y = center(c, r)
        if i == 0 or i == 6:
            wp.append((x, y, steps))
total_steps = steps + 3
HOLD = 4.0  # seconds off-screen / pause at end
dur = total_steps * SPEED + HOLD
wp.append((center(ncols - 1, 6 if (ncols - 1) % 2 == 0 else 0)[0] + 3 * STEP,
           center(ncols - 1, 6 if (ncols - 1) % 2 == 0 else 0)[1], total_steps))

def pct(step):
    return round(step * SPEED / dur * 100, 3)

def build(theme):
    pal = PAL[theme]
    css = []
    css.append("@keyframes move{")
    for i, (x, y, s) in enumerate(wp):
        css.append("%s%%{transform:translate(%.1fpx,%.1fpx)}" % (pct(s) if i else 0, x, y))
    css.append("100%%{transform:translate(%.1fpx,%.1fpx)}}" % (wp[-1][0], wp[-1][1]))
    css.append(".k{animation:move %.2fs linear infinite}" % dur)
    rects = []
    for (c, r), (date, lvl) in sorted(cells.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        x = PADX + c * STEP
        y = PADY + r * STEP
        if lvl > 0:
            n = visit[(c, r)]
            a = pct(n - 0.5)
            css.append("@keyframes e%d_%d{0%%,%s%%{fill:%s}%s%%,100%%{fill:%s}}" % (c, r, a, pal[lvl], round(a + 0.01, 3), pal[0]))
            css.append(".c%d_%d{animation:e%d_%d %.2fs steps(1,end) infinite}" % (c, r, c, r, dur))
            rects.append('<rect class="c%d_%d" x="%d" y="%d" width="%d" height="%d" rx="2" fill="%s"/>' % (c, r, x, y, SIZE, SIZE, pal[lvl]))
        else:
            rects.append('<rect x="%d" y="%d" width="%d" height="%d" rx="2" fill="%s"/>' % (x, y, SIZE, SIZE, pal[0]))
    knight = ('<g transform="translate(-18 -18) scale(0.9)">'
              '<path d="M10 35 L30 35 L29 30 C29 24 31 20 28 14 L23 7 L23 4 L19 8 L11 15 L11 19 L16 21 L21 17 L20 22 C14 26 12 30 10 35 Z" fill="#f6e7c6" stroke="#3b2412" stroke-width="1.6" stroke-linejoin="round"/>'
              '<circle cx="19" cy="13" r="1.5" fill="#3b2412"/>'
              '<rect x="9" y="35" width="22" height="4" rx="2" fill="#c9a26b" stroke="#3b2412" stroke-width="1.3"/></g>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
           'aria-label="Contribution graph: a wooden chess knight moves across the real contribution squares and hides them">'
           '<style>%s</style><rect width="%d" height="%d" rx="12" fill="#0d1117"/>%s<g class="k">%s</g></svg>') % (W, H, W, H, "".join(css), W, H, "".join(rects), knight)
    return svg

os.makedirs(out, exist_ok=True)
for t, name in (("dark", "github-chess-dark.svg"),):
    open(os.path.join(out, name), "w", encoding="utf-8").write(build(t))
print("cells", len(cells), "cols", ncols, "lit", sum(1 for v in cells.values() if v[1] > 0), "dur", round(dur, 1))
