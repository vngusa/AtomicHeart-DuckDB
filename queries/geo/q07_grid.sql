-- q07. Плотность записей по сетке 0.25 градуса  [geo]
-- Бизнес-вопрос: Сколько записей приходится на каждую ячейку сетки 0.25 x 0.25 градуса?
-- Ожидаемая размерность результата: 120 строк
-- Параметры (SET VARIABLE): grid_step
-- Особенности: Координаты достаются из геометрии функциями ST_X и ST_Y.
SELECT CAST(FLOOR(ST_Y(r.geom) / getvariable('grid_step')) AS INTEGER) AS cell_lat,
       CAST(FLOOR(ST_X(r.geom) / getvariable('grid_step')) AS INTEGER) AS cell_lon,
       count(*) AS n
FROM record AS r
GROUP BY cell_lat, cell_lon
ORDER BY n DESC, cell_lat, cell_lon;
