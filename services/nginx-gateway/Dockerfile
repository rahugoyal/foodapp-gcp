FROM nginx:alpine

# Remove default config
RUN rm /etc/nginx/conf.d/default.conf

# Copy our hardcoded config directly
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 8080

# Start nginx directly (no entrypoint script!)
CMD ["nginx", "-g", "daemon off;"]
