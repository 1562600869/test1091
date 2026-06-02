CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    belt TEXT NOT NULL DEFAULT '白',
    status TEXT NOT NULL DEFAULT '在籍',
    remaining_hours INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS packages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    hours INTEGER NOT NULL,
    price INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS student_packages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    package_id INTEGER NOT NULL,
    purchase_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (package_id) REFERENCES packages(id)
);

CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    checkin_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS promotions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    old_belt TEXT NOT NULL,
    new_belt TEXT NOT NULL,
    promotion_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS competitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    competition_date TEXT NOT NULL,
    student_id INTEGER NOT NULL,
    award TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id)
);

INSERT OR IGNORE INTO packages (name, hours, price) VALUES ('月卡', 12, 30000);
INSERT OR IGNORE INTO packages (name, hours, price) VALUES ('季卡', 40, 80000);
INSERT OR IGNORE INTO packages (name, hours, price) VALUES ('年卡', 200, 300000);
INSERT OR IGNORE INTO packages (name, hours, price) VALUES ('次卡10次', 10, 25000);
INSERT OR IGNORE INTO packages (name, hours, price) VALUES ('次卡30次', 30, 60000);
