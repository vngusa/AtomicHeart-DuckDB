-- q01. Поиск в радиусе 50 км  [geo]
-- Бизнес-вопрос: Какие записи находятся не дальше 50 км от центра Сыктывкара и как далеко они от него?
-- Ожидаемая размерность результата: 8208 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: Сначала отбор по R-tree (ST_Intersects с прямоугольником, описанным вокруг круга; столбец geom в этом шаге не выбирается, иначе DuckDB не применяет индекс), затем точное расстояние ST_Distance_Sphere от точки, собранной из lat/lon (значения те же, что в geom). Оптимизатор может выбрать Seq Scan при большой выборке.
WITH c AS (
    SELECT r.id, r.name, r.lat, r.lon
    FROM record AS r
    WHERE ST_Intersects(r.geom, ST_MakeEnvelope(getvariable('env_min_lon'), getvariable('env_min_lat'),
                              getvariable('env_max_lon'), getvariable('env_max_lat')))
),
d AS (
    SELECT c.id, c.name, ST_Distance_Sphere(ST_Point(c.lon, c.lat), ST_Point(getvariable('lon0'), getvariable('lat0'))) AS dist_m
    FROM c
)
SELECT d.id, d.name, d.dist_m
FROM d
WHERE d.dist_m <= getvariable('r_m')
ORDER BY d.dist_m, d.id;
