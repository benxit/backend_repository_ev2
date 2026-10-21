# Despliegue en AWS EC2 con Amazon Linux 2023 (MariaDB dentro de la EC2)

Misma idea que `DESPLIEGUE_EC2.md` (Ubuntu), adaptada a **Amazon Linux 2023**:
usuario `ec2-user`, paquetes con `dnf`, **MariaDB** (compatible con MySQL) y **Python 3.11**
(Django 5.2 necesita Python 3.10 o superior; Amazon Linux trae 3.9).

## 0. Grupo de seguridad (reglas de entrada)

| Tipo | Puerto | Origen |
|---|---|---|
| SSH | 22 | Mi IP (si usas *EC2 Instance Connect* desde el navegador: 0.0.0.0/0) |
| HTTP | 80 | 0.0.0.0/0 |
| TCP personalizado | 8000 | Mi IP (solo para la prueba rápida, después se puede borrar) |

No abras el 3306: la base de datos solo se usa desde dentro de la EC2.

## 1. Conectarse

**Opción fácil:** EC2 → Instancias → selecciona la instancia → **Conectar** → pestaña **EC2 Instance Connect** → **Conectar**.

**Opción con la llave .pem** (PowerShell en tu PC):
```powershell
ssh -i "C:\ruta\sgr-llave.pem" ec2-user@IP_PUBLICA
```
Si dice *UNPROTECTED PRIVATE KEY FILE*:
```powershell
icacls "C:\ruta\sgr-llave.pem" /inheritance:r /grant:r "$($env:USERNAME):(R)"
```

## 2. Instalar programas

```bash
sudo dnf update -y
sudo dnf install -y git gcc pkgconf-pkg-config nginx \
    python3.11 python3.11-devel python3.11-pip \
    mariadb105-server mariadb-connector-c-devel
sudo systemctl enable --now mariadb
```

## 3. Crear la base de datos

```bash
sudo mysql
```
Dentro de MariaDB pega (cambia la clave) y luego `exit`:
```sql
CREATE DATABASE IF NOT EXISTS sgr_templates CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'sgr_user'@'localhost' IDENTIFIED BY 'ClaveSegura2026';
GRANT ALL PRIVILEGES ON sgr_templates.* TO 'sgr_user'@'localhost';
FLUSH PRIVILEGES;
```

## 4. Descargar el proyecto y configurarlo

```bash
cd ~
git clone https://github.com/benxit/backend_repository_ev2.git SGR_Templates
cd SGR_Templates
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
```

En `nano` deja estos valores (Ctrl+O, Enter para guardar; Ctrl+X para salir):
```
SECRET_KEY=una-clave-larga-y-aleatoria
DEBUG=False
ALLOWED_HOSTS=IP_PUBLICA,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://IP_PUBLICA
DB_ENGINE=django.db.backends.mysql
DB_NAME=sgr_templates
DB_USER=sgr_user
DB_PASSWORD=ClaveSegura2026
DB_HOST=127.0.0.1
DB_PORT=3306
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=465
EMAIL_USE_TLS=False
EMAIL_USE_SSL=True
EMAIL_HOST_USER=tu_correo@gmail.com
EMAIL_HOST_PASSWORD=tu_contraseña_de_aplicacion
DEFAULT_FROM_EMAIL=SGR La Serena <tu_correo@gmail.com>
DEMO_PASSWORD=LaSerena2026
```
(Para generar SECRET_KEY: `python -c "import secrets; print(secrets.token_urlsafe(50))"`)

```bash
python manage.py migrate
python manage.py cargar_datos
python manage.py collectstatic --noinput
```

## 5. Prueba rápida (puerto 8000)

```bash
gunicorn --bind 0.0.0.0:8000 config.wsgi
```
Abre `http://IP_PUBLICA:8000`. Se verá **sin estilos** (es normal: los archivos estáticos los entrega Nginx en el paso 6).
Detén con **Ctrl+C**.

## 6. Dejarlo funcionando siempre (Gunicorn + Nginx)

Servicio de Gunicorn:
```bash
sudo tee /etc/systemd/system/sgr.service > /dev/null <<'EOF'
[Unit]
Description=SGR Templates (Gunicorn)
After=network.target mariadb.service

[Service]
User=ec2-user
WorkingDirectory=/home/ec2-user/SGR_Templates
ExecStart=/home/ec2-user/SGR_Templates/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 config.wsgi
Restart=always

[Install]
WantedBy=multi-user.target
EOF
```

