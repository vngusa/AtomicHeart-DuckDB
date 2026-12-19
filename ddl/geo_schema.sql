-- =====================================================================
-- dataset_geo: DuckDB + расширение spatial, схема в 3НФ
-- Файл выполняется скриптом scripts/load_db.py в два этапа:
--   1) всё до маркера @@INDEXES (таблицы и ограничения), затем загрузка данных;
--   2) всё после маркера (индексы), затем ANALYZE.
-- Границы в CHECK: охватывающий прямоугольник Республики Коми (см. README).
-- =====================================================================
INSTALL spatial;
LOAD spatial;

-- ---------- справочники ----------
CREATE TABLE record_type (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE category (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE faction (
    id         INTEGER PRIMARY KEY,
    name       VARCHAR NOT NULL UNIQUE,
    parent_id  INTEGER REFERENCES faction (id)
);

CREATE TABLE appearance (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE ability (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE image (
    id          INTEGER PRIMARY KEY,
    filename    VARCHAR NOT NULL,
    source_url  VARCHAR NOT NULL UNIQUE
);

-- ---------- населённые пункты (geom: POINT, порядок координат lon/lat) ----------
CREATE TABLE place (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE,
    lat   DOUBLE NOT NULL CHECK (lat BETWEEN 59.20 AND 68.50),
    lon   DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50),
    geom  GEOMETRY NOT NULL
);

-- ---------- условные муниципальные зоны (полигоны) ----------
CREATE TABLE municipality (
    id        INTEGER PRIMARY KEY,
    name      VARCHAR NOT NULL UNIQUE,
    place_id  INTEGER NOT NULL REFERENCES place (id),
    geom      GEOMETRY NOT NULL
);

-- ---------- основная таблица ----------
CREATE TABLE record (
    id             VARCHAR PRIMARY KEY,
    type_id        INTEGER NOT NULL REFERENCES record_type (id),
    place_id       INTEGER NOT NULL REFERENCES place (id),
    faction_id     INTEGER NOT NULL REFERENCES faction (id),
    category_id    INTEGER NOT NULL REFERENCES category (id),
    appearance_id  INTEGER NOT NULL REFERENCES appearance (id),
    image_id       INTEGER REFERENCES image (id),
    name           VARCHAR NOT NULL,
    name_orig      VARCHAR NOT NULL,
    description    VARCHAR NOT NULL,
    danger         SMALLINT NOT NULL CHECK (danger BETWEEN 1 AND 5),
    lat            DOUBLE NOT NULL CHECK (lat BETWEEN 59.20 AND 68.50),
    lon            DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50),
    geom           GEOMETRY NOT NULL
);

-- ---------- связь многие-ко-многим: способности ----------
CREATE TABLE record_ability (
    record_id   VARCHAR NOT NULL REFERENCES record (id),
    ability_id  INTEGER NOT NULL REFERENCES ability (id),
    PRIMARY KEY (record_id, ability_id)
);

-- @@INDEXES
-- ---------- пространственные индексы (R-tree) ----------
CREATE INDEX idx_record_geom ON record USING RTREE (geom);
CREATE INDEX idx_place_geom ON place USING RTREE (geom);
CREATE INDEX idx_municipality_geom ON municipality USING RTREE (geom);

-- ---------- обычные индексы по внешним ключам и полям фильтрации ----------
CREATE INDEX idx_record_type ON record (type_id);
CREATE INDEX idx_record_faction ON record (faction_id);
CREATE INDEX idx_record_place ON record (place_id);
CREATE INDEX idx_record_category ON record (category_id);
CREATE INDEX idx_record_ability_ability ON record_ability (ability_id);
