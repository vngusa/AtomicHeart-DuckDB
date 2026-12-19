-- q04. 20 ближайших персонажей фракции  [geo]
-- Бизнес-вопрос: Какие 20 персонажей фракции «Предприятие 3826» ближе всего к центру Сыктывкара?
-- Ожидаемая размерность результата: 20 строк
-- Параметры (SET VARIABLE): lat0, lon0, n, type_name, faction_name
-- Особенности: Фильтр по справочникам и сортировка по расстоянию, пространственный индекс не применяется.
SELECT r.id, r.name, f.name AS faction,
       ST_Distance_Sphere(r.geom, ST_Point(getvariable('lon0'), getvariable('lat0'))) AS dist_m
FROM record AS r
JOIN record_type AS t ON t.id = r.type_id
JOIN faction AS f ON f.id = r.faction_id
WHERE t.name = getvariable('type_name')
  AND f.name = getvariable('faction_name')
ORDER BY dist_m, r.id
LIMIT CAST(getvariable('n') AS BIGINT);
