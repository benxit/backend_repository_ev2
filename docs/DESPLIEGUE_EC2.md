# Despliegue en AWS EC2 (con MySQL dentro de la EC2)

## Por qué falló la evaluación anterior

phpMyAdmin/WAMP corre **en tu PC**. Cuando el proyecto se sube a EC2, `DB_HOST=127.0.0.1` apunta a la
**propia EC2**, no a tu computador, y ahí no había ninguna base de datos. La solución es instalar MySQL
**en la misma instancia EC2** (o usar Amazon RDS) y poner esos datos en el `.env` de la EC2.

```
Tu PC:  Django ──► MySQL de WAMP (127.0.0.1)        → .env de tu PC
EC2:    Django ──► MySQL instalado en la EC2 (127.0.0.1) → .env de la EC2 (otro archivo, otros datos)
```

El código es el mismo; solo cambia el `.env` de cada lugar.

## 1. Crear la instancia

- AMI **Ubuntu Server 24.04 LTS**, tipo `t2.micro`/`t3.micro` (capa gratuita).
- Grupo de seguridad (entradas): **SSH 22** (tu IP), **HTTP 80** (0.0.0.0/0).
  *No abras el puerto 3306: MySQL solo se usa desde dentro de la EC2.*
- Descarga la llave `.pem`.

## 2. Conectarse e instalar todo

```bash
ssh -i "mi-llave.pem" ubuntu@IP_PUBLICA
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-dev build-essential pkg-config \
                    default-libmysqlclient-dev mysql-server nginx git
```

## 3. Crear la base de datos en la EC2

```bash
sudo mysql
```
Dentro de MySQL pega el contenido de `docs/crear_bd.sql` (cambia la contraseña) y escribe `exit`.

## 4. Descargar el proyecto y configurar

```bash
cd ~
git clone https://github.com/TU_USUARIO/SGR_Templates.git
cd SGR_Templates
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Valores del `.env` **en la EC2**:

```
SECRET_KEY=(genera una: python -c "import secrets; print(secrets.token_urlsafe(50))")
DEBUG=False
ALLOWED_HOSTS=IP_PUBLICA,localhost
CSRF_TRUSTED_ORIGINS=http://IP_PUBLICA
DB_ENGINE=django.db.backends.mysql
DB_NAME=sgr_templates
DB_USER=sgr_user
DB_PASSWORD=la-clave-que-pusiste-en-crear_bd.sql
DB_HOST=127.0.0.1
DB_PORT=3306
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=tu_correo@gmail.com
EMAIL_HOST_PASSWORD=tu-contraseña-de-aplicación
DEFAULT_FROM_EMAIL=SGR La Serena <tu_correo@gmail.com>
```

```bash
python manage.py migrate
python manage.py cargar_datos
python manage.py collectstatic --noinput
python manage.py test        # opcional: debe decir OK
```

## 5. Dejarlo corriendo (Gunicorn + Nginx)

Prueba rápida (Ctrl+C para detener): `gunicorn --bind 0.0.0.0:8000 config.wsgi` y entra a `http://IP_PUBLICA:8000`
(requiere abrir temporalmente el puerto 8000). Para dejarlo permanente:

`sudo nano /etc/systemd/system/sgr.service`
```ini
[Unit]
Description=SGR Templates (Gunicorn)
After=network.target mysql.service

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/SGR_Templates
ExecStart=/home/ubuntu/SGR_Templates/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 config.wsgi
Restart=always

[Install]
WantedBy=multi-user.target
```

`sudo nano /etc/nginx/sites-available/sgr`
```nginx
server {
    listen 80;
    server_name _;
    client_max_body_size 5M;

    location /static/ { alias /home/ubuntu/SGR_Templates/staticfiles/; }
    location /media/  { alias /home/ubuntu/SGR_Templates/media/; }
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/sgr /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo chmod 755 /home/ubuntu
sudo systemctl daemon-reload
sudo systemctl enable --now sgr
sudo nginx -t && sudo systemctl restart nginx
```

Abre `http://IP_PUBLICA` en el navegador.

## 6. Actualizar después de un cambio

```bash
cd ~/SGR_Templates && git pull
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
sudo systemctl restart sgr
```

## Problemas comunes

| Síntoma | Causa / solución |
|---|---|
| `Can't connect to MySQL server on '127.0.0.1'` | MySQL no está instalado/iniciado en la EC2: `sudo systemctl status mysql`. |
| `Access denied for user` | El usuario o la clave del `.env` no coinciden con los de `crear_bd.sql`. |
| `DisallowedHost` | Falta la IP pública en `ALLOWED_HOSTS`. |
| `CSRF verification failed` al iniciar sesión | Falta `CSRF_TRUSTED_ORIGINS=http://IP_PUBLICA`. |
| Página sin estilos | No se ejecutó `collectstatic` o la ruta del `alias` de Nginx está mal. |
| `502 Bad Gateway` | Gunicorn no corre: `sudo journalctl -u sgr -n 50`. |
| El correo no llega | Usar una **contraseña de aplicación** de Gmail (no la clave normal) y revisar spam. |
| La IP cambió | Al detener la instancia la IP pública cambia: actualiza `.env` o usa una IP elástica. |

### Ver la base de datos de la EC2 con phpMyAdmin (opcional)

No expongas phpMyAdmin a Internet. Usa un túnel SSH desde tu PC y un cliente como MySQL Workbench:
`ssh -i "mi-llave.pem" -L 3307:127.0.0.1:3306 ubuntu@IP_PUBLICA`, y conéctate a `127.0.0.1:3307` con `sgr_user`.
