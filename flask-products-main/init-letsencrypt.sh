#!/bin/bash

# Set your domain and email
DOMAIN="flask-products.solcraftdevs.com"
EMAIL="your-email@example.com"  # Replace with your email

# Create required directories
mkdir -p ./certbot/conf
mkdir -p ./certbot/www

# Download recommended TLS parameters
curl -s https://raw.githubusercontent.com/certbot/certbot/master/certbot-nginx/certbot_nginx/_internal/tls_configs/options-ssl-nginx.conf > "./certbot/conf/options-ssl-nginx.conf"
curl -s https://raw.githubusercontent.com/certbot/certbot/master/certbot/certbot/ssl-dhparams.pem > "./certbot/conf/ssl-dhparams.pem"

# Create a temporary nginx config for certificate generation
cat > ./nginx/nginx-temp.conf << 'EOF'
upstream flask_app {
    server flask-app:5000;
}

server {
    listen 80;
    server_name flask-products.solcraftdevs.com;

    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        proxy_pass http://flask_app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_redirect off;
    }
}
EOF

# Backup the original nginx config
cp ./nginx/nginx.conf ./nginx/nginx.conf.backup

# Use temporary config
cp ./nginx/nginx-temp.conf ./nginx/nginx.conf

# Start services with temporary config
docker compose -f docker-compose.staging.yml up -d nginx

# Wait for nginx to start
echo "Waiting for nginx to start..."
sleep 5

# Request certificate
echo "Requesting SSL certificate for $DOMAIN..."
docker compose -f docker-compose.staging.yml run --rm certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    --email $EMAIL \
    --agree-tos \
    --no-eff-email \
    -d $DOMAIN

# Restore original nginx config with SSL
cp ./nginx/nginx.conf.backup ./nginx/nginx.conf

# Reload nginx with SSL config
docker compose -f docker-compose.staging.yml restart nginx

echo "SSL certificate obtained! Your site is now available at https://$DOMAIN"