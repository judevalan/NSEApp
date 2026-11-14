"""Render KNOWLEDGE-GRAPH.json as a self-contained draggable force-directed HTML page.

No third-party packages and no CDN: the force simulation is plain JavaScript, so the
output opens offline straight from disk.

Usage:
  python tools/gen_force_graph.py [--root .] [--open]
"""

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gen_graph import collect  # noqa: E402

CATEGORY_COLORS = {
    "api-layer": "#1f6feb",
    "stock-context": "#2da44e",
    "domain-stock": "#6f42c1",
    "valuation-context": "#d29922",
    "domain-valuation": "#bf8700",
    "news-context": "#cf222e",
    "domain-news": "#a40e26",
    "infrastructure": "#57606a",
    "core": "#8b949e",
}

TYPE_COLORS = {
    "bounded-context": "#8957e5",
    "api": "#1f6feb",
    "service": "#2da44e",
    "external": "#d29922",
    "database": "#cf222e",
}

TEMPLATE = r"""<!DOCTYPE html>
<meta charset="utf-8">
<title>__TITLE__</title>
<style>
  :root { color-scheme: light dark; }
  body { margin: 0; font: 13px/1.45 -apple-system, "Segoe UI", Roboto, sans-serif; }
  header { padding: 10px 14px; border-bottom: 1px solid #8883; display: flex;
           gap: 12px; align-items: center; flex-wrap: wrap; }
  h1 { font-size: 15px; margin: 0 12px 0 0; }
  button, input { font: inherit; padding: 4px 8px; border: 1px solid #8886;
                  border-radius: 6px; background: #8881; color: inherit; }
  button { cursor: pointer; }
  button:hover { background: #8883; }
  #wrap { position: relative; }
  svg { display: block; width: 100vw; height: calc(100vh - 53px); cursor: grab; }
  svg.panning { cursor: grabbing; }
  #tip { position: absolute; pointer-events: none; padding: 6px 8px; max-width: 340px;
         background: #111c; color: #fff; border-radius: 6px; opacity: 0;
         transition: opacity .1s; font-size: 12px; z-index: 5; }
  #legend { position: absolute; left: 12px; bottom: 12px; padding: 8px 10px;
            background: #8881; border-radius: 8px; font-size: 11px; }
  #legend div { display: flex; align-items: center; gap: 6px; }
  #legend i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
  .meta { color: #8b949e; }
  text { user-select: none; pointer-events: none; }
  .link { stroke: #8b949e66; }
  .dim { opacity: .12; }
</style>
<header>
  <h1>__TITLE__</h1>
  <span class="meta" id="stats"></span>
  <input id="find" placeholder="highlight node..." size="18">
  <button id="fit">fit</button>
  <button id="reset">reset</button>
  <button id="freeze">freeze</button>
  <span class="meta">drag nodes &middot; wheel to zoom &middot; drag canvas to pan &middot; click node to pin</span>
</header>
<div id="wrap">
  <svg id="svg"><g id="viewport">
    <g id="links"></g><g id="nodes"></g>
  </g></svg>
  <div id="tip"></div>
  <div id="legend"></div>
</div>
<script>
const DATA = __DATA__;
const NS = "http://www.w3.org/2000/svg";
const svg = document.getElementById("svg");
const viewport = document.getElementById("viewport");
const gLinks = document.getElementById("links");
const gNodes = document.getElementById("nodes");
const tip = document.getElementById("tip");

const W = svg.clientWidth, H = svg.clientHeight;
const byId = new Map(DATA.nodes.map(n => [n.id, n]));
const deg = new Map();
DATA.links.forEach(l => {
  deg.set(l.source, (deg.get(l.source) || 0) + 1);
  deg.set(l.target, (deg.get(l.target) || 0) + 1);
});

DATA.nodes.forEach((n, i) => {
  const angle = (i / DATA.nodes.length) * Math.PI * 2;
  const ring = n.semantic ? 0.35 : 0.8;
  n.x = W / 2 + Math.cos(angle) * W * ring * 0.4;
  n.y = H / 2 + Math.sin(angle) * H * ring * 0.4;
  n.vx = n.vy = 0;
  n.r = n.semantic ? 11 : 4.5 + Math.min(7, Math.sqrt(deg.get(n.id) || 0) * 2.1);
});
DATA.links.forEach(l => {
  l.s = byId.get(l.source);
  l.t = byId.get(l.target);
  l.len = l.s.semantic || l.t.semantic ? 130 : 58;
});

let frozen = false;
function tick() {
  if (!frozen) {
    for (const a of DATA.nodes) {
      for (const b of DATA.nodes) {
        if (a === b) continue;
        let dx = a.x - b.x, dy = a.y - b.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 1) { d2 = 1; dx = (Math.random() - .5); dy = (Math.random() - .5); }
        const force = (a.semantic ? 2600 : 900) / d2;
        const d = Math.sqrt(d2);
        a.vx += (dx / d) * force; a.vy += (dy / d) * force;
      }
    }
    for (const l of DATA.links) {
      const dx = l.t.x - l.s.x, dy = l.t.y - l.s.y;
      const d = Math.hypot(dx, dy) || 1;
      const f = (d - l.len) * 0.045;
      const ux = (dx / d) * f, uy = (dy / d) * f;
      l.s.vx += ux; l.s.vy += uy; l.t.vx -= ux; l.t.vy -= uy;
    }
    for (const n of DATA.nodes) {
      if (n.pinned) { n.vx = n.vy = 0; continue; }
      n.vx += (W / 2 - n.x) * 0.0022;
      n.vy += (H / 2 - n.y) * 0.0022;
      n.vx *= 0.86; n.vy *= 0.86;
      n.x += Math.max(-18, Math.min(18, n.vx));
      n.y += Math.max(-18, Math.min(18, n.vy));
    }
  }
  draw();
  requestAnimationFrame(tick);
}

const linkEls = DATA.links.map(l => {
  const el = document.createElementNS(NS, "line");
  el.setAttribute("class", "link");
  el.setAttribute("stroke-width", l.s.semantic || l.t.semantic ? 1.6 : 0.8);
  gLinks.appendChild(el);
  return el;
});
const nodeEls = DATA.nodes.map(n => {
  const g = document.createElementNS(NS, "g");
  const c = document.createElementNS(NS, "circle");
  c.setAttribute("r", n.r);
  c.setAttribute("fill", n.color);
  c.setAttribute("stroke", n.semantic ? "#fff" : "#0006");
  c.setAttribute("stroke-width", n.semantic ? 2 : 0.5);
  g.appendChild(c);
  const t = document.createElementNS(NS, "text");
  t.setAttribute("x", n.r + 4);
  t.setAttribute("y", 3.5);
  t.setAttribute("font-size", n.semantic ? 11 : 9);
  t.setAttribute("fill", "currentColor");
  t.textContent = n.label;
  g.appendChild(t);
  gNodes.appendChild(g);
  return g;
});

function draw() {
  DATA.links.forEach((l, i) => {
    const el = linkEls[i];
    el.setAttribute("x1", l.s.x); el.setAttribute("y1", l.s.y);
    el.setAttribute("x2", l.t.x); el.setAttribute("y2", l.t.y);
  });
  nodeEls.forEach((el, i) => el.setAttribute("transform", `translate(${DATA.nodes[i].x},${DATA.nodes[i].y})`));
}

function neighbors(id) {
  const set = new Set([id]);
  DATA.links.forEach(l => {
    if (l.source === id) set.add(l.target);
    if (l.target === id) set.add(l.source);
  });
  return set;
}
function highlight(id) {
  if (!id) { nodeEls.forEach(e => e.classList.remove("dim")); linkEls.forEach(e => e.classList.remove("dim")); return; }
  const near = neighbors(id);
  nodeEls.forEach((e, i) => e.classList.toggle("dim", !near.has(DATA.nodes[i].id)));
  linkEls.forEach((e, i) => {
    const l = DATA.links[i];
    e.classList.toggle("dim", l.source !== id && l.target !== id);
  });
}
function showTip(evt, n) {
  tip.textContent = n.tip;
  tip.style.opacity = 1;
  const box = svg.getBoundingClientRect();
  let x = evt.clientX - box.left + 14, y = evt.clientY - box.top + 14;
  if (x + 340 > box.width) x -= 356;
  tip.style.left = x + "px"; tip.style.top = y + "px";
}

let view = { x: 0, y: 0, k: 1 };
function applyView() {
  viewport.setAttribute("transform", `translate(${view.x},${view.y}) scale(${view.k})`);
}
function fit() {
  const xs = DATA.nodes.map(n => n.x), ys = DATA.nodes.map(n => n.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const y0 = Math.min(...ys), y1 = Math.max(...ys);
  const k = Math.min(2, 0.9 / Math.max((x1 - x0) / W, (y1 - y0) / H, 0.001));
  view = { k, x: W / 2 - ((x0 + x1) / 2) * k, y: H / 2 - ((y0 + y1) / 2) * k };
  applyView();
}

let drag = null;
svg.addEventListener("pointerdown", evt => {
  const idx = nodeEls.findIndex(el => el === evt.target.closest("g"));
  if (idx >= 0 && !evt.shiftKey) {
    drag = { kind: "node", n: DATA.nodes[idx] };
  } else {
    drag = { kind: "pan", sx: evt.clientX, sy: evt.clientY, ox: view.x, oy: view.y };
    svg.classList.add("panning");
  }
  svg.setPointerCapture(evt.pointerId);
});
svg.addEventListener("pointermove", evt => {
  const box = svg.getBoundingClientRect();
  if (!drag) {
    const n = DATA.nodes[nodeEls.findIndex(el => el === evt.target.closest("g"))];
    if (n) showTip(evt, n); else tip.style.opacity = 0;
    return;
  }
  if (drag.kind === "node") {
    drag.n.x = (evt.clientX - box.left - view.x) / view.k;
    drag.n.y = (evt.clientY - box.top - view.y) / view.k;
    draw();
  } else {
    view.x = drag.ox + (evt.clientX - drag.sx);
    view.y = drag.oy + (evt.clientY - drag.sy);
    applyView();
  }
});
addEventListener("pointerup", () => { drag = null; svg.classList.remove("panning"); });
svg.addEventListener("click", evt => {
  const idx = nodeEls.findIndex(el => el === evt.target.closest("g"));
  if (idx < 0) return;
  const n = DATA.nodes[idx];
  n.pinned = !n.pinned;
  nodeEls[idx].querySelector("circle").setAttribute("stroke", n.pinned ? "#f00" : (n.semantic ? "#fff" : "#0006"));
});
svg.addEventListener("wheel", evt => {
  evt.preventDefault();
  const box = svg.getBoundingClientRect();
  const mx = evt.clientX - box.left, my = evt.clientY - box.top;
  const k = Math.max(0.15, Math.min(6, view.k * (evt.deltaY < 0 ? 1.12 : 0.89)));
  view.x = mx - (mx - view.x) * (k / view.k);
  view.y = my - (my - view.y) * (k / view.k);
  view.k = k;
  applyView();
}, { passive: false });

document.getElementById("fit").onclick = fit;
document.getElementById("reset").onclick = () => {
  DATA.nodes.forEach((n, i) => {
    const angle = (i / DATA.nodes.length) * Math.PI * 2;
    n.x = W / 2 + Math.cos(angle) * W * 0.3; n.y = H / 2 + Math.sin(angle) * H * 0.3;
    n.vx = n.vy = 0; n.pinned = false;
  });
  highlight(""); fit();
};
document.getElementById("freeze").onclick = evt => {
  frozen = !frozen;
  evt.target.textContent = frozen ? "resume" : "freeze";
};
document.getElementById("find").addEventListener("input", evt => {
  const q = evt.target.value.trim().toLowerCase();
  highlight(q ? (DATA.nodes.find(n => n.id.toLowerCase().includes(q)) || {}).id : "");
});

document.getElementById("stats").textContent =
  `${DATA.nodes.length} nodes / ${DATA.links.length} edges / ${DATA.nodes.filter(n => n.semantic).length} semantic`;
document.getElementById("legend").innerHTML = DATA.legend
  .map(l => `<div><i style="background:${l.color}"></i>${l.label}</div>`).join("");
tick();
setTimeout(fit, 2500);
</script>
"""


