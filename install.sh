#!/bin/bash

# VIDZTUBE Installation Script for Kali Linux
# This script installs all dependencies and sets up the VIDZTUBE platform

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   print_error "This script should not be run as root"
   exit 1
fi

print_status "Starting VIDZTUBE installation on Kali Linux..."

# Update system
print_status "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install system dependencies
print_status "Installing system dependencies..."
sudo apt install -y \
    python3 \
    python3-pip \
    python3-venv \
    sqlite3 \
    nginx \
    git \
    curl \
    wget \
    build-essential \
    libssl-dev \
    libffi-dev \
    python3-dev \
    pkg-config \
    ffmpeg \
    imagemagick

# Install Monero dependencies
print_status "Installing Monero dependencies..."
sudo apt install -y \
    libboost-all-dev \
    libssl-dev \
    libzmq3-dev \
    libunbound-dev \
    libsodium-dev \
    libunwind8-dev \
    liblzma-dev \
    libreadline6-dev \
    libldns-dev \
    libexpat1-dev \
    libpgm-dev \
    libhidapi-dev \
    libusb-1.0-0-dev \
    libprotobuf-dev \
    protobuf-compiler

# Create application directory
print_status "Creating application directory..."
sudo mkdir -p /opt/vidztube
sudo chown $USER:$USER /opt/vidztube

