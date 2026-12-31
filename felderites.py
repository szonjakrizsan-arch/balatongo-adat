import re, urllib.request
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","replace")
html=get("https://data.vizugy.hu/")
srcs=re.findall(r'(?:src|href)="([^"]+\.js)"',html); print(srcs)
s=set()
for x in srcs:
    u=x if x.startswith("http") else "https://data.vizugy.hu/"+x.lstrip("/")
    js=get(u); print(u,len(js))
    for m in re.findall(r'["\'`]([A-Za-z]{2,30}/[A-Za-z]{3,60}(?:/[A-Za-z]{2,40})?)["\'`]',js): s.add(m)
    for m in re.finditer(r'vraquery',js): print("CTX", js[max(0,m.start()-200):m.start()+300].replace("\n"," "))
print(sorted(s))
