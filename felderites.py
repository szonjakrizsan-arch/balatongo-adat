import re, urllib.request
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode("utf-8","replace")
js=get("https://data.vizugy.hu/main.a3f96ef0895b2a08.js")
for m in set(re.findall(r'https://[^"\'`\s]*MapServer/\d+',js)): print("LAYER",m)
for m in re.finditer(r'(?i)torzsszam|allomas',js):
    print("CTX3", js[max(0,m.start()-150):m.start()+200].replace("\n"," "))
