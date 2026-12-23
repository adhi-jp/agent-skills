-- All dates are text such as 2026-03-12.

CREATE TABLE instruments (
  id   TEXT PRIMARY KEY,
  kind TEXT NOT NULL              -- such as 'violin 3/4'
);

CREATE TABLE loans (
  instrument TEXT PRIMARY KEY REFERENCES instruments (id),
  family     TEXT NOT NULL,
  lent       TEXT NOT NULL,       -- day on which the family took it home
  due        TEXT NOT NULL        -- last day of the loan
);

CREATE TABLE waiting (
  number INTEGER PRIMARY KEY,     -- the lowest number is served first
  family TEXT NOT NULL,
  kind   TEXT NOT NULL
);

CREATE TABLE holds (
  instrument TEXT PRIMARY KEY REFERENCES instruments (id),
  family     TEXT NOT NULL,
  offered    TEXT NOT NULL,       -- day on which we wrote to the family
  until      TEXT NOT NULL        -- day on which it goes to the next family
);

CREATE TABLE repairs (
  instrument TEXT PRIMARY KEY REFERENCES instruments (id),
  back       TEXT NOT NULL        -- day from which it can be lent again
);
