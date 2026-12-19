-- q01. Поиск в радиусе 50 км  [nogeo]
-- Бизнес-вопрос: Какие записи находятся не дальше 50 км от центра Сыктывкара и как далеко они от него?
-- Ожидаемая размерность результата: 8208 строк
-- Параметры (SET VARIABLE): lat0, lon0, r_m, env_min_lon, env_min_lat, env_max_lon, env_max_lat (границы описанного прямоугольника, считаются из lat0, lon0, r_m)
-- Особенности: Отбор по охватывающему прямоугольнику lat/lon (индекс lat/lon), затем формула гаверсинусов.
SELECT d.id, d.name, d.dist_m
FROM (
    SELECT r.id, r.name,
           haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) AS dist_m
    FROM record AS r
    WHERE r.lat BETWEEN getvariable('env_min_lat') AND getvariable('env_max_lat')
      AND r.lon BETWEEN getvariable('env_min_lon') AND getvariable('env_max_lon')
) AS d
WHERE d.dist_m <= getvariable('r_m')
ORDER BY d.dist_m, d.id;
