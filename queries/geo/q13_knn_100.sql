-- q13. 100 ближайших записей (KNN)  [geo]
-- Бизнес-вопрос: Какие 100 записей ближе всего к центру Сыктывкара?
-- Ожидаемая размерность результата: 100 строк
-- Параметры (SET VARIABLE): lat0, lon0, n
-- Особенности: Индекс для KNN в DuckDB spatial не используется: полный просмотр таблицы и Top-N по расстоянию.
SELECT r.id, r.name,
       ST_Distance_Sphere(r.geom, ST_Point(getvariable('lon0'), getvariable('lat0'))) AS dist_m
FROM record AS r
ORDER BY dist_m, r.id
LIMIT CAST(getvariable('n') AS BIGINT);
