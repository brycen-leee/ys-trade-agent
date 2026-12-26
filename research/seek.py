import re, sys
# usage: python seek.py file.html [start_offset] [length]
path = sys.argv[1]
start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
length = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
raw = open(path, encoding="utf-8", errors="ignore").read()
raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw))
print("TOTAL", len(txt))
print(txt[start:start + length])
