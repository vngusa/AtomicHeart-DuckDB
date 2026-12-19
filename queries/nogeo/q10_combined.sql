-- q10. Радиус + фракция + сортировка + LIMIT  [nogeo]
-- Бизнес-вопрос: Какие 50 записей фракции «Предприятие 3826» ближе всего к центру Сыктывкара в радиусе 100 км?
-- Ожидаемая размерность результата: 50 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, faction_name, n, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: Прямоугольник lat/lon, фильтр по фракции, гаверсинус и сортировка.
SELECT r.id, r.name, f.name AS faction,
       haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) AS dist_m
FROM record AS r
JOIN faction AS f ON f.id = r.faction_id
WHERE f.name = getvariable('faction_name')
  AND r.lat BETWEEN getvariable('env_min_lat') AND getvariable('env_max_lat')
      AND r.lon BETWEEN getvariable('env_min_lon') AND getvariable('env_max_lon')
  AND haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) <= getvariable('r_m')
ORDER BY dist_m, r.id
LIMIT CAST(getvariable('n') AS BIGINT);
