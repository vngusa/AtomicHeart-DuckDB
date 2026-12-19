-- q09. Подсчёт записей по муниципальным зонам  [nogeo]
-- Бизнес-вопрос: Сколько записей попадает в каждую муниципальную зону?
-- Ожидаемая размерность результата: 26 строк
-- Параметры (SET VARIABLE): нет
-- Особенности: Соединение по охватывающему прямоугольнику зоны: приближение, прямоугольники пересекаются, поэтому одна запись может попасть в несколько зон.
SELECT m.name AS municipality, count(r.id) AS n
FROM municipality AS m
LEFT JOIN record AS r ON r.lat BETWEEN m.min_lat AND m.max_lat
                       AND r.lon BETWEEN m.min_lon AND m.max_lon
GROUP BY m.id, m.name
ORDER BY n DESC, municipality;
