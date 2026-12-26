"""Bundle the tracked course pages, site assets, and lab downloads into one HTML file."""

from base64 import b64encode
from collections import Counter
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
from subprocess import check_output
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
INDEX = "index.html"
OUTPUT = ROOT / "linux-fieldnotes-offline.html"
LAB_FILES = ("labs/report-service/report.py", "labs/report-service/requests.tsv")
ID_REFS = ("for", "headers", "list", "aria-labelledby", "aria-describedby", "aria-controls",
           "aria-activedescendant", "aria-details", "aria-errormessage", "aria-flowto", "aria-owns")


class Tags(HTMLParser):
    """Record start tags and offsets so untouched markup is copied verbatim."""

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.tags = []
        self.lines = [0] + [m.end() for m in re.finditer("\n", source)]
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        line, column = self.getpos()
        self.tags.append((self.lines[line - 1] + column, self.get_starttag_text(), tag, dict(attrs)))

    handle_startendtag = handle_starttag


def rewrite(source, path, anchors, files):
    parts = []
    cursor = 0
    for offset, raw, tag, attrs in Tags(source).tags:
        new = attrs.copy()
        if "id" in new:
            new["id"] = anchors[path].get(new["id"], new["id"])
        for attr in ID_REFS:
            if attr in new:
                new[attr] = " ".join(anchors[path].get(key, key) for key in new[attr].split())
        if tag == "a" and new.get("href"):
            link = urlsplit(new["href"])
            if not (link.scheme or link.netloc):
                target = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(link.path))) if link.path else path
                if target in files:
                    new.update(href=files[target], download=posixpath.basename(target))
                else:
                    try:
                        new["href"] = "#" + anchors[target][unquote(link.fragment) or "main"]
                    except KeyError:
                        raise ValueError(f"{path}: unresolved link {new['href']}") from None
        if new != attrs:
            parts.append(source[cursor:offset])
            values = "".join(f' {key}="{escape(value, quote=True)}"' if value is not None else f" {key}"
                             for key, value in new.items())
            parts.append(f"<{tag}{values}{'/>' if raw.endswith('/>') else '>'}")
            cursor = offset + len(raw)
    return "".join(parts) + source[cursor:]


def build():
    names = check_output(["git", "ls-files", "-z", "--", "*.html"], cwd=ROOT).decode().rstrip("\0").split("\0")
    paths = [INDEX] + sorted(set(names) - {INDEX, OUTPUT.name})
    shells, bodies, ids = {}, {}, {}
    for path in paths:
        # shortcut: uses the shared course page shell; update these markers if that shell changes.
        shells[path], body = (ROOT / path).read_text(encoding="utf-8").split('<main id="main">', 1)
        bodies[path], _ = body.rsplit("</main>", 1)
        ids[path] = [attrs["id"] for _, _, _, attrs in Tags(bodies[path]).tags if "id" in attrs]
    counts = Counter(key for keys in ids.values() for key in keys)
    anchors = {}
    for path in paths:
        top = "page-" + path.removesuffix(".html").replace("/", "--")
        anchors[path] = {key: f"{top}--{key}" if counts[key] > 1 else key for key in ids[path]}
        anchors[path]["main"] = top

    files = {path: "data:application/octet-stream;base64," + b64encode((ROOT / path).read_bytes()).decode()
             for path in LAB_FILES}
    shell = rewrite(shells[INDEX], INDEX, anchors, files)
    for asset in ("theme.js", "design-system.css", "objects.css"):
        text = (ROOT / "assets" / asset).read_text(encoding="utf-8")
        if asset.endswith(".css"):
            shell = shell.replace(f'<link rel="stylesheet" href="assets/{asset}">', f"<style>{text}</style>")
        else:
            shell = shell.replace(f'<script src="assets/{asset}"></script>', f"<script>{text}</script>")
    scripts = []
    for asset in ("design-system.js", "objects.js"):
        shell = shell.replace(f'<script src="assets/{asset}" defer></script>', "")
        scripts.append(f"<script>{(ROOT / 'assets' / asset).read_text(encoding='utf-8')}</script>")
    shell = shell.replace("</head>", "<style>.offline-page + .offline-page { border-top: 1px solid var(--line);"
                          " margin-top: 3rem; padding-top: 2rem; }</style></head>")

    articles = []
    for path in paths:
        body = rewrite(bodies[path], path, anchors, files)
        body = re.sub(r"<script>(.*?)</script>", lambda m: '<script>(() => {'
                      'const lesson = document.currentScript.closest("article");\n'
                      + m[1].replace("document.querySelector", "lesson.querySelector") + '\n})();</script>',
                      body, flags=re.S)
        if path != INDEX:
            toc = shells[path].split('<nav id="lesson-menu"', 1)[1].split("</nav>", 1)[0]
            toc = rewrite(f"<nav{toc}</nav>", path, anchors, files)
            body = "<details><summary>On this page</summary>" + toc + "</details>" + body
        else:
            body += '<p><a href="#offline-lab-files">Download the report-service lab files</a></p>'
        articles.append(f'<article class="offline-page" id="{anchors[path]["main"]}">{body}</article>')

    downloads = "".join(f'<p><a href="{url}" download="{posixpath.basename(path)}">{path}</a></p>'
                        for path, url in files.items())
    rendered = (shell + '<main id="main">' + "\n".join(articles)
                + '<section class="chapter" id="offline-lab-files"><h2>Report-service lab files</h2>'
                '<p>Save both files in <code>labs/report-service/</code> under your practice directory.</p>'
                + downloads + "</section></main></div>" + "".join(scripts) + "</body></html>\n")

    tags = Tags(rendered).tags
    all_ids = [attrs["id"] for _, _, _, attrs in tags if "id" in attrs]
    internal = [attrs["href"][1:] for _, _, tag, attrs in tags if tag == "a" and attrs.get("href", "").startswith("#")]
    assert len(all_ids) == len(set(all_ids)), "Duplicate IDs in bundle"
    assert not (set(internal) - set(all_ids)), f"Missing anchors: {set(internal) - set(all_ids)}"
    assert not any("src" in attrs or (tag == "link" and attrs.get("rel") == "stylesheet")
                   for _, _, tag, attrs in tags), "Bundle still loads a separate file"
    OUTPUT.write_text(rendered, encoding="utf-8")
    print(f"{OUTPUT.name}: {len(paths)} pages, {len(internal)} internal links")


if __name__ == "__main__":
    build()
