-- q07. Плотность записей по сетке 0.25 градуса  [nogeo]
-- Бизнес-вопрос: Сколько записей приходится на каждую ячейку сетки 0.25 x 0.25 градуса?
-- Ожидаемая размерность результата: 120 строк
-- Параметры (SET VARIABLE): grid_step
-- Особенности: Сетка считается по числовым столбцам lat и lon.
SELECT CAST(FLOOR(r.lat / getvariable('grid_step')) AS INTEGER) AS cell_lat,
       CAST(FLOOR(r.lon / getvariable('grid_step')) AS INTEGER) AS cell_lon,
       count(*) AS n
FROM record AS r
GROUP BY cell_lat, cell_lon
ORDER BY n DESC, cell_lat, cell_lon;
