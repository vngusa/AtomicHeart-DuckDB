-- =====================================================================
-- dataset_nogeo: DuckDB без пространственных типов и индексов, схема в 3НФ
-- Те же таблицы и те же данные, что и в dataset_geo, но координаты только в
-- числовых столбцах lat/lon. Файл выполняется scripts/load_db.py в два этапа:
-- до маркера @@INDEXES (таблицы), после него (индексы).
-- =====================================================================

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

-- ---------- населённые пункты ----------
CREATE TABLE place (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE,
    lat   DOUBLE NOT NULL CHECK (lat BETWEEN 59.20 AND 68.50),
    lon   DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50)
);

-- ---------- условные муниципальные зоны: вместо полигона только охватывающий прямоугольник ----------
CREATE TABLE municipality (
    id        INTEGER PRIMARY KEY,
    name      VARCHAR NOT NULL UNIQUE,
    place_id  INTEGER NOT NULL REFERENCES place (id),
    min_lat   DOUBLE NOT NULL,
    max_lat   DOUBLE NOT NULL,
    min_lon   DOUBLE NOT NULL,
    max_lon   DOUBLE NOT NULL,
    CHECK (min_lat < max_lat AND min_lon < max_lon)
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
    lon            DOUBLE NOT NULL CHECK (lon BETWEEN 45.40 AND 66.50)
);

-- ---------- связь многие-ко-многим: способности ----------
CREATE TABLE record_ability (
    record_id   VARCHAR NOT NULL REFERENCES record (id),
    ability_id  INTEGER NOT NULL REFERENCES ability (id),
    PRIMARY KEY (record_id, ability_id)
);

-- ---------- расстояние по формуле гаверсинусов, метры (радиус Земли 6371008.8 м) ----------
CREATE MACRO haversine_m(lat1, lon1, lat2, lon2) AS
    2 * 6371008.8 * asin(sqrt(
        pow(sin(radians(lat2 - lat1) / 2), 2)
        + cos(radians(lat1)) * cos(radians(lat2)) * pow(sin(radians(lon2 - lon1) / 2), 2)));

-- @@INDEXES
-- ---------- индексы по координатам (в DuckDB это ART, не классический B-tree) ----------
CREATE INDEX idx_record_lat ON record (lat);
CREATE INDEX idx_record_lon ON record (lon);
CREATE INDEX idx_record_lat_lon ON record (lat, lon);
CREATE INDEX idx_place_lat_lon ON place (lat, lon);

-- ---------- индексы по внешним ключам и полям фильтрации ----------
CREATE INDEX idx_record_type ON record (type_id);
CREATE INDEX idx_record_faction ON record (faction_id);
CREATE INDEX idx_record_place ON record (place_id);
CREATE INDEX idx_record_category ON record (category_id);
CREATE INDEX idx_record_ability_ability ON record_ability (ability_id);
