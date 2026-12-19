-- q14. Маленькое окно карты (селективный bbox)  [nogeo]
-- Бизнес-вопрос: Какие записи попадают в маленькое окно карты 61.6625-61.6775 с.ш., 50.815-50.845 в.д. (центр Сыктывкара)?
-- Ожидаемая размерность результата: 91 строк
-- Параметры (SET VARIABLE): min_lat, max_lat, min_lon, max_lon
-- Особенности: Диапазонные условия по lat и lon, доступен индекс (lat, lon).
SELECT r.id, r.name, r.lat, r.lon
FROM record AS r
WHERE r.lat BETWEEN getvariable('min_lat') AND getvariable('max_lat')
  AND r.lon BETWEEN getvariable('min_lon') AND getvariable('max_lon')
ORDER BY r.id;
