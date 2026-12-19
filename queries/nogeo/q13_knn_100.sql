-- q13. 100 ближайших записей (KNN)  [nogeo]
-- Бизнес-вопрос: Какие 100 записей ближе всего к центру Сыктывкара?
-- Ожидаемая размерность результата: 100 строк
-- Параметры (SET VARIABLE): lat0, lon0, n
-- Особенности: Полный просмотр таблицы и Top-N по гаверсинусу (последовательное сканирование ожидаемо).
SELECT r.id, r.name,
       haversine_m(getvariable('lat0'), getvariable('lon0'), r.lat, r.lon) AS dist_m
FROM record AS r
ORDER BY dist_m, r.id
LIMIT CAST(getvariable('n') AS BIGINT);
