# SocietyConnect Deployment Guide

This guide covers running **SocietyConnect** locally, deploying to traditional servers with Gunicorn/Nginx, and deploying to serverless platforms such as Vercel.

---

## 1. Local Development Setup

### Prerequisites
- Python 3.8 or newer
- MySQL Server 8.x (or MariaDB)
- Git

### Quickstart

1. **Clone the repository:**
   ```bash
   git clone https://github.com/naitik7844/SocietyConnect.git
   cd SocietyConnect
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your MySQL connection credentials.

5. **Verify setup:**
   ```bash
   python scripts/verify_setup.py
   ```

6. **Initialize the database:**
   ```bash
   python scripts/init_db.py
   ```

7. **Run the development server:**
   ```bash
   python run.py
   ```
   The application will be live at `http://localhost:5000`.

---

## 2. Vercel Serverless Deployment

SocietyConnect includes full configuration for seamless Vercel deployment without read-only filesystem crashes.

### Configuration (`vercel.json`)
```json
{
  "version": 2,
  "builds": [
    {
      "src": "run.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/static/(.*)",
      "dest": "/app/static/$1"
    },
    {
      "src": "/(.*)",
      "dest": "run.py"
    }
  ]
}
```

### Environment Variables on Vercel Dashboard
Set the following environment variables in **Project Settings > Environment Variables**:
- `SECRET_KEY`: A strong random string (e.g., `openssl rand -hex 32`)
- `DATABASE_URL`: Full Aiven / remote MySQL connection URI (e.g. `mysql://avnadmin:password@host:port/defaultdb?ssl-mode=REQUIRED`)
  - OR set individual variables: `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`
- `VERCEL`: `1` (automatically provided by Vercel)

---

## 3. Production Deployment (Gunicorn + Nginx + Systemd)

### Gunicorn Command
```bash
gunicorn -w 4 -b 127.0.0.1:8000 run:app
```

### Sample Systemd Service (`/etc/systemd/system/societyconnect.service`)
```ini
[Unit]
Description=SocietyConnect Housing Society Management Portal
After=network.target mysql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/SocietyConnect
EnvironmentFile=/var/www/SocietyConnect/.env
ExecStart=/var/www/SocietyConnect/.venv/bin/gunicorn -w 4 -b 127.0.0.1:8000 run:app
Restart=always

[Install]
WantedBy=multi-user.target
```

### Sample Nginx Configuration (`/etc/nginx/sites-available/societyconnect`)
```nginx
server {
    listen 80;
    server_name society.yourdomain.com;

    location /static/ {
        alias /var/www/SocietyConnect/app/static/;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 4. Database Maintenance & Backups

- Run routine backups with:
  ```bash
  python scripts/backup_db.py
  ```
- Backups are placed in `backups/` and excluded from git.

