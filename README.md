# Ajánlatkérés-kezelő: CI/CD pipeline példaalkalmazással

Egy kis webalkalmazás, amelyet minden `main` ágra küldött push után automatikusan tesztel,
Docker image-be csomagol és telepít egy GitHub Actions pipeline.

## Mit tud az alkalmazás?

- **Ajánlatkérés:** az ügyfél megadja a nevét, e-mail-címét és a munka leírását.
- **Beérkezett kérések:** a kérések listája állapot szerint szűrhető, és végigvihető az
  új → folyamatban → lezárva úton.

Szabályok: hibás adat nem menthető, állapotot átugrani nem lehet, lezárt kérés nem nyitható újra,
és csak lezárt kérés törölhető.

| Végpont | Feladat | Hibás eset |
|---|---|---|
| `POST /api/requests` | új ajánlatkérés | 422: hibás mező |
| `GET /api/requests?status=uj` | lista, szűrhetően | 422: ismeretlen állapot |
| `PATCH /api/requests/{id}` | állapotváltás | 404, illetve 409: nem megengedett lépés |
| `DELETE /api/requests/{id}` | lezárt kérés törlése | 404, illetve 409: még nincs lezárva |
| `GET /health` | állapot és futó verzió | |

## A pipeline

```
git push (main)
   │
   ▼
1. Teszt      GitHub gépe    ruff + pytest            hiba → itt megáll
   ▼
2. Build      GitHub gépe    Docker image → artifact  címke: a commit azonosítója
   ▼
3. Telepítés  sandbox        új verzió indítása, majd ellenőrzése
   ├─ siker → az új verzió marad
   └─ hiba  → visszaáll az előző verzió, a futás piros
```

A folyamat leírása: [`.github/workflows/pipeline.yml`](.github/workflows/pipeline.yml), a telepítésé:
[`scripts/deploy.ps1`](scripts/deploy.ps1). A telepítés után a szkript a futó alkalmazáson
létrehoz, végigvisz és töröl egy ajánlatkérést, és megnézi, hogy a várt verzió fut-e.

## A sandbox beállítása

Kell hozzá: Windows, futó Docker Desktop, Git, és egy **privát** GitHub-repó. A saját runner a gépen
futtatja a repó kódját, ezért nyilvános repóval nem biztonságos.

1. A repóban: **Settings → Actions → Runners → New self-hosted runner → Windows**.
2. Az oldalon látható parancsokkal töltsd le a runnert, például a `C:\actions-runner` mappába.
3. A `config.cmd` futtatásakor a további címkéknél (labels) ezt add meg: `sandbox`.
   Szolgáltatásként ne telepítsd.
4. Indítsd el: `.\run.cmd`. Amíg az ablak nyitva van, a gép fogadja a telepítéseket.
5. Küldj egy commitot a `main` ágra.

Sikeres futás után az alkalmazás itt érhető el: <http://127.0.0.1:8090>

## Helyi futtatás fejlesztéshez

```
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Ellenőrzés: `.venv\Scripts\ruff check .` és `.venv\Scripts\python -m pytest`

## Kézi telepítés pipeline nélkül

```
docker build --build-arg APP_VERSION=kezi --tag ajanlatkero:kezi .
powershell -ExecutionPolicy Bypass -File scripts\deploy.ps1 -Version kezi
```

## A sandbox eltávolítása

```
docker rm --force ajanlatkero
docker volume rm ajanlatkero-adatok
```

A második parancs a mentett ajánlatkéréseket is törli.

## Ismert korlátok

- Nincs bejelentkezés, ezért az alkalmazás csak a sandbox gépéről érhető el (`127.0.0.1`).
- A telepítés alatt pár másodperc a kiesés, mert a régi verzió leáll, mielőtt az új elindul.
- A visszaállás az alkalmazás verziójára vonatkozik, az adatbázis tartalmára nem.

## Felépítés

```
app/                 az alkalmazás (rules.py: szabályok, database.py: SQLite, main.py: végpontok)
tests/               egység- és integrációs tesztek
scripts/deploy.ps1   telepítés, ellenőrzés, visszaállás
Dockerfile           az image leírása
.github/workflows/   a pipeline
```
