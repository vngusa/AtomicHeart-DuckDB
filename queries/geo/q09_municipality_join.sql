-- q09. Подсчёт записей по муниципальным зонам  [geo]
-- Бизнес-вопрос: Сколько записей попадает в каждую муниципальную зону?
-- Ожидаемая размерность результата: 26 строк
-- Параметры (SET VARIABLE): нет
-- Особенности: Соединение по ST_Contains (полигоны зон из диаграммы Вороного по 26 НП).
SELECT m.name AS municipality, count(r.id) AS n
FROM municipality AS m
LEFT JOIN record AS r ON ST_Contains(m.geom, r.geom)
GROUP BY m.id, m.name
ORDER BY n DESC, municipality;