def build_payload(graph):
    legend, nodes, links = [], [], []
    for node in graph["nodes"]:
        if node["type"] == "file":
            color = CATEGORY_COLORS.get(node["category"], "#8b949e")
            group = node["category"]
        else:
            color = TYPE_COLORS.get(node["type"], "#8b949e")
            group = node["type"]
        symbols = [s for s in (node.get("classes", []) + node.get("functions", [])) if s]
        detail = ", ".join(symbols[:8])
        if len(symbols) > 8:
            detail += f", +{len(symbols) - 8} more"
        tip = f"{node['id']}\ntype: {node['type']} / {group}"
        if detail:
            tip += f"\n{detail}"
        nodes.append(
            {
                "id": node["id"],
                "label": node["label"] if node["type"] == "file" else node["id"].split(":")[1],
                "semantic": node["type"] != "file",
                "color": color,
                "tip": tip,
            }
        )
        if group not in [item["label"] for item in legend]:
            legend.append({"label": group, "color": color})

    for edge in graph["edges"]:
        if edge["source"] in {n["id"] for n in nodes} and edge["target"] in {n["id"] for n in nodes}:
            links.append({"source": edge["source"], "target": edge["target"]})

    legend.insert(0, {"label": "file module", "color": "#57606a"})
    return {"nodes": nodes, "links": links, "legend": legend}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--open", action="store_true", help="open in the default browser when done")
    args = parser.parse_args()

    root = pathlib.Path(args.root).resolve()
    json_path = root / "KNOWLEDGE-GRAPH.json"
    graph = json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists() else collect(root)[0]
    payload = build_payload(graph)

    title = f"NSEApp Knowledge Graph - {graph['counts']['nodes']} nodes / {graph['counts']['edges']} edges"
    html = TEMPLATE.replace("__TITLE__", title).replace("__DATA__", json.dumps(payload, separators=(",", ":")))

    out = root / "KNOWLEDGE-GRAPH.html"
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out.name} nodes={len(payload['nodes'])} links={len(payload['links'])}")
    if args.open:
        import webbrowser

        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    main()