# Clone or copy application files
if [ -d "/mnt/okcomputer/output" ]; then
    print_status "Copying application files..."
    cp -r /mnt/okcomputer/output/* /opt/vidztube/
else
    print_status "Cloning VIDZTUBE repository..."
    git clone https://github.com/yourusername/vidztube.git /opt/vidztube
fi

# Create virtual environment
print_status "Creating Python virtual environment..."
cd /opt/vidztube
python3 -m venv venv
source venv/bin/activate

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip

# Install Python dependencies
print_status "Installing Python dependencies..."
pip install -r requirements.txt

# Create data directories
print_status "Creating data directories..."
mkdir -p data/videos
mkdir -p data/thumbnails
mkdir -p data/uploads
mkdir -p logs

# Set permissions
print_status "Setting permissions..."
sudo chown -R $USER:$USER /opt/vidztube
chmod -R 755 /opt/vidztube
chmod -R 775 data/

# Create systemd service
print_status "Creating systemd service..."
sudo tee /etc/systemd/system/vidztube.service > /dev/null <<EOF
[Unit]
Description=VIDZTUBE Video Streaming Platform
After=network.target

[Service]
Type=exec
User=$USER
Group=$USER
WorkingDirectory=/opt/vidztube
Environment=PATH=/opt/vidztube/venv/bin
Environment=FLASK_APP=app.py
Environment=FLASK_ENV=production
ExecStart=/opt/vidztube/venv/bin/gunicorn --workers 4 --bind 127.0.0.1:5000 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Create Nginx configuration
print_status "Creating Nginx configuration..."
sudo tee /etc/nginx/sites-available/vidztube > /dev/null <<EOF
server {
    listen 80;
    server_name localhost;
    
    client_max_body_size 16G;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 300s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
    }
    
    location /static/ {
        alias /opt/vidztube/static/;
        expires 30d;
    }
    
    location /videos/ {
        alias /opt/vidztube/data/videos/;
        internal;
        expires 7d;
    }
    
    location /thumbnails/ {
        alias /opt/vidztube/data/thumbnails/;
        expires 30d;
    }
}
EOF

# Enable Nginx site
sudo ln -sf /etc/nginx/sites-available/vidztube /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
print_status "Testing Nginx configuration..."
sudo nginx -t

# Initialize database
print_status "Initializing database..."
cd /opt/vidztube
source venv/bin/activate
python3 -c "
from app import init_db
init_db()
print('Database initialized successfully!')
"

# Create demo users
print_status "Creating demo users..."
python3 -c "
import sqlite3
from werkzeug.security import generate_password_hash

# Connect to database
conn = sqlite3.connect('data/vidztube.db')
cursor = conn.cursor()

# Create demo regular user
cursor.execute('INSERT OR IGNORE INTO users (username, password_hash, is_premium) VALUES (?, ?, ?)',
               ('demo', generate_password_hash('demo123'), False))

# Create demo premium user
cursor.execute('INSERT OR IGNORE INTO users (username, password_hash, is_premium, tokens) VALUES (?, ?, ?, ?)',
               ('premium', generate_password_hash('premium123'), True, 1000))

conn.commit()
conn.close()
print('Demo users created successfully!')
"

# Reload systemd and start services
print_status "Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable vidztube
sudo systemctl start vidztube
sudo systemctl restart nginx

# Create startup script
print_status "Creating startup script..."
tee /opt/vidztube/start.sh > /dev/null <<'EOF'
#!/bin/bash
# VIDZTUBE Startup Script

echo "Starting VIDZTUBE..."
cd /opt/vidztube
source venv/bin/activate

# Check if services are running
if ! systemctl is-active --quiet vidztube; then
    echo "Starting VIDZTUBE service..."
    sudo systemctl start vidztube
fi

if ! systemctl is-active --quiet nginx; then
    echo "Starting Nginx..."
    sudo systemctl start nginx
fi

echo "VIDZTUBE is running!"
echo "Access the platform at: http://localhost"
echo "Demo accounts:"
echo "  Regular: demo / demo123"
echo "  Premium: premium / premium123"
EOF

chmod +x /opt/vidztube/start.sh

# Create stop script
print_status "Creating stop script..."
tee /opt/vidztube/stop.sh > /dev/null <<'EOF'
#!/bin/bash
# VIDZTUBE Stop Script

echo "Stopping VIDZTUBE..."
sudo systemctl stop vidztube
sudo systemctl stop nginx
echo "VIDZTUBE stopped!"
EOF

chmod +x /opt/vidztube/stop.sh

# Create status script
print_status "Creating status script..."
tee /opt/vidztube/status.sh > /dev/null <<'EOF'
#!/bin/bash
# VIDZTUBE Status Script

echo "VIDZTUBE Status:"
echo "================"
echo ""
echo "Service Status:"
systemctl status vidztube --no-pager -l

echo ""
echo "Nginx Status:"
systemctl status nginx --no-pager -l

echo ""
echo "Network Status:"
ss -tlnp | grep -E "(5000|80)"

echo ""
echo "Disk Usage:"
df -h /opt/vidztube

echo ""
echo "Memory Usage:"
free -h
EOF

chmod +x /opt/vidztube/status.sh

# Create requirements.txt if it doesn't exist
if [ ! -f requirements.txt ]; then
    print_status "Creating requirements.txt..."
    tee requirements.txt > /dev/null <<EOF
Flask==2.3.3
Werkzeug==2.3.7
gunicorn==21.2.0
requests==2.31.0
monero==0.1.0
python-dateutil==2.8.2
Pillow==10.0.1
EOF
fi

# Create Monero wallet configuration
print_status "Setting up Monero wallet configuration..."
mkdir -p ~/.vidztube

tee ~/.vidztube/config.json > /dev/null <<EOF
{
    "monero": {
        "wallet_rpc_url": "http://localhost:18082/json_rpc",
        "daemon_rpc_url": "http://localhost:18081/json_rpc",
        "wallet_address": "",
        "required_confirmations": 3
    },
    "site": {
        "name": "VIDZTUBE",
        "url": "http://localhost",
        "admin_email": ""
    }
}
EOF

# Create log rotation configuration
print_status "Setting up log rotation..."
sudo tee /etc/logrotate.d/vidztube > /dev/null <<EOF
/opt/vidztube/logs/*.log {
    daily
    missingok
    rotate 14
    compress
    delaycompress
    notifempty
    create 644 $USER $USER
    postrotate
        systemctl reload vidztube
    endscript
}
EOF

# Final status check
print_status "Checking installation..."
sleep 5

if systemctl is-active --quiet vidztube && systemctl is-active --quiet nginx; then
    print_success "VIDZTUBE installed successfully!"
    echo ""
    echo "======================================="
    echo "VIDZTUBE Installation Complete!"
    echo "======================================="
    echo ""
    echo "Access the platform at: http://localhost"
    echo ""
    echo "Demo Accounts:"
    echo "  Regular User: demo / demo123"
    echo "  Premium User: premium / premium123"
    echo ""
    echo "Management Commands:"
    echo "  Start:   /opt/vidztube/start.sh"
    echo "  Stop:    /opt/vidztube/stop.sh"
    echo "  Status:  /opt/vidztube/status.sh"
    echo ""
    echo "Service Commands:"
    echo "  sudo systemctl start vidztube"
    echo "  sudo systemctl stop vidztube"
    echo "  sudo systemctl restart vidztube"
    echo "  sudo systemctl status vidztube"
    echo ""
    echo "Configuration files:"
    echo "  App:      /opt/vidztube/app.py"
    echo "  Database: /opt/vidztube/data/vidztube.db"
    echo "  Config:   ~/.vidztube/config.json"
    echo "  Service:  /etc/systemd/system/vidztube.service"
    echo "  Nginx:    /etc/nginx/sites-available/vidztube"
    echo ""
    echo "Next Steps:"
    echo "1. Configure your Monero wallet address in ~/.vidztube/config.json"
    echo "2. Set up SSL certificate for production use"
    echo "3. Configure firewall rules"
    echo "4. Upload your videos to /opt/vidztube/data/videos/"
    echo "5. Create thumbnails in /opt/vidztube/data/thumbnails/"
    echo ""
else
    print_error "Installation completed but services failed to start"
    echo "Check logs with: journalctl -u vidztube -f"
    exit 1
fi