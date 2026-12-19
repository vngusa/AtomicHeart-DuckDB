-- q05. Агрегация в радиусе 50 км  [nogeo]
-- Бизнес-вопрос: Сколько записей каждой фракции и каждого типа находится в радиусе 50 км от центра Сыктывкара?
-- Ожидаемая размерность результата: 174 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: Отбор по прямоугольнику lat/lon, затем гаверсинус и группировка.
SELECT f.name AS faction, t.name AS record_type, count(*) AS n
FROM record AS r
JOIN faction AS f ON f.id = r.faction_id
JOIN record_type AS t ON t.id = r.type_id
WHERE r.lat BETWEEN getvariable('env_min_lat') AND getvariable('env_max_lat')
      AND r.lon BETWEEN getvariable('env_min_lon') AND getvariable('env_max_lon')
  AND haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) <= getvariable('r_m')
GROUP BY f.name, t.name
ORDER BY n DESC, faction, record_type;
