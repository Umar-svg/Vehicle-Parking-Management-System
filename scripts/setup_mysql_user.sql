-- Vehicle Parking Management System (VPMS)
-- Dedicated MySQL 8.0 Application User Setup Script
--
-- Usage:
--   1. Replace 'CHANGE_ME_DB_PASSWORD' below with a strong password of your choice,
--      OR run scripts/setup_mysql_user.ps1 which prompts privately without saving
--      passwords in this file.
--   2. Execute as a MySQL privileged user (e.g., root):
--      & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < scripts\setup_mysql_user.sql
--
-- Scope:
--   Grants privileges ONLY on vpms_db and vpms_test_db. Does not touch any other schemas.

CREATE DATABASE IF NOT EXISTS `vpms_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS `vpms_test_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'vpms_app'@'localhost'
  IDENTIFIED BY 'CHANGE_ME_DB_PASSWORD';

CREATE USER IF NOT EXISTS 'vpms_app'@'127.0.0.1'
  IDENTIFIED BY 'CHANGE_ME_DB_PASSWORD';

ALTER USER 'vpms_app'@'localhost'
  IDENTIFIED BY 'CHANGE_ME_DB_PASSWORD';

ALTER USER 'vpms_app'@'127.0.0.1'
  IDENTIFIED BY 'CHANGE_ME_DB_PASSWORD';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, DROP, INDEX, REFERENCES,
      CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER
  ON `vpms_db`.* TO 'vpms_app'@'localhost';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, DROP, INDEX, REFERENCES,
      CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER
  ON `vpms_db`.* TO 'vpms_app'@'127.0.0.1';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, DROP, INDEX, REFERENCES,
      CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER
  ON `vpms_test_db`.* TO 'vpms_app'@'localhost';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, DROP, INDEX, REFERENCES,
      CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER
  ON `vpms_test_db`.* TO 'vpms_app'@'127.0.0.1';

FLUSH PRIVILEGES;
