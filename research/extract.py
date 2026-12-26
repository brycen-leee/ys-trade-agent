import re, sys, html
from html.parser import HTMLParser

class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.links = []
        self.skip = 0
        self.cur_href = None
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script","style","noscript","svg"):
            self.skip += 1
        if tag == "a" and d.get("href"):
            self.cur_href = d["href"]
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript","svg") and self.skip>0:
            self.skip -= 1
        if tag == "a":
            self.cur_href = None
    def handle_data(self, data):
        if self.skip==0:
            t = data.strip()
            if t: self.text.append(t)
        if self.cur_href and self.skip==0:
            t = data.strip()
            if t: self.links.append((t, self.cur_href))
            self.cur_href = None

def main(path, maxlinks=60):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S|re.I)
    p = P(); p.feed(raw)
    txt = " ".join(p.text)
    txt = re.sub(r"\s+", " ", txt)
    print("### TEXT len", len(txt))
    print(txt[:4500])
    print("### LINKS (dedup, first %d):" % maxlinks)
    seen=set()
    n=0
    for label,href in p.links:
        key=href
        if key in seen: continue
        seen.add(key)
        lab=re.sub(r"\s+"," ",label)[:60]
        print(f"  [{lab}] -> {href[:120]}")
        n+=1
        if n>=maxlinks: break

if __name__=="__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv)>2 else 60)
