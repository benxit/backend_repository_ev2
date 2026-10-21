-- Crea la base de datos del SGR en MySQL (ejecutar en phpMyAdmin > pestaña SQL, o en la consola mysql).
-- Las TABLAS no se crean aquí: las crea Django con "python manage.py migrate".

CREATE DATABASE IF NOT EXISTS sgr_templates
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- (Recomendado en EC2) Usuario propio para la aplicación, en vez de root.
-- Cambia 'ClaveSegura2026' por una contraseña tuya y úsala en DB_PASSWORD del .env
CREATE USER IF NOT EXISTS 'sgr_user'@'localhost' IDENTIFIED BY 'ClaveSegura2026';
GRANT ALL PRIVILEGES ON sgr_templates.* TO 'sgr_user'@'localhost';
FLUSH PRIVILEGES;
