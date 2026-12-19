-- q03. Выборка по прямоугольнику карты  [nogeo]
-- Бизнес-вопрос: Какие записи попадают в окно карты 61.2-63.3 с.ш., 49.3-52.7 в.д. (район Сыктывкар - Емва)?
-- Ожидаемая размерность результата: 14533 строк
-- Параметры (SET VARIABLE): min_lat, max_lat, min_lon, max_lon
-- Особенности: Диапазонные условия по lat и lon, доступен индекс (lat, lon).
SELECT r.id, r.name, r.lat, r.lon
FROM record AS r
WHERE r.lat BETWEEN getvariable('min_lat') AND getvariable('max_lat')
  AND r.lon BETWEEN getvariable('min_lon') AND getvariable('max_lon')
ORDER BY r.id;
