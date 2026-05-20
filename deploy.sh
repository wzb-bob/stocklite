#!/usr/bin/env bash
# StockLite 云部署脚本
# 支持: Docker / Linux VPS / 阿里云 / 腾讯云
set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}"
echo "  ⛵ StockLite 轻舟 — 云部署向导"
echo "  ================================"
echo -e "${NC}"

# ============================================================
# Check environment
# ============================================================
check_docker() {
    if command -v docker &> /dev/null && command -v docker-compose &> /dev/null; then
        echo -e "${GREEN}✓ Docker + Docker Compose 已就绪${NC}"
        return 0
    else
        echo -e "${YELLOW}⚠ Docker 未安装，将使用直接部署模式${NC}"
        return 1
    fi
}

install_docker() {
    echo "正在安装 Docker..."
    curl -fsSL https://get.docker.com | bash
    sudo systemctl enable docker
    sudo systemctl start docker
    sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
    echo -e "${GREEN}✓ Docker 安装完成${NC}"
}

# ============================================================
# Deploy with Docker
# ============================================================
deploy_docker() {
    echo -e "\n${BLUE}🐳 Docker 模式部署${NC}\n"

    # Build and start
    docker-compose build --no-cache
    docker-compose up -d

    # Wait for healthy
    echo "等待容器启动..."
    sleep 5

    if docker ps | grep -q stocklite; then
        echo -e "${GREEN}✓ StockLite 已启动${NC}"
        echo ""
        echo "  📡 访问地址: http://$(curl -s ifconfig.me 2>/dev/null || echo 'YOUR_SERVER_IP'):8501"
        echo ""
    else
        echo -e "${YELLOW}⚠ 容器可能未正常启动，请检查: docker logs stocklite${NC}"
    fi
}

# ============================================================
# Deploy directly (no Docker)
# ============================================================
deploy_direct() {
    echo -e "\n${BLUE}📦 直接部署模式${NC}\n"

    # Install Python deps
    pip install -r requirements.txt

    # Create systemd service
    sudo tee /etc/systemd/system/stocklite.service > /dev/null << 'SERVICE'
[Unit]
Description=StockLite Streamlit App
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/stocklite
ExecStart=/usr/bin/python3 -m streamlit run app.py --server.port=8501 --server.address=0.0.0.0
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
SERVICE

    sudo systemctl daemon-reload
    sudo systemctl enable stocklite
    sudo systemctl start stocklite

    echo -e "${GREEN}✓ StockLite 系统服务已启动${NC}"
    echo "  📡 访问地址: http://$(curl -s ifconfig.me 2>/dev/null || echo 'YOUR_SERVER_IP'):8501"
}

# ============================================================
# Nginx reverse proxy (optional, for HTTPS)
# ============================================================
setup_nginx() {
    echo -e "\n${BLUE}🔒 配置 Nginx 反向代理 + HTTPS${NC}\n"

    read -p "域名 (如 stocklite.example.com): " DOMAIN
    if [ -z "$DOMAIN" ]; then
        echo "跳过 Nginx 配置"
        return
    fi

    sudo apt-get install -y nginx certbot python3-certbot-nginx

    sudo tee /etc/nginx/sites-available/stocklite > /dev/null << NGINX
server {
    listen 80;
    server_name ${DOMAIN};

    client_max_body_size 10M;

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 86400;
    }
}
NGINX

    sudo ln -sf /etc/nginx/sites-available/stocklite /etc/nginx/sites-enabled/
    sudo nginx -t && sudo systemctl reload nginx

    # HTTPS via Certbot
    sudo certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos --email "admin@${DOMAIN}"

    echo -e "${GREEN}✓ HTTPS 已配置: https://${DOMAIN}${NC}"
}

# ============================================================
# Main
# ============================================================
case "${1:-docker}" in
    docker)
        if check_docker; then
            deploy_docker
        else
            echo -n "是否安装 Docker？[Y/n]: "
            read -r install_docker_choice
            if [ "$install_docker_choice" != "n" ] && [ "$install_docker_choice" != "N" ]; then
                install_docker
                deploy_docker
            else
                deploy_direct
            fi
        fi
        ;;
    direct)
        deploy_direct
        ;;
    nginx)
        setup_nginx
        ;;
    full)
        if check_docker; then
            deploy_docker
        else
            install_docker
            deploy_docker
        fi
        setup_nginx
        ;;
    *)
        echo "用法: ./deploy.sh [docker|direct|nginx|full]"
        echo ""
        echo "  docker  — Docker Compose 部署 (默认)"
        echo "  direct  — 直接安装为系统服务"
        echo "  nginx   — 配置 Nginx + HTTPS 反向代理"
        echo "  full    — 完整部署: Docker + Nginx + HTTPS"
        ;;
esac

echo -e "\n${GREEN}⛵ StockLite 部署完成。股市有风险，投资需谨慎。${NC}"
