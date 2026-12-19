-- q05. Агрегация в радиусе 50 км  [geo]
-- Бизнес-вопрос: Сколько записей каждой фракции и каждого типа находится в радиусе 50 км от центра Сыктывкара?
-- Ожидаемая размерность результата: 174 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: R-tree по описанному прямоугольнику (шаг c без столбца geom), затем точное расстояние и группировка.
WITH c AS (
    SELECT r.faction_id, r.type_id, r.lat, r.lon
    FROM record AS r
    WHERE ST_Intersects(r.geom, ST_MakeEnvelope(getvariable('env_min_lon'), getvariable('env_min_lat'),
                              getvariable('env_max_lon'), getvariable('env_max_lat')))
),
d AS (
    SELECT c.faction_id, c.type_id, ST_Distance_Sphere(ST_Point(c.lon, c.lat), ST_Point(getvariable('lon0'), getvariable('lat0'))) AS dist_m
    FROM c
)
SELECT f.name AS faction, t.name AS record_type, count(*) AS n
FROM d
JOIN faction AS f ON f.id = d.faction_id
JOIN record_type AS t ON t.id = d.type_id
WHERE d.dist_m <= getvariable('r_m')
GROUP BY f.name, t.name
ORDER BY n DESC, faction, record_type;
