import re, urllib.request, json
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode("utf-8","replace")
js=get("https://data.vizugy.hu/main.a3f96ef0895b2a08.js")
for m in sorted(set(re.findall(r'["\'`]([^"\'`\s]*(?:assets/|\.json|geojson|\.csv)[^"\'`\s]*)["\'`]',js)))[:80]: print("ASSET",m)
for m in re.finditer(r'2888|Siófok|Tihany',js): print("CTX2", js[max(0,m.start()-300):m.start()+300].replace("\n"," "))
