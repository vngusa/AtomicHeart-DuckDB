-- q08. Топ-10 населённых пунктов по числу записей  [nogeo]
-- Бизнес-вопрос: В каких 10 населённых пунктах больше всего записей?
-- Ожидаемая размерность результата: 10 строк
-- Параметры (SET VARIABLE): top_n
-- Особенности: Запрос не использует координат, текст одинаков в обоих вариантах.
SELECT s.place, s.n, RANK() OVER (ORDER BY s.n DESC) AS rnk
FROM (
    SELECT p.name AS place, count(*) AS n
    FROM record AS r
    JOIN place AS p ON p.id = r.place_id
    GROUP BY p.id, p.name
) AS s
ORDER BY s.n DESC, s.place
LIMIT CAST(getvariable('top_n') AS BIGINT);
