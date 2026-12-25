#!/usr/bin/env python3
"""BalatonGo "postás": összegyűjti a balatoni viharjelzést, vízhőfokot és vízszintet,
és a balaton.json fájlba írja. GitHub Actions futtatja negyedóránként.

Források:
- Viharjelzés: HungaroMet nyílt adatportál (odp.met.hu), irGa fájlok
- Vízhőfok, vízszint: OVF data.vizugy.hu portál lekérdező szolgáltatása

Ha egy forrás nem válaszol vagy hihetetlen adatot ad, a fájlban az előző jó érték marad,
és a "hibak" mezőbe kerül egy rövid megjegyzés. Csak a Python beépített moduljait használja.
"""
import io
import json
import re
import sys
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

KIMENET = "balaton.json"
BUDAPEST = ZoneInfo("Europe/Budapest")
UA = "BalatonGo-adatgyujto/1.0 (+https://github.com/szonjakrizsan-arch/balatongo-adat)"

HUNGAROMET_LISTA = "https://odp.met.hu/weather/warnings/irGa/txt/"
VIZUGY_TOKEN = "https://data.vizugy.hu/AuthApi/auth/token"
VIZUGY_LEKERDEZES = "https://vmservice.vizugy.hu/vraquery/TS/TsShortList"

FORRAS_HUNGAROMET = "Adatbázis: Meteorológiai Adattár, HungaroMet Nonprofit Zrt."
FORRAS_OVF = "Az adatok az Országos Vízügyi Főigazgatóságtól, mint közfeladatot ellátó szervtől származnak."

SIOFOK, TIHANY, BALATON_ATLAG, BALATONAKALI = 2888, 2891, 142300, 3465
ALLOMAS_NEV = {SIOFOK: "Siófok", TIHANY: "Tihany rév", BALATON_ATLAG: "Balaton átlag", BALATONAKALI: "Balatonakali"}
KOD_VIZHO_FELSZIN = 85
KOD_VIZALLAS = 68


def http(url, data=None, headers=None, timeout=30):
    h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def szezonban(most):
    """A tavi viharjelző szolgálat április 1. és október 31. között működik."""
    helyi = most.astimezone(BUDAPEST)
    return 4 <= helyi.month <= 10


# ---------- Viharjelzés (HungaroMet) ----------
def viharjelzes():
    lista = http(HUNGAROMET_LISTA).decode("utf-8", "replace")
    fajlok = sorted(set(re.findall(r"irGa\d{8}_\d{4}\.txt\.zip", lista)))
    if not fajlok:
        raise ValueError("nincs irGa fájl a listában")
    nev = fajlok[-1]
    z = zipfile.ZipFile(io.BytesIO(http(HUNGAROMET_LISTA + nev)))
    nyers = z.read(z.namelist()[0])
    try:
        szoveg = nyers.decode("utf-8")
    except UnicodeDecodeError:
        szoveg = nyers.decode("iso-8859-2")

    m = re.search(r"BNY:(\d)\s*,\s*BC:(\d)\s*,\s*BK:(\d)", szoveg)
    if not m:
        raise ValueError("nem található BNY/BC/BK sor")
    nyugati, kozepso, keleti = (int(x) for x in m.groups())
    for v in (nyugati, kozepso, keleti):
        if v not in (0, 1, 2):
            raise ValueError(f"érvénytelen fokozat: {v}")

    kiadva = None
    k = re.search(r"Kiadva:\s*(.+)", szoveg)
    if k:
        try:
            # pl. "Sat Oct 31 23:35:37 GMT 2026"
            kiadva = datetime.strptime(k.group(1).strip(), "%a %b %d %H:%M:%S %Z %Y").replace(tzinfo=timezone.utc)
        except ValueError:
            try:
                kiadva = parsedate_to_datetime(k.group(1).strip())
            except Exception:
                kiadva = None
    return {
        "medencek": {"nyugati": nyugati, "kozepso": kozepso, "keleti": keleti},
        "kiadva_utc": iso(kiadva) if kiadva else None,
        "fajl": nev,
        "forras": FORRAS_HUNGAROMET,
    }


