-- q06. Ближайший населённый пункт для каждой записи  [nogeo]
-- Бизнес-вопрос: Какой населённый пункт ближе всего к каждой записи и сколько до него метров?
-- Ожидаемая размерность результата: 50000 строк
-- Параметры (SET VARIABLE): нет
-- Особенности: То же через гаверсинус.
SELECT r.id AS record_id, n.place_name, n.dist_m
FROM record AS r,
     LATERAL (
         SELECT p.name AS place_name, haversine_m(p.lat, p.lon, r.lat, r.lon) AS dist_m
         FROM place AS p
         ORDER BY dist_m
         LIMIT 1
     ) AS n
ORDER BY r.id;
