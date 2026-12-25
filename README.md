# balatongo-adat

A BalatonGo app „postaládája”. Egy automatikus feladat (a „postás”) negyedóránként
összegyűjti a balatoni adatokat, és a `balaton.json` fájlba írja. Az app ezt a fájlt olvassa.

| Adat | Forrás |
|---|---|
| Tavi viharjelzés (nyugati, középső, keleti medence) | HungaroMet nyílt adatportál – Adatbázis: Meteorológiai Adattár, HungaroMet Nonprofit Zrt. |
| Vízhőmérséklet (Siófok) | Az adatok az Országos Vízügyi Főigazgatóságtól, mint közfeladatot ellátó szervtől származnak. |
| Vízszint (Balaton átlag) | Az adatok az Országos Vízügyi Főigazgatóságtól, mint közfeladatot ellátó szervtől származnak. |

Az adatok változtatás nélkül, tájékoztató jelleggel szerepelnek. A hivatalos viharjelzés a parti fényjelzés és a met.hu.

Ha egy forrás nem elérhető, az előző jó érték marad, és a `hibak` mező jelzi a problémát.
A fájl csak akkor változik, ha az adat is változott.
