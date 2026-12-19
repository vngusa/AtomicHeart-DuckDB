-- q14. Маленькое окно карты (селективный bbox)  [geo]
-- Бизнес-вопрос: Какие записи попадают в маленькое окно карты 61.6625-61.6775 с.ш., 50.815-50.845 в.д. (центр Сыктывкара)?
-- Ожидаемая размерность результата: 91 строк
-- Параметры (SET VARIABLE): min_lat, max_lat, min_lon, max_lon
-- Особенности: Ожидается RTREE_INDEX_SCAN по ST_Intersects с константным прямоугольником.
SELECT r.id, r.name, r.lat, r.lon
FROM record AS r
WHERE ST_Intersects(r.geom, ST_MakeEnvelope(getvariable('min_lon'), getvariable('min_lat'),
                              getvariable('max_lon'), getvariable('max_lat')))
ORDER BY r.id;