# ---------- Vízügy (OVF) ----------
def vizugy_token():
    nyers = http(VIZUGY_TOKEN, headers={"Referer": "https://data.vizugy.hu/"}).decode("utf-8").strip()
    try:
        j = json.loads(nyers)
    except json.JSONDecodeError:
        return nyers
    if isinstance(j, str):
        return j
    return j.get("access_token") or j.get("token") or j.get("accessToken")


def vizugy_utolso(token, kod, allomasok):
    """Állomásonként a legfrissebb nem üres mérés az elmúlt 48 órából."""
    most = datetime.now(timezone.utc)
    torzs = {
        "torzsszamList": allomasok,
        "adatFajtaKod": kod,
        "adatTipusKod": 100,
        "startTime": (most - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S"),
        "endTime": most.strftime("%Y-%m-%d %H:%M:%S"),
        "dataExtFilter": 0,
        "valueFilter": "Relativ",
        "amKodFilter": [0],
    }
    valasz = json.loads(http(
        VIZUGY_LEKERDEZES,
        data=json.dumps(torzs).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Origin": "https://data.vizugy.hu",
            "Referer": "https://data.vizugy.hu/",
        },
    ))
    eredmeny = {}
    for tetel in valasz:
        sor = [x for x in tetel.get("TsItemList", []) if x.get("Adat") is not None]
        if sor:
            utolso = max(sor, key=lambda x: x["UTCTime"])
            eredmeny[tetel["ItemId"]] = (float(utolso["Adat"]), utolso["UTCTime"])
    return eredmeny


def vizho(token):
    adatok = vizugy_utolso(token, KOD_VIZHO_FELSZIN, [SIOFOK])
    if SIOFOK not in adatok:
        raise ValueError("Siófokról nincs friss vízhőmérséklet")
    ertek, ido = adatok[SIOFOK]
    if not -1 <= ertek <= 35:
        raise ValueError(f"hihetetlen vízhőmérséklet: {ertek}")
    return {"allomas": ALLOMAS_NEV[SIOFOK], "ertek_c": ertek, "meres_utc": ido, "forras": FORRAS_OVF}


def vizszint(token):
    adatok = vizugy_utolso(token, KOD_VIZALLAS, [BALATON_ATLAG, SIOFOK])
    for allomas in (BALATON_ATLAG, SIOFOK):  # a Balaton átlag az elsődleges
        if allomas in adatok:
            ertek, ido = adatok[allomas]
            if not -100 <= ertek <= 200:
                raise ValueError(f"hihetetlen vízállás: {ertek}")
            return {"allomas": ALLOMAS_NEV[allomas], "ertek_cm": ertek, "meres_utc": ido, "forras": FORRAS_OVF}
    raise ValueError("nincs friss vízállás")


def main():
    most = datetime.now(timezone.utc)
    try:
        with open(KIMENET, encoding="utf-8") as f:
            regi = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        regi = {}

    uj = {
        "leiras": "BalatonGo – balatoni viharjelzés, vízhőmérséklet és vízszint. Automatikusan frissül.",
        "viharjelzes": regi.get("viharjelzes"),
        "vizho": regi.get("vizho"),
        "vizszint": regi.get("vizszint"),
        "hibak": [],
    }

    try:
        uj["viharjelzes"] = viharjelzes()
    except Exception as e:
        uj["hibak"].append(f"viharjelzés: {e}")

    token = None
    try:
        token = vizugy_token()
        if not token:
            raise ValueError("üres token")
    except Exception as e:
        uj["hibak"].append(f"vízügy belépés: {e}")

    if token:
        for kulcs, fv in (("vizho", vizho), ("vizszint", vizszint)):
            try:
                uj[kulcs] = fv(token)
            except Exception as e:
                uj["hibak"].append(f"{kulcs}: {e}")

    if uj["viharjelzes"] is not None:
        uj["viharjelzes"]["szezonban"] = szezonban(most)

    # Csak akkor írunk, ha az adat ténylegesen változott, így nem keletkezik felesleges mentés.
    def tartalom(d):
        return {k: v for k, v in d.items() if k != "frissitve_utc"}

    if tartalom(uj) == tartalom(regi):
        print("Nincs változás.")
        return 0
    uj["frissitve_utc"] = iso(most)
    with open(KIMENET, "w", encoding="utf-8") as f:
        json.dump(uj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(uj, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
