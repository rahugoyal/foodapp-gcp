#!/bin/sh
set -e

DNS_RESOLVER="${DNS_RESOLVER:-127.0.0.11}"

# Replace placeholder values with environment variables (local Docker or Cloud)
sed -i "s|DNS_RESOLVER|${DNS_RESOLVER}|g" /etc/nginx/nginx.conf
sed -i "s|USER_SERVICE_URL|${USER_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|MENU_SERVICE_URL|${MENU_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|CART_SERVICE_URL|${CART_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|ORDER_SERVICE_URL|${ORDER_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|PAYMENT_SERVICE_URL|${PAYMENT_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|DELIVERY_SERVICE_URL|${DELIVERY_SERVICE_URL}|g" /etc/nginx/nginx.conf

echo "Nginx config updated (DNS_RESOLVER=${DNS_RESOLVER})"
echo "USER_SERVICE_URL: ${USER_SERVICE_URL}"
echo "MENU_SERVICE_URL: ${MENU_SERVICE_URL}"

# Start nginx as PID 1 for clean signal handling
exec nginx -g "daemon off;"
