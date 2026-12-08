CREATE TABLE resource_types (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE storages (id INTEGER PRIMARY KEY, location TEXT);
CREATE TABLE resources (
    id INTEGER PRIMARY KEY,
    resource_type_id INTEGER,
    storage_id INTEGER,
    name TEXT,
    status INTEGER
);
INSERT INTO resource_types VALUES (1, 'paintoppresets');
INSERT INTO storages VALUES (1, 'Krita_4_Default_Resources.bundle');
INSERT INTO resources VALUES (1, 1, 1, 'b)_Basic-5_Size', 1);
INSERT INTO resources VALUES (2, 1, 1, 'Inactive_Brush', 0);
