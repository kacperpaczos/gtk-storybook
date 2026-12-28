#!/usr/bin/env python3
"""flowmap.py FLOWS.toml SHOTS_DIR MAP.svg: check the flow description against the shots, then draw it.

Layout by Graphviz `dot`; the screenshots are embedded, so the SVG is one self-contained file.
"""
import base64, collections, hashlib, json, pathlib, struct, subprocess, sys, tomllib
from html import escape

FONT = "Noto Sans"
W, H, HEAD, PAD = 560, 400, 44, 14
COLORS = ["#3584e4", "#2ec27e", "#e5a50a", "#9141ac", "#e66100", "#1c9aa8", "#c64678", "#865e3c", "#5e5c64"]


def png_size(path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    return struct.unpack(">II", data[16:24])


def check(flows, shots):
    """Problems found; empty when every screen has a shot or a reason for its absence, and is reachable."""
    states = set(flows["screens"]) | set(flows.get("missing", {}))
    bad = [f"no shot: {s}" for s in flows["screens"] if not (shots / f"{s}.png").is_file()]
    bad += [f"shot not on the map: {p.relative_to(shots)}" for p in shots.rglob("*.png") if str(p.relative_to(shots))[:-4] not in states]
    nexts = collections.defaultdict(list)
    for e in flows["edge"]:
        bad += [f"unknown screen in an edge: {e[k]}" for k in ("from", "to") if e[k] not in states]
        nexts[e["from"]].append(e["to"])
    seen, todo = set(), list(flows["roots"])
    while todo:
        s = todo.pop()
        if s not in seen:
            seen.add(s)
            todo += nexts[s]
    bad += [f"unreachable: {s}" for s in sorted(states - seen)]
    same = collections.defaultdict(list)
    for s in flows["screens"]:
        p = shots / f"{s}.png"
        if p.is_file():
            same[hashlib.sha256(p.read_bytes()).hexdigest()].append(s)
    return bad + [f"identical shots: {', '.join(v)}" for v in same.values() if len(v) > 1]


def layout(flows):
    titles = {**flows["screens"], **flows.get("missing", {})}
    groups = collections.defaultdict(list)
    for s in titles:
        groups[s.split("/")[0]].append(s)
    dot = ["digraph{rankdir=LR;nodesep=0.7;ranksep=2.6;compound=true;splines=spline;node[shape=box,fixedsize=true,label=\"\"];edge[fontname=\"%s\",fontsize=20];" % FONT]
    for i, (g, members) in enumerate(groups.items()):
        dot.append(f'subgraph cluster_{i}{{margin=36;label="{g}";fontsize=44;')
        dot += [f'"{s}"[width={(W + 2 * PAD) / 72},height={(H + HEAD + PAD) / 72}];' for s in members]
        dot.append("}")
    dot += [f'"{e["from"]}"->"{e["to"]}"[label={json.dumps("  " + e["label"] + "  ", ensure_ascii=False)}];' for e in flows["edge"]]
    out = subprocess.run(["dot", "-Tjson"], input="".join(dot) + "}", text=True, capture_output=True, check=True)
    return json.loads(out.stdout), list(groups)


def main(flows_file, shots, target):
    flows = tomllib.loads(flows_file.read_text())
    missing = flows.get("missing", {})
    problems = check(flows, shots)
    if problems:
        sys.exit("\n".join(problems))
    data, groups = layout(flows)
    _, _, width, height = map(float, data["bb"].split(","))
    y = lambda v: height - float(v)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" font-family="{FONT}">']
    color = {g: COLORS[i % len(COLORS)] for i, g in enumerate(groups)}
    objects = data["objects"]
    for o in objects:
        if o["name"].startswith("cluster_"):
            x0, y0, x1, y1 = map(float, o["bb"].split(","))
            c = color[o["label"]]
            svg.append(f'<rect x="{x0:.0f}" y="{y(y1):.0f}" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}" rx="24" fill="{c}" fill-opacity="0.07" stroke="{c}" stroke-width="3"/>')
            svg.append(f'<text x="{x0 + 30:.0f}" y="{y(y1) + 52:.0f}" font-size="44" font-weight="700" fill="{c}">{escape(flows.get("groups", {}).get(o["label"], o["label"]))}</text>')
    for e in data["edges"]:
        c = color[objects[e["tail"]]["name"].split("/")[0]]
        pts = [tuple(map(float, p.split(","))) for p in e["pos"].split(" ")[1:]]
        end = tuple(map(float, e["pos"].split(" ")[0][2:].split(",")))
        path = f"M{pts[0][0]:.1f} {y(pts[0][1]):.1f}" + "".join(
            "C" + " ".join(f"{a:.1f} {y(b):.1f}" for a, b in pts[i : i + 3]) for i in range(1, len(pts), 3))
        dx, dy = end[0] - pts[-1][0], end[1] - pts[-1][1]
        n = (dx * dx + dy * dy) ** 0.5 or 1
        ux, uy, bx, by = dx / n, dy / n, end[0] - 20 * dx / n, end[1] - 20 * dy / n
        svg.append(f'<path d="{path} L{bx:.1f} {y(by):.1f}" fill="none" stroke="{c}" stroke-width="4"/>')
        svg.append(f'<path d="M{end[0]:.1f} {y(end[1]):.1f}L{bx - uy * 9:.1f} {y(by + ux * 9):.1f}L{bx + uy * 9:.1f} {y(by - ux * 9):.1f}Z" fill="{c}"/>')
    for e in data["edges"]:
        lx, ly = map(float, e["lp"].split(","))
        t = e["label"].strip()
        w = len(t) * 11 + 20
        svg.append(f'<rect x="{lx - w / 2:.0f}" y="{y(ly) - 16:.0f}" width="{w}" height="32" rx="8" fill="#ffffff"/>')
        svg.append(f'<text x="{lx:.0f}" y="{y(ly) + 7:.0f}" font-size="20" text-anchor="middle" fill="#241f31">{escape(t)}</text>')
    shown = 0
    for o in objects:
        s = o["name"]
        if "/" not in s:
            continue
        cx, cy = map(float, o["pos"].split(","))
        x0, y0 = cx - W / 2 - PAD, y(cy) - (H + HEAD + PAD) / 2
        c = color[s.split("/")[0]]
        gone = s in missing
        dash = ' stroke-dasharray="14 10"' if gone else ""
        svg.append(f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{W + 2 * PAD}" height="{H + HEAD + PAD}" rx="14" fill="#ffffff" stroke="{c}" stroke-width="3"{dash}/>')
        svg.append(f'<text x="{x0 + PAD:.0f}" y="{y0 + 31:.0f}" font-size="24" font-weight="700" fill="#241f31">{escape(missing[s][0] if gone else flows["screens"][s])}</text>')
        if gone:
            svg.append(f'<text x="{cx:.0f}" y="{y(cy) + 20:.0f}" font-size="24" text-anchor="middle" fill="#5e5c64">No shot: {escape(missing[s][1])}</text>')
        else:
            w, h = png_size(shots / f"{s}.png")
            k = min(W / w, H / h, 1)
            png = base64.b64encode((shots / f"{s}.png").read_bytes()).decode()
            svg.append(f'<image id="{s}" x="{cx - w * k / 2:.0f}" y="{y0 + HEAD + (H - h * k) / 2:.0f}" width="{w * k:.0f}" height="{h * k:.0f}" href="data:image/png;base64,{png}"/>')
            shown += 1
    target.write_text("\n".join(svg) + "\n</svg>\n")
    print(f"{width:.0f}x{height:.0f}, screens: {shown}, without a shot: {len(missing)}, edges: {len(data['edges'])}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*map(pathlib.Path, sys.argv[1:]))
