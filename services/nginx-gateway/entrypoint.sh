#!/bin/sh

# Replace placeholder URLs with actual Cloud Run URLs from env vars
sed -i "s|USER_SERVICE_URL|${USER_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|MENU_SERVICE_URL|${MENU_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|CART_SERVICE_URL|${CART_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|ORDER_SERVICE_URL|${ORDER_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|PAYMENT_SERVICE_URL|${PAYMENT_SERVICE_URL}|g" /etc/nginx/nginx.conf
sed -i "s|DELIVERY_SERVICE_URL|${DELIVERY_SERVICE_URL}|g" /etc/nginx/nginx.conf

echo "✅ Nginx config updated with Cloud Run URLs"
echo "USER_SERVICE_URL: ${USER_SERVICE_URL}"
echo "MENU_SERVICE_URL: ${MENU_SERVICE_URL}"

# Start nginx
nginx -g "daemon off;"
