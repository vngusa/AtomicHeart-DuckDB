-- q06. Ближайший населённый пункт для каждой записи  [geo]
-- Бизнес-вопрос: Какой населённый пункт ближе всего к каждой записи и сколько до него метров?
-- Ожидаемая размерность результата: 50000 строк
-- Параметры (SET VARIABLE): нет
-- Особенности: Декартово произведение записей и 26 НП с выбором минимума (lateral), индекс не нужен.
SELECT r.id AS record_id, n.place_name, n.dist_m
FROM record AS r,
     LATERAL (
         SELECT p.name AS place_name, ST_Distance_Sphere(p.geom, r.geom) AS dist_m
         FROM place AS p
         ORDER BY dist_m
         LIMIT 1
     ) AS n
ORDER BY r.id;
