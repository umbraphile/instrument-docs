"""Большие страницы по одному модулю: data/deep/<module-id>.json.

Формат секции:
  {"kind": "prose",  "title": "...", "paras": ["...", ...]}
  {"kind": "list",   "title": "...", "items": ["...", ...], "tone": "ok|bad|note"}
  {"kind": "steps",  "title": "...", "items": ["...", ...]}
  {"kind": "table",  "title": "...", "head": ["..."], "rows": [["..."], ...]}
  {"kind": "cards",  "title": "...", "items": [{"title": "...", "text": "..."}]}
  {"kind": "two",    "title": "...", "left": {...}, "right": {...}}
Корень: {"id", "title", "lead", "sections": [...]}.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def load_deep(module_id):
    path = os.path.join(DATA, "deep", f"{module_id}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _section(sec, esc):
    kind = sec.get("kind", "prose")
    title = sec.get("title", "")
    head = f"<h3>{esc(title)}</h3>" if title else ""
    if kind == "prose":
        body = "".join(f"<p>{esc(p)}</p>" for p in sec.get("paras", []))
        return f"<div class=\"deep-sec\">{head}{body}</div>"
    if kind == "list":
        tone = sec.get("tone", "")
        cls = f"clean {tone}".strip()
        body = "".join(f"<li>{esc(x)}</li>" for x in sec.get("items", []))
        return f"<div class=\"deep-sec\">{head}<ul class=\"{cls}\">{body}</ul></div>"
    if kind == "steps":
        body = "".join(f"<li>{esc(x)}</li>" for x in sec.get("items", []))
        return f"<div class=\"deep-sec\">{head}<ol class=\"steps\">{body}</ol></div>"
    if kind == "table":
        cols = "".join(f"<th>{esc(h)}</th>" for h in sec.get("head", []))
        rows = "".join(
            "<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>"
            for row in sec.get("rows", []))
        return (f"<div class=\"deep-sec\">{head}<div class=\"table-wrap\"><table>"
                f"<thead><tr>{cols}</tr></thead><tbody>{rows}</tbody></table></div></div>")
    if kind == "cards":
        items = "".join(
            f'<div class="card pad-sm"><div class="card-title">{esc(i.get("title", ""))}</div>'
            f'<div class="card-sub">{esc(i.get("text", ""))}</div></div>'
            for i in sec.get("items", []))
        return f"<div class=\"deep-sec\">{head}<div class=\"grid cols-3\">{items}</div></div>"
    if kind == "two":
        def inner(s):
            if not s:
                return ""
            t = f"<h4>{esc(s.get('title', ''))}</h4>" if s.get("title") else ""
            if s.get("kind") == "steps":
                b = "".join(f"<li>{esc(x)}</li>" for x in s.get("items", []))
                return f"<div>{t}<ol class=\"steps\">{b}</ol></div>"
            b = "".join(f"<li>{esc(x)}</li>" for x in s.get("items", []))
            if b:
                return f"<div>{t}<ul class=\"clean\">{b}</ul></div>"
            return f"<div>{t}{''.join(f'<p>{esc(p)}</p>' for p in s.get('paras', []))}</div>"
        return (f"<div class=\"deep-sec\">{head}<div class=\"two-col\">"
                f"{inner(sec.get('left'))}{inner(sec.get('right'))}</div></div>")
    return ""


def deep_page_html(m, esc):
    doc = load_deep(m["id"])
    if not doc:
        return ""
    secs = "".join(_section(s, esc) for s in doc.get("sections", []))
    lead = f'<p class="lead">{esc(doc["lead"])}</p>' if doc.get("lead") else ""
    return (f'<section class="deep-page" id="deep">'
            f'<h2>{esc(doc.get("title") or m.get("title", ""))}</h2>{lead}{secs}</section>')
