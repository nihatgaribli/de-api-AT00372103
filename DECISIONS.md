# Qərar jurnalı (ID 372103)

**Ad, soyad:** Nihat Garibli · **Qrup:** M656a4 · **Tələbə ID:** AT00372103

## 1. Framework: FastAPI
- **Rədd edilən alternativ:** Flask.
- **Səbəb:** FastAPI tipləri (Pydantic) birbaşa yoxlayır, yəni səhv body göndəriləndə 422-ni özü qaytarır. Swagger UI (`/docs`) avtomatik yaranır, ona görə API-ni brauzerdən yoxlamaq olur.

## 2. Baza: SQLite + xam SQL (`sqlite3`), ORM yoxdur
- **Rədd edilən alternativlər:** SQLAlchemy ORM və ya DuckDB.
- **Səbəb:** SQLite fayl şəklindədir və server tələb etmir. Sətir-sətir yazmaq (OLTP) üçün uyğundur, DuckDB isə analitika üçün nəzərdə tutulub. Xam SQL-də sorğunu (`GROUP BY`, `RANK() OVER`) özüm yazıram və izah edə bilirəm. Bütün dəyərlər `?` ilə ötürülür, ona görə SQL injection mümkün deyil. Bunu test də yoxlayır.

## 3. İdempotentlik: `PUT /readings` = `ON CONFLICT ... DO UPDATE`, `POST` isə ciddi (409)
- **Rədd edilən alternativ:** yalnız `POST`, dublikatlara icazə verməklə.
- **Səbəb:** klient (məsələn, Həftə 4-dəki retry-li pipeline) eyni ölçünü təkrar göndərə bilər. `UNIQUE (station_id, sensor, measured_at)` dublikatı baza səviyyəsində qadağan edir. `PUT` neçə dəfə göndərilsə də yalnız bir sətir qalır (test: 201 → 200 → 200, sətir sayı +1). Yeni yazı əlavə etmək istəyən klient üçün isə `POST` təkrarı 409 ilə açıq şəkildə bildirir.

## 4. Səhifələmə: `limit` / `offset` + `total` və `next_offset`
- **Rədd edilən alternativ:** cursor (keyset) səhifələmə.
- **Səbəb:** 2520 sətirdə offset sürətlidir və klient üçün ən sadə üsuldur. Sıralama `measured_at, reading_id` üzrə sabitdir, ona görə səhifələr bir-birini təkrarlamır (test bütün səhifələri gəzir: 48 unikal id). `limit` ən çox 500 ola bilər.

## 5. Vaxt UTC mətn kimi saxlanır (`2026-12-08T10:00:00Z`)
- **Səbəb:** SQLite-ın ayrıca tarix tipi yoxdur. Eyni formatlı UTC mətndə əlifba sırası zaman sırası ilə üst-üstə düşür, ona görə `>=` / `<` filtrləri və indeks düzgün işləyir. `+04:00` (Bakı vaxtı) ilə gələn vaxt UTC-yə çevrilir (test: 14:00+04 → 10:00Z).

## 6. Yazma əməliyyatları API açarı ilə qorunur
- **Səbəb:** oxumaq hamıya açıqdır, amma məlumatı dəyişmək yox. Açar koddadır, çünki bu, dərs layihəsidir; real sistemdə yalnız mühit dəyişənindən (`API_KEY`) götürülərdi.
