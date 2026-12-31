import re, urllib.request, json, sys
sys.path.insert(0,'.')
import postas
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode("utf-8","replace")
js=get("https://data.vizugy.hu/main.a3f96ef0895b2a08.js")
i=js.find("loadStations(t){"); print("LOAD", js[i:i+900])