Sitio de Nginx:
```bash
sudo tee /etc/nginx/conf.d/sgr.conf > /dev/null <<'EOF'
server {
    listen 80 default_server;
    server_name _;
    client_max_body_size 5M;

    location /static/ { alias /home/ec2-user/SGR_Templates/staticfiles/; }
    location /media/  { alias /home/ec2-user/SGR_Templates/media/; }
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
```

Activar todo:
```bash
chmod 711 /home/ec2-user
sudo systemctl daemon-reload
sudo systemctl enable --now sgr
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl restart nginx
```
Si `nginx -t` dice **duplicate default server**, quita el `default_server` del archivo principal y vuelve a probar:
```bash
sudo sed -i 's/ default_server;/;/g' /etc/nginx/nginx.conf
sudo nginx -t && sudo systemctl restart nginx
```

Abre **http://IP_PUBLICA** (sin :8000).

## 7. Actualizar cuando cambies algo en GitHub

```bash
cd ~/SGR_Templates && git pull
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
sudo systemctl restart sgr
```

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `mysqlclient` no se instala (`mysql_config` / `pkg-config` no encontrado) | Falta `mariadb-connector-c-devel` o `pkgconf-pkg-config` (paso 2) |
| `Django requires Python 3.10` | Creaste el venv con `python3`; usa `python3.11 -m venv venv` |
| `Can't connect to MySQL server` | `sudo systemctl status mariadb` |
| `Access denied for user 'sgr_user'` | La clave del `.env` no coincide con la del paso 3 |
| `Bad Request (400)` | Falta la IP en `ALLOWED_HOSTS` |
| `CSRF verification failed` | Falta `CSRF_TRUSTED_ORIGINS=http://IP_PUBLICA` |
| Página sin estilos con Nginx | Falta `collectstatic` o `chmod 711 /home/ec2-user` |
| `502 Bad Gateway` | Gunicorn no corre: `sudo journalctl -u sgr -n 50` |
| Se ve la página de bienvenida de Nginx | Paso del `sed` de *duplicate default server* |
| No abre la página | Regla HTTP 80 en el grupo de seguridad; usar `http://` (no `https://`) |
| La IP cambió | En AWS Academy la IP cambia al reiniciar el lab: actualiza `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` y `sudo systemctl restart sgr` |

## 8. phpMyAdmin en la EC2 (para mostrar la base de datos en la nube)

Se instala PHP 8.3 + phpMyAdmin 5.2 (descargado del sitio oficial y verificado con SHA-256) y se publica en
`http://IP_PUBLICA/phpmyadmin/` a traves del mismo Nginx. Medidas de seguridad:

- Se ingresa con un usuario de MariaDB **solo de lectura** (`GRANT SELECT, SHOW VIEW ON sgr_templates.*`).
- `AllowRoot = false` y `AllowNoPassword = false` en `config.inc.php`; se elimina la carpeta `setup/`.
- Las carpetas internas (`libraries`, `vendor`, `tmp`, ...) responden 403.
- El puerto 3306 sigue cerrado: phpMyAdmin se conecta a MariaDB por `127.0.0.1` dentro de la EC2.

```bash
sudo dnf install -y php8.3-fpm php8.3-mysqlnd php8.3-mbstring php8.3-xml php8.3-zip php8.3-gd php8.3-intl php8.3-sodium
curl -fsSLO https://www.phpmyadmin.net/downloads/phpMyAdmin-latest-all-languages.tar.gz
sudo mysql -e "CREATE USER 'revision'@'localhost' IDENTIFIED BY 'CLAVE'; GRANT SELECT, SHOW VIEW ON sgr_templates.* TO 'revision'@'localhost';"
```
Bloque de Nginx (en `/etc/nginx/conf.d/sgr.conf`, antes de `location /`):
```nginx
location = /phpmyadmin { return 301 /phpmyadmin/; }
location ^~ /phpmyadmin/ {
    root /usr/share/;
    index index.php;
    location ~ ^/phpmyadmin/(libraries|templates|vendor|sql|tmp|setup)/ { deny all; }
    location ~ \.php$ {
        fastcgi_pass php-fpm;
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    }
}
```
