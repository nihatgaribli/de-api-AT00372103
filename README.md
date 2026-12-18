# de-api — Öz API-m: hava keyfiyyəti stansiyaları

Python ilə Data Mühəndisliyi · AzTU · M656a4 · Nihat Garibli (AT00372103)

5 şəhərdəki (Bakı, Sumqayıt, Gəncə, Lənkəran, Şəki) stansiyaların saatlıq **PM2.5**, **temperatur** və **rütubət** ölçülərini verən REST API. Məlumat SQLite-dadır və bütün hesablamaları SQL edir. Həftə 4-də başqasının etibarsız API-sindən məlumat çəkirdik, bu dəfə API-ni özüm yazmışam.

## İşə salmaq

```powershell
pip install -r requirements.txt
python scripts/seed.py                       # data/air.db: 5 stansiya, 2520 ölçü (seed 372103)
uvicorn app.main:app --port 8000             # Swagger UI: http://localhost:8000/docs
python scripts/client_demo.py read           # ayrı terminalda: GET sorğuları
python scripts/client_demo.py write          # POST / PUT / PATCH / DELETE və xəta kodları
python -m pytest -v                          # 14 test
```

Yazma sorğuları üçün `X-API-Key: dev-key-372103` başlığı lazımdır (`$env:API_KEY` ilə dəyişmək olar).

## Endpoint-lər

| Metod | Yol | Nə edir |
|---|---|---|
| GET | `/health` | server və baza işləyirmi, neçə ölçü var |
| GET | `/stations?city=` | stansiyalar |
| GET | `/stations/{id}` | bir stansiya (yoxdursa 404) |
| POST | `/stations` 🔑 | yeni stansiya (kod təkrarlanırsa 409) |
| GET | `/readings?station_id=&sensor=&from=&to=&limit=&offset=&order=` | filtr + səhifələmə (`total`, `next_offset`) |
| GET | `/readings/{id}` | bir ölçü |
| POST | `/readings` 🔑 | ciddi əlavə: eyni (stansiya, sensor, vaxt) ikinci dəfə gələrsə 409 |
| PUT | `/readings` 🔑 | **idempotent upsert**: yenidirsə 201, artıq varsa 200, nəticədə həmişə bir sətir qalır |
| PATCH | `/readings/{id}` 🔑 | dəyəri dəyişir (aralıq yoxlanır) |
| DELETE | `/readings/{id}` 🔑 | silir (204) |
| GET | `/stats/daily?sensor=&station_id=&from=&to=` | stansiya × gün: `COUNT`, `AVG`, `MIN`, `MAX`, PM2.5 üçün limitdən (35 µg/m³) yuxarı saatlar |
| GET | `/stats/ranking?sensor=` | şəhərlərin orta dəyərə görə sıralaması (`RANK() OVER`) |

🔑 = `X-API-Key` tələb olunur. Səhv parametr və ya body göndəriləndə 422 qaytarılır.

| Fayl | Nə edir |
|---|---|
| `sql/schema.sql` | cədvəllər, `CHECK`-lər, `UNIQUE (station_id, sensor, measured_at)`, indeks |
| `app/main.py` | FastAPI endpoint-ləri; bütün SQL `?` parametrlərlədir |
| `app/models.py` | Pydantic yoxlaması: sensor növü, dəyər aralığı, vaxt UTC-yə çevrilir |
| `app/config.py` | baza yolu, API açarı, səhifə ölçüsü, PM2.5 limiti |
| `scripts/seed.py` | bazanı sıfırdan qurur (deterministik, seed 372103) |
| `scripts/client_demo.py` | API-ni HTTP üzərindən `requests` ilə çağırır |
| `tests/test_api.py` | 14 test, hər biri müvəqqəti bazada işləyir |
| `show.ps1` | ekran görüntüsü üçün `whoami`, `date` və ID ilə çıxış |
