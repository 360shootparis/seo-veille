import json, re, sys, time, urllib.request, urllib.error
from html.parser import HTMLParser
from datetime import datetime, timezone

SITEMAP = "https://360shootparis.fr/sitemap.xml"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr,en;q=0.8", "Accept": "text/html,application/xhtml+xml", "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.geturl(), dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, dict(e.headers or {}), ""
    except Exception as e:
        return 0, url, {}, "ERROR: " + repr(e)

class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title, self.in_title = "", False
        self.desc, self.og_desc, self.robots, self.canonical = [], [], [], []
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title": self.in_title = True
        if tag == "meta":
            n, p = a.get("name", "").lower(), a.get("property", "").lower()
            if n == "description": self.desc.append(a.get("content", "").strip())
            if p == "og:description": self.og_desc.append(a.get("content", "").strip())
            if n == "robots": self.robots.append(a.get("content", "").strip())
        if tag == "link" and a.get("rel", "").lower() == "canonical":
            self.canonical.append(a.get("href", ""))
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
    def handle_data(self, d):
        if self.in_title: self.title += d

def norm(u): return u.rstrip("/")

def main():
    status, _, _, xml = get(SITEMAP)
    locs = re.findall(r"<loc>\s*(.*?)\s*</loc>", xml)
    out = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "sitemap_status": status, "count": len(locs), "pages": []}
    for u in locs:
        tries = 0
        while True:
            tries += 1
            st, final, headers, html = get(u)
            h = Head()
            parse_error = ""
            try: h.feed(html)
            except Exception as e: parse_error = repr(e)
            if h.title.strip() or tries >= 3: break
            time.sleep(10 * tries)
        title = " ".join(h.title.split())
        desc = h.desc[0] if h.desc else ""
        xrobots = headers.get("X-Robots-Tag", "") or headers.get("x-robots-tag", "")
        robots = " ".join(h.robots + [xrobots]).strip()
        issues = []
        if st != 200: issues.append(f"statut {st}")
        if norm(final) != norm(u): issues.append(f"redirection vers {final}")
        if "noindex" in robots.lower(): issues.append("noindex")
        if not title: issues.append("title absent")
        elif len(title) > 60: issues.append(f"title {len(title)} car.")
        if not desc: issues.append("description vide")
        elif len(desc) > 155: issues.append(f"description {len(desc)} car.")
        if html.startswith("ERROR"): issues.append(html[:200])
        out["pages"].append({"url": u, "status": st, "final_url": final, "robots": robots,
            "title": title, "title_len": len(title), "description": desc,
            "description_len": len(desc), "og_description": h.og_desc[0] if h.og_desc else "",
            "canonical": h.canonical[0] if h.canonical else "", "issues": issues,
            "tries": tries, "body_len": len(html), "parse_error": parse_error,
            "server": headers.get("Server", ""),
            "body_start": "" if title else html[:400]})
        time.sleep(2)
    out["with_issues"] = [p["url"] for p in out["pages"] if p["issues"]]
    with open("report.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(locs)} URLs, {len(out['with_issues'])} avec anomalie")

if __name__ == "__main__":
    main()
