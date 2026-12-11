# Mr.Support - Guia de Instalação

## Visão Geral
Sistema de diagnóstico e monitoramento para servidores Windows, implantado nativamente em Ubuntu Server 24.04.

## Pré-requisitos
- Servidor Ubuntu 24.04.5 LTS (hostname `projetos`, kernel 6.8, 4 CPUs, 3,8 GiB RAM)
- Disco / de 15G (aprox. 1,1 G livres — monitorar, uso ~93% por itens preexistentes)
- Acesso SSH com chave ed25519 (`id_ed25519_mrsupport`)
- Sudo via `SUDO_ASKPASS=/tmp/.ms_sudo_askpass sudo -A`

## Instalação Passo a Passo

### 1. Preparar diretórios
```bash
mkdir -p /opt/mrsupport/{scripts,logs,backups}
useradd -r -s /usr/sbin/nologin -u 999 mrsupport
chown -R mrsupport:mrsupport /opt/mrsupport
chmod 750 /opt/mrsupport/backups /opt/mrsupport/logs
chmod 755 /opt/mrsupport/frontend
```

### 2. Instalar dependências do sistema
```bash
apt-get update
apt-get install -y postgresql-16 nginx python3-venv python3-pip \
  libpq-dev build-essential pkg-config curl openssl
```

### 3. PostgreSQL
```bash
sudo -u postgres psql -c "CREATE ROLE mrsupport LOGIN;"
sudo -u postgres psql -c "CREATE DATABASE mrsupport OWNER mrsupport;"
# Ajuste senha no .env (gerada aleatoriamente, 48 hex)
```

### 4. Backend FastAPI
```bash
cd /opt/mrsupport/backend
python3 -m venv .venv
.venv/bin/pip install -q --no-cache-dir -r requirements.txt
# Criar usuário admin
ADMIN_SENHA=$(openssl rand -hex 9 | sed 's/\(..\)/\1@/g;s/$/2026!/')
printf 'ADMIN_SENHA=%s\n' "$ADMIN_SENHA" > .env
chown mrsupport:mrsupport .env
chmod 600 .env
.venv/bin/python scripts/criar_admin.py --nao-interativo
```

### 5. Migrations e banco
```bash
cd /opt/mrsupport/backend
.venv/bin/python -m alembic upgrade head
# 16 tabelas, 21 regras de diagnóstico, 22 configurações carregadas
```

### 6. Nginx
```bash
# Desabilitar site default (backup em /etc/nginx/sites-available/default.bak-mrsupport-20261130)
rm -f /etc/nginx/sites-enabled/default
cp -a /etc/nginx/sites-available/default /etc/nginx/sites-available/default.bak-mrsupport-20261130

# Habilitar site Mr.Support
ln -s /etc/nginx/sites-available/mrsupport /etc/nginx/sites-enabled/mrsupport
nginx -t
systemctl reload nginx
```

### 7. Certificado TLS autoassinado
```bash
mkdir -p /etc/nginx/ssl/mrsupport
openssl req -x509 -newkey rsa:2048 -keyout /etc/nginx/ssl/mrsupport/server.key \
  -out /etc/nginx/ssl/mrsupport/server.crt -days 365 \
  -nodes -subj "/CN=mrsupport.local" \
  -addext "subjectAltName=DNS:mrsupport.local,IP:192.168.88.253"
chmod 600 /etc/nginx/ssl/mrsupport/server.key
```

### 8. Systemd services
```bash
# mrsupport-api.service — já implantado
# mrsupport-maintenance.timer + .service — diário às 03:17 UTC
# mrsupport-backup.timer + .service — semanal domingos às 02:17 UTC
systemctl daemon-reload
systemctl enable --now mrsupport-api mrsupport-maintenance.timer mrsupport-backup.timer
```

### 9. Firewall
```bash
# UFW permanece inativo por decisão de arquitetura
# Se ativar: liberar 8081/8443 para rede local
ufw status || echo "UFW inativo"
```

## Acesso
- Painel HTTP: `http://192.168.88.253:8081`
- Painel HTTPS (autoassinado): `https://192.168.88.253:8443`
- API interna: `http://127.0.0.1:8091`
- Login: `admin` (senha em `/opt/mrsupport/backend/.env`)
- Docs: `/opt/mrsupport/docs/`

## Variáveis de ambiente (.env)
- `DB_URL=postgresql+psycopg://mrsupport:mrsupport_senha@127.0.0.1:5432/mrssupport`
- `SECRET_KEY=chave_32_hex_minimo`
- `TOKEN_PEPPER=pepper_32_hex`
- `ADMIN_SENHA=senha_administrador`
- `AMBIENTE=producao`
