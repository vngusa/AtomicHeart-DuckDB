-- q10. Радиус + фракция + сортировка + LIMIT  [geo]
-- Бизнес-вопрос: Какие 50 записей фракции «Предприятие 3826» ближе всего к центру Сыктывкара в радиусе 100 км?
-- Ожидаемая размерность результата: 50 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, faction_name, n, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: R-tree по прямоугольнику (шаг c без столбца geom), фильтр по фракции, точное расстояние и сортировка.
WITH c AS (
    SELECT r.id, r.name, r.faction_id, r.lat, r.lon
    FROM record AS r
    WHERE ST_Intersects(r.geom, ST_MakeEnvelope(getvariable('env_min_lon'), getvariable('env_min_lat'),
                              getvariable('env_max_lon'), getvariable('env_max_lat')))
),
d AS (
    SELECT c.id, c.name, c.faction_id, ST_Distance_Sphere(ST_Point(c.lon, c.lat), ST_Point(getvariable('lon0'), getvariable('lat0'))) AS dist_m
    FROM c
)
SELECT d.id, d.name, f.name AS faction, d.dist_m
FROM d
JOIN faction AS f ON f.id = d.faction_id
WHERE f.name = getvariable('faction_name')
  AND d.dist_m <= getvariable('r_m')
ORDER BY d.dist_m, d.id
LIMIT CAST(getvariable('n') AS BIGINT);
