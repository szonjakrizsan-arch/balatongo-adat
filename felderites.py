import re, urllib.request
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode("utf-8","replace")
js=get("https://data.vizugy.hu/main.a3f96ef0895b2a08.js")
for k in ["tsz:2888","tsz:2891","tsz:3465","tsz:2886","tsz:2889","tsz:3492","tsz:142300"]:
    i=js.find(k); print("CTX4",k, js[max(0,i-100):i+300].replace("\n"," ") if i>=0 else "-")
i=js.find("getStationsByVmoType"); print("SVC", js[max(0,i-1500):i+300])
