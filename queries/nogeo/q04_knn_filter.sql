-- q04. 20 ближайших персонажей фракции  [nogeo]
-- Бизнес-вопрос: Какие 20 персонажей фракции «Предприятие 3826» ближе всего к центру Сыктывкара?
-- Ожидаемая размерность результата: 20 строк
-- Параметры (SET VARIABLE): lat0, lon0, n, type_name, faction_name
-- Особенности: Фильтр по справочникам и сортировка по гаверсинусу.
SELECT r.id, r.name, f.name AS faction,
       haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) AS dist_m
FROM record AS r
JOIN record_type AS t ON t.id = r.type_id
JOIN faction AS f ON f.id = r.faction_id
WHERE t.name = getvariable('type_name')
  AND f.name = getvariable('faction_name')
ORDER BY dist_m, r.id
LIMIT CAST(getvariable('n') AS BIGINT);
