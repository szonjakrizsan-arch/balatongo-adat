#!/usr/bin/env python3
"""BalatonGo "postás": összegyűjti a balatoni viharjelzést, vízhőfokot és vízszintet,
és a balaton.json fájlba írja. GitHub Actions futtatja negyedóránként.

Források:
- Viharjelzés: HungaroMet nyílt adatportál (odp.met.hu), irGa fájlok
- Parti mérőállomások (szél, széllökés, léghőmérséklet, siófoki vízhőfok): HungaroMet 10 perces adatok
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
VIZMERCEK = {  # a tavon lévő vízmércék (OVF nyílt adat) – név, szélesség, hosszúság
    SIOFOK: ("Siófok", 46.9073, 18.0448),
    TIHANY: ("Tihany rév", 46.8885, 17.8914),
    BALATONAKALI: ("Balatonakali", 46.8788, 17.7421),
}

HUNGAROMET_10PERC = "https://odp.met.hu/weather/weather_reports/synoptic/hungary/10_minutes/csv/HABP_10M_SYNOP_LATEST.csv.zip"
MET_ALLOMASOK = {  # HungaroMet állomásszám -> név, szélesség, hosszúság
    36100: ("Siófok", 46.9108, 18.0408),
    26422: ("Szántód kikötő", 46.8800, 17.8983),
    26830: ("Balatonszemes kikötő", 46.8153, 17.7675),
    26328: ("Balatonakali", 46.8803, 17.7367),
    26720: ("Balatonlelle", 46.7950, 17.7275),
    26710: ("Fonyód", 46.7492, 17.5525),
    26617: ("Balatonederics", 46.8136, 17.3786),
    26505: ("Keszthely", 46.7356, 17.2386),
    35521: ("Balatonkenese", 47.0250, 18.1281),
}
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


def vizugy_sor(token, kod, allomasok, orak=48):
    """Állomásonként a nem üres mérések időrendben: {állomás: [(utc_str, érték), ...]}"""
    most = datetime.now(timezone.utc)
    torzs = {
        "torzsszamList": allomasok, "adatFajtaKod": kod, "adatTipusKod": 100,
        "startTime": (most - timedelta(hours=orak)).strftime("%Y-%m-%d %H:%M:%S"),
        "endTime": most.strftime("%Y-%m-%d %H:%M:%S"),
        "dataExtFilter": 0, "valueFilter": "Relativ", "amKodFilter": [0],
    }
    valasz = json.loads(http(
        VIZUGY_LEKERDEZES, data=json.dumps(torzs).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "Origin": "https://data.vizugy.hu", "Referer": "https://data.vizugy.hu/"},
    ))
    eredmeny = {}
    for tetel in valasz:
        sor = sorted((x["UTCTime"], float(x["Adat"])) for x in tetel.get("TsItemList", []) if x.get("Adat") is not None)
        if sor:
            eredmeny[tetel["ItemId"]] = sor
    return eredmeny


def utc_ido(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def valtozas_24h(sor):
    """A legutóbbi érték és a kb. 24 órával korábbi érték különbsége (cm), ha van ilyen mérés."""
    utolso_ido, utolso = utc_ido(sor[-1][0]), sor[-1][1]
    cel = utolso_ido - timedelta(hours=24)
    jeloltek = [(abs((utc_ido(t) - cel).total_seconds()), v) for t, v in sor[:-1]]
    if not jeloltek:
        return None
    elteres, regi = min(jeloltek)
    if elteres > 3 * 3600:  # 3 óránál messzebbi mérésből nem számolunk
        return None
    return round(utolso - regi)


def vizmercek(token):
    sorok = vizugy_sor(token, KOD_VIZALLAS, list(VIZMERCEK))
    lista = []
    for tsz, (nev, lat, lon) in VIZMERCEK.items():
        sor = sorok.get(tsz)
        if not sor:
            continue
        ertek = sor[-1][1]
        if not -100 <= ertek <= 200:
            continue
        lista.append({"nev": nev, "lat": lat, "lon": lon, "ertek_cm": ertek,
                      "valtozas_24h_cm": valtozas_24h(sor), "meres_utc": sor[-1][0]})
    if not lista:
        raise ValueError("egyik vízmércéről sincs friss adat")
    return {"allomasok": lista, "forras": FORRAS_OVF}


def szam(x):
    x = x.strip()
    if not x or x == "-999":
        return None
    try:
        v = float(x)
    except ValueError:
        return None
    return None if v <= -999 else v


def met_allomasok():
    z = zipfile.ZipFile(io.BytesIO(http(HUNGAROMET_10PERC)))
    sorok = z.read(z.namelist()[0]).decode("utf-8", "replace").splitlines()
    fej = [h.strip() for h in sorok[0].split(";")]
    idx = {h: i for i, h in enumerate(fej)}
    legutobbi = {}
    for sor in sorok[1:]:
        m = sor.split(";")
        try:
            szam_ = int(m[idx["StationNumber"]])
        except (ValueError, IndexError):
            continue
        if szam_ not in MET_ALLOMASOK:
            continue
        ido = m[idx["Time"]].strip()
        if szam_ in legutobbi and legutobbi[szam_][0] >= ido:
            continue
        legutobbi[szam_] = (ido, m)
    lista = []
    for szam_, (nev, lat, lon) in MET_ALLOMASOK.items():
        if szam_ not in legutobbi:
            continue
        ido, m = legutobbi[szam_]
        g = lambda k: szam(m[idx[k]]) if k in idx and idx[k] < len(m) else None
        leg, fs, fx, fsd, tviz = g("ta"), g("fs"), g("fx"), g("fsd"), g("tviz")
        if leg is not None and not -35 <= leg <= 45: leg = None
        if fs is not None and not 0 <= fs <= 60: fs = None
        if fx is not None and not 0 <= fx <= 80: fx = None
        if tviz is not None and not -1 <= tviz <= 35: tviz = None
        if fsd is not None and not 0 <= fsd <= 360: fsd = None
        if fs is None: fsd = None
        tetel = {
            "nev": nev, "lat": lat, "lon": lon,
            "leg_c": leg,
            "szel_kmh": None if fs is None else round(fs * 3.6),
            "lokes_kmh": None if fx is None else round(fx * 3.6),
            "irany_fok": None if fsd is None else int(fsd),
            "meres_utc": datetime.strptime(ido, "%Y%m%d%H%M").replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if tviz is not None:
            tetel["viz_c"] = tviz
        if any(tetel[k] is not None for k in ("leg_c", "szel_kmh", "lokes_kmh")) or tviz is not None:
            lista.append(tetel)
    if not lista:
        raise ValueError("egyik parti állomásról sincs adat")
    return {"allomasok": lista, "forras": FORRAS_HUNGAROMET}


def vizho(token):
    adatok = vizugy_utolso(token, KOD_VIZHO_FELSZIN, [SIOFOK])
    if SIOFOK not in adatok:
        raise ValueError("Siófokról nincs friss vízhőmérséklet")
    ertek, ido = adatok[SIOFOK]
    if not -1 <= ertek <= 35:
        raise ValueError(f"hihetetlen vízhőmérséklet: {ertek}")
    return {"allomas": ALLOMAS_NEV[SIOFOK], "ertek_c": ertek, "meres_utc": ido, "forras": FORRAS_OVF}


def vizszint(token):
    sorok = vizugy_sor(token, KOD_VIZALLAS, [BALATON_ATLAG, SIOFOK], orak=60)
    for allomas in (BALATON_ATLAG, SIOFOK):  # a Balaton átlag az elsődleges
        if allomas in sorok:
            ido, ertek = sorok[allomas][-1]
            if not -100 <= ertek <= 200:
                raise ValueError(f"hihetetlen vízállás: {ertek}")
            return {"allomas": ALLOMAS_NEV[allomas], "ertek_cm": ertek, "meres_utc": ido,
                    "valtozas_24h_cm": valtozas_24h(sorok[allomas]), "forras": FORRAS_OVF}
    raise ValueError("nincs friss vízállás")


def main():
    most = datetime.now(timezone.utc)
    try:
        with open(KIMENET, encoding="utf-8") as f:
            regi = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        regi = {}

    uj = {
        "leiras": "BalatonGo – balatoni viharjelzés, vízhőmérséklet, vízszint, parti szél- és hőmérsékletmérések. Automatikusan frissül.",
        "viharjelzes": regi.get("viharjelzes"),
        "vizho": regi.get("vizho"),
        "vizszint": regi.get("vizszint"),
        "vizmercek": regi.get("vizmercek"),
        "parti_allomasok": regi.get("parti_allomasok"),
        "hibak": [],
    }

    try:
        uj["viharjelzes"] = viharjelzes()
    except Exception as e:
        uj["hibak"].append(f"viharjelzés: {e}")

    try:
        uj["parti_allomasok"] = met_allomasok()
    except Exception as e:
        uj["hibak"].append(f"parti állomások: {e}")

    token = None
    try:
        token = vizugy_token()
        if not token:
            raise ValueError("üres token")
    except Exception as e:
        uj["hibak"].append(f"vízügy belépés: {e}")

    if token:
        for kulcs, fv in (("vizho", vizho), ("vizszint", vizszint), ("vizmercek", vizmercek)):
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
