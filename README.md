# Atomic Heart: догенерация до 50 000 записей, 3НФ и сравнение geo / nogeo в DuckDB

Практическое задание, ГАПОУ «СТЭК». Студент: Глушко Иван Олегович, группа ИС-41.
Преподаватель: Кирпичев Алексей Николаевич.

| | |
|---|---|
| Выданный датасет | Atomic Heart (CSV, 260 исходных записей, 26 населённых пунктов Республики Коми) |
| Выданная СУБД | DuckDB + расширение `spatial` |
| Версия DuckDB | 2.0.1 (зафиксирована в `results/environment.json`) |
| Seed генерации | **42** (`--seed 42`, по умолчанию) |

## Структура

```
ddl/geo_schema.sql, nogeo_schema.sql   схемы 3НФ (geo: GEOMETRY + R-tree, nogeo: lat/lon + индексы)
generator/generate.py                  догенерация до 50 000 записей
generator/gigaChat_client.py           клиент GigaChat (ключ из переменной окружения)
generator/text_pools.py                запросы к GigaChat и запасные шаблоны
generator/validate.py                  проверка CSV (ID, bounds, FK, >=100 записей на НП)
data/records.csv, reference.csv        итоговые данные (+ place, image, municipality, record_ability)
queries/geo, queries/nogeo             15 запросов в двух вариантах
scripts/                               загрузка в БД, замеры, ER, отчёт
results/measurements.csv, plans/       результаты замеров и планы EXPLAIN
report.pdf                             отчёт
```

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows PowerShell; в Linux/macOS: source .venv/bin/activate
pip install -r generator/requirements.txt

# ключ GigaChat (в репозиторий не попадает: .env в .gitignore)
copy .env.example .env            # и вписать GIGACHAT_CREDENTIALS
# для API нужен корневой сертификат Минцифры (GIGACHAT_CA_BUNDLE в .env)

python scripts/run_all.py         # генерация -> проверка -> загрузка -> замеры -> ER -> report.pdf
```

Без ключа генератор берёт офлайн-шаблоны и предупреждает об этом; для сдачи нужен запуск с ключом
(тексты из GigaChat кэшируются в `data/text_pool.json`, повторный запуск использует кэш и даёт тот же `records.csv`).

По шагам:

```bash
python generator/generate.py --text-source gigachat   # или offline / cache
python generator/validate.py
python scripts/expected_counts.py   # эталонные числа строк (numpy), нужны для сверки запросов
python scripts/load_db.py           # db/dataset_geo.duckdb и db/dataset_nogeo.duckdb
python scripts/run_benchmark.py     # results/measurements.csv, results/plans/
python scripts/make_er.py
python scripts/build_report.py      # report.pdf (числа берутся из results/)
```

### Расширение spatial

Загружается в `ddl/geo_schema.sql` командами `INSTALL spatial; LOAD spatial;` (нужен интернет при первом запуске).
В `scripts/dbutil.py` при каждом подключении к geo-базе выполняется `LOAD spatial`.

## Что генерируется и чем

* Программно (seed 42): ID (`AH-261` … `AH-50000`), типы, категории, фракции, опасность, число записей по НП,
  **координаты** = центр НП + нормальный сдвиг, σ для каждого НП из диапазона 0,03–0,08°, отсечение по 3σ и по bounds.
* GigaChat: названия, описания, категории, способности, подфракции. Координаты GigaChat не получает.
* 260 исходных записей переносятся без изменений.
* bounds: в исходном CSV их нет, взят прямоугольник Коми 59,20–68,50 с.ш., 45,40–66,50 в.д. (`data/meta.json`).

## Настройки DuckDB, влияющие на производительность

Одинаковые для geo и nogeo (`scripts/common.py`): `threads = 4`, `memory_limit = 2GB`. Остальное по умолчанию.
Кэш ОС не сбрасывался; отдельный запуск выполнялся на новом соединении, поэтому он не является полноценным холодным запуском. Замеры: 2 прогрева + 5 измерений, min/median/max.

## Запросы

15 запросов (`q01`–`q15`; обязательные 10 пунктов задания + варианты радиуса 10/100 км и KNN 100).
В начале каждого файла указаны бизнес-вопрос, ожидаемая размерность и параметры. Параметры одинаковы в geo и nogeo
(`queries/manifest.json`), задаются через `SET VARIABLE`, запрос выполняется как `PREPARE` / `EXECUTE`.

* Радиус: R-tree по `ST_Intersects` с описанным прямоугольником + точный `ST_Distance_Sphere`.
* KNN: `ORDER BY ST_Distance_Sphere(...) LIMIT N`; индекс в DuckDB для этого не используется.
* nogeo: прямоугольник по `lat`/`lon` + гаверсинус (макрос `haversine_m` в DDL).
* q09: в geo полигоны зон (диаграмма Вороного по 26 НП), в nogeo — только их bbox (приближение).

Число строк каждого запроса сверяется с независимым расчётом на numpy.
