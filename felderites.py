import json, sys
sys.path.insert(0,'.')
import postas
tok=postas.vizugy_token()
h={"Authorization":f"Bearer {tok}","Origin":"https://data.vizugy.hu","Referer":"https://data.vizugy.hu/"}
for t in (11,14):
    r=json.loads(postas.http(f"https://vmservice.vizugy.hu/vraquery/Vra/InternetVmo/{t}/false",headers=h))
    for a in r:
        if (a.get("Mdr") or "").lower().startswith("balaton") or (a.get("Lat") and 46.6<a["Lat"]<47.1 and 17.2<a["Lon"]<18.2):
            print("ST",t,a.get("Tsz"),a.get("Nev"),a.get("Mdr"),a.get("Lat"),a.get("Lon"),a.get("Npt"),a.get("LKV"),a.get("LNV"))
