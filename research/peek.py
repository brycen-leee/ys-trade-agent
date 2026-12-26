import re, sys
path = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 1800
raw = open(path, encoding="utf-8", errors="ignore").read()
raw2 = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
txt = re.sub(r"<[^>]+>", " ", raw2)
txt = re.sub(r"\s+", " ", txt)
print("TEXT len", len(txt))
print(txt[:limit])
if len(sys.argv) > 3 and sys.argv[3] == "json":
    m = re.findall(r'"(engine_code|engineCode|listing|title|name|make|model)"\s*:\s*"([^"]{2,60})"', raw)
    print("JSON fields sample:", m[:20])
