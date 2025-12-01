#!/bin/bash

# VIDZTUBE Deployment Script
# Quick deployment script for setting up VIDZTUBE platform

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

# Welcome message
echo ""
echo "======================================="
echo "VIDZTUBE Deployment Script"
echo "======================================="
echo ""

# Check system requirements
print_status "Checking system requirements..."

# Check if we're on a supported system
if ! command -v apt &> /dev/null; then
    print_error "This script is designed for Debian/Ubuntu/Kali Linux systems"
    exit 1
fi

# Check Python version
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is required but not installed"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
REQUIRED_VERSION="3.9"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    print_error "Python 3.9 or higher is required. Current version: $PYTHON_VERSION"
    exit 1
fi

print_success "System requirements check passed"

# Ask for installation directory
read -p "Enter installation directory (default: /opt/vidztube): " INSTALL_DIR
INSTALL_DIR=${INSTALL_DIR:-/opt/vidztube}

# Create installation directory
print_status "Creating installation directory..."
sudo mkdir -p "$INSTALL_DIR"
sudo chown $USER:$USER "$INSTALL_DIR"

# Copy application files
print_status "Copying application files..."
cp -r . "$INSTALL_DIR/"

# Navigate to installation directory
cd "$INSTALL_DIR"

# Create virtual environment
print_status "Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
print_status "Installing Python dependencies..."
pip install -r requirements.txt

# Create necessary directories
print_status "Creating data directories..."
mkdir -p data/videos data/thumbnails data/uploads logs

# Set permissions
print_status "Setting permissions..."
chmod -R 755 .
chmod -R 775 data/

# Initialize database
print_status "Initializing database..."
python3 -c "
from app import init_db
try:
    init_db()
    print('Database initialized successfully!')
except Exception as e:
    print(f'Error initializing database: {e}')
    exit(1)
"

# Create demo users
print_status "Creating demo users..."
python3 -c "
import sqlite3
from werkzeug.security import generate_password_hash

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

# Configure Monero (optional)
read -p "Do you want to configure Monero payments? (y/n): " CONFIGURE_MONERO

if [[ $CONFIGURE_MONERO == "y" || $CONFIGURE_MONERO == "Y" ]]; then
    read -p "Enter your Monero wallet address: " MONERO_ADDRESS
    
    mkdir -p ~/.vidztube
    cat > ~/.vidztube/config.json <<EOF
{
    "monero": {
        "wallet_rpc_url": "http://localhost:18082/json_rpc",
        "daemon_rpc_url": "http://localhost:18081/json_rpc",
        "wallet_address": "$MONERO_ADDRESS",
        "required_confirmations": 3
    },
    "site": {
        "name": "VIDZTUBE",
        "url": "http://localhost",
        "admin_email": ""
    }
}
EOF
    print_success "Monero configuration saved"
else
    print_warning "Monero payments not configured. You can configure later."
fi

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
WorkingDirectory=$INSTALL_DIR
Environment=PATH=$INSTALL_DIR/venv/bin
Environment=FLASK_APP=app.py
Environment=FLASK_ENV=production
ExecStart=$INSTALL_DIR/venv/bin/gunicorn --workers 4 --bind 127.0.0.1:5000 app:app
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
        alias $INSTALL_DIR/static/;
        expires 30d;
    }
    
    location /videos/ {
        alias $INSTALL_DIR/data/videos/;
        internal;
        expires 7d;
    }
    
    location /thumbnails/ {
        alias $INSTALL_DIR/data/thumbnails/;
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

# Create management scripts
print_status "Creating management scripts..."

# Start script
cat > start.sh <<'EOF'
#!/bin/bash
echo "Starting VIDZTUBE..."
cd "$(dirname "$0")"
source venv/bin/activate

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
chmod +x start.sh

# Stop script
cat > stop.sh <<'EOF'
#!/bin/bash
echo "Stopping VIDZTUBE..."
sudo systemctl stop vidztube
sudo systemctl stop nginx
echo "VIDZTUBE stopped!"
EOF
chmod +x stop.sh

# Status script
cat > status.sh <<'EOF'
#!/bin/bash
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
df -h "$(dirname "$0")"

echo ""
echo "Memory Usage:"
free -h
EOF
chmod +x status.sh

# Reload systemd and start services
print_status "Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable vidztube
sudo systemctl start vidztube
sudo systemctl restart nginx

# Wait for services to start
sleep 5

# Final status check
if systemctl is-active --quiet vidztube && systemctl is-active --quiet nginx; then
    print_success "VIDZTUBE deployed successfully!"
    echo ""
    echo "======================================="
    echo "VIDZTUBE Deployment Complete!"
    echo "======================================="
    echo ""
    echo "Installation Directory: $INSTALL_DIR"
    echo "Access URL: http://localhost"
    echo ""
    echo "Demo Accounts:"
    echo "  Regular User: demo / demo123"
    echo "  Premium User: premium / premium123"
    echo ""
    echo "Management Commands:"
    echo "  Start:   ./start.sh"
    echo "  Stop:    ./stop.sh"
    echo "  Status:  ./status.sh"
    echo ""
    echo "Next Steps:"
    echo "1. Upload your videos to $INSTALL_DIR/data/videos/"
    echo "2. Configure SSL certificate for production use"
    echo "3. Set up firewall rules"
    echo "4. Test the platform with demo accounts"
    echo ""
else
    print_error "Deployment completed but services failed to start"
    echo "Check logs with: journalctl -u vidztube -f"
    exit 1
fi