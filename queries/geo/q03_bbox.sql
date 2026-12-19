-- q03. Выборка по прямоугольнику карты  [geo]
-- Бизнес-вопрос: Какие записи попадают в окно карты 61.2-63.3 с.ш., 49.3-52.7 в.д. (район Сыктывкар - Емва)?
-- Ожидаемая размерность результата: 14533 строк
-- Параметры (SET VARIABLE): min_lat, max_lat, min_lon, max_lon
-- Особенности: Ожидается RTREE_INDEX_SCAN по ST_Intersects с константным прямоугольником.
SELECT r.id, r.name, r.lat, r.lon
FROM record AS r
WHERE ST_Intersects(r.geom, ST_MakeEnvelope(getvariable('min_lon'), getvariable('min_lat'),
                              getvariable('max_lon'), getvariable('max_lat')))
ORDER BY r.id;
