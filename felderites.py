import re, urllib.request, json, sys
UA={"User-Agent":"BalatonGo-felderites/1.0"}
def get(u,h=None):
    r=urllib.request.Request(u,headers={**UA,**(h or {})}); return urllib.request.urlopen(r,timeout=40).read()
print("== data.vizugy.hu endpointok")
try:
    html=get("https://data.vizugy.hu/").decode("utf-8","replace")
    srcs=re.findall(r'src="([^"]+\.js)"',html)
    found=set()
    for s in srcs:
        u=s if s.startswith("http") else "https://data.vizugy.hu/"+s.lstrip("/")
        try: js=get(u).decode("utf-8","replace")
        except Exception as e: print("hiba",u,e); continue
        for m in re.findall(r'["\'`]([^"\'`]*(?:vraquery|AuthApi|/api/)[^"\'`]*)["\'`]',js): found.add(m[:160])
        for m in re.findall(r'["\'`](/?(?:TS|Allomas|Station|Torzs|Meta|Lista|List)[A-Za-z/]{2,60})["\'`]',js): found.add(m)
    for f in sorted(found): print(f)
except Exception as e: print("hiba",e)
print("== HungaroMet 10 perces lista")
try:
    t=get("https://odp.met.hu/weather/weather_reports/synoptic/hungary/10_minutes/csv/").decode("utf-8","replace")
    names=re.findall(r'href="([^"]+)"',t); print(names[:5], names[-5:], len(names))
    last=[n for n in names if n.endswith(".zip") or n.endswith(".csv")][-1]
    import zipfile,io
    raw=get("https://odp.met.hu/weather/weather_reports/synoptic/hungary/10_minutes/csv/"+last)
    if last.endswith(".zip"):
        z=zipfile.ZipFile(io.BytesIO(raw)); raw=z.read(z.namelist()[0])
    txt=raw.decode("utf-8","replace").splitlines()
    print("\n".join(txt[:6]))
    for l in txt:
        if re.search(r'Balaton|Siófok|Keszthely|Fonyód|Tihany|Kenese|Szántód|Zamárdi|Révfülöp|Badacsony|Sió',l): print(l)
except Exception as e: print("hiba",e)
