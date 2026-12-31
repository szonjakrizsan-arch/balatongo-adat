import json, sys
sys.path.insert(0,'.')
import postas
from datetime import datetime, timedelta, timezone
tok=postas.vizugy_token()
ids=list(range(2860,2930))+list(range(3440,3500))+list(range(142290,142315))+list(range(1500,1520))
def q(kod, allomasok):
    most=datetime.now(timezone.utc)
    t={"torzsszamList":allomasok,"adatFajtaKod":kod,"adatTipusKod":100,
       "startTime":(most-timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S"),"endTime":most.strftime("%Y-%m-%d %H:%M:%S"),
       "dataExtFilter":0,"valueFilter":"Relativ","amKodFilter":[0]}
    return json.loads(postas.http(postas.VIZUGY_LEKERDEZES,data=json.dumps(t).encode(),headers={"Authorization":f"Bearer {tok}","Content-Type":"application/json","Origin":"https://data.vizugy.hu","Referer":"https://data.vizugy.hu/"}))
first=True
for kod in (68,85,1,2,3,10,20,30,40,50,60,61,62,63,64,65,66,67,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,86,87,88,89,90):
    try: r=q(kod,ids)
    except Exception as e: print(kod,"hiba",e); continue
    for t in r:
        if first: print("KULCSOK",{k:v for k,v in t.items() if k!="TsItemList"}); first=False
        sor=[x for x in t.get("TsItemList",[]) if x.get("Adat") is not None]
        if sor:
            u=max(sor,key=lambda x:x["UTCTime"])
            print(kod, t.get("ItemId"), {k:v for k,v in t.items() if k not in("TsItemList",)} , u["Adat"], u["UTCTime"], len(sor))
