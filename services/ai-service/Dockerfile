FROM python:3.11-slim

WORKDIR /app

# Install curl and tar to download Copilot CLI
RUN apt-get update && \
    apt-get install -y curl tar && \
    rm -rf /var/lib/apt/lists/*

# Download Linux x64 Copilot CLI binary
RUN curl -L https://github.com/github/copilot-cli/releases/download/v1.0.5/copilot-linux-x64.tar.gz \
    -o /tmp/copilot.tar.gz && \
    tar -xzf /tmp/copilot.tar.gz -C /tmp && \
    mv /tmp/copilot /usr/local/bin/copilot && \
    chmod +x /usr/local/bin/copilot && \
    rm /tmp/copilot.tar.gz

# Verify binary works
RUN copilot --version || true

# Pre-configure Copilot auth using token
# Create copilot config directory and hosts file
RUN mkdir -p /root/.copilot && \
    echo '{"github.com:Iv1.b507a08c87ecfe98":{"user":"rahugoyal","oauth_token":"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","githubAppId":"Iv1.b507a08c87ecfe98"}}' > /root/.copilot/hosts.json

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
