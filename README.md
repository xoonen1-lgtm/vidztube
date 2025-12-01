# VIDZTUBE - Premium Video Streaming Platform

A privacy-focused video streaming platform with Monero (XMR) payments, premium content, and YouTube-like functionality. Built with Python Flask and designed for maximum privacy without JavaScript or tracking cookies.

## 🚀 Features

### Core Functionality
- **Video Streaming**: YouTube-like interface with premium and free content
- **Privacy-First**: No email required, no tracking cookies, complete anonymity
- **Monero Payments**: Private cryptocurrency payments for premium access
- **Token System**: Purchase tokens for premium video downloads
- **Multi-Language**: Support for English, Spanish, Russian, French, Portuguese, Chinese, and Japanese

### User Features
- **Registration**: Simple username/password registration with CAPTCHA
- **Premium Access**: One-time payment for lifetime premium access
- **Video Downloads**: Download premium videos using tokens
- **Favorites**: Save videos to favorites list
- **Watch History**: Track watched videos
- **Ratings**: 5-star rating system for premium videos
- **Comments**: Comment on premium videos
- **Search**: Advanced search with filters and sorting

### Admin Features
- **User Management**: Complete user account system
- **Payment Processing**: Monero payment integration
- **Content Management**: Video upload and categorization
- **Analytics**: User statistics and engagement tracking
- **Support System**: Ticket-based customer support

## 🔧 Technology Stack

### Backend
- **Python 3.9+** - Programming language
- **Flask 2.3+** - Web framework
- **SQLite** - Database (easily replaceable with PostgreSQL/MySQL)
- **Gunicorn** - Production WSGI server
- **Nginx** - Reverse proxy and static file serving

### Frontend
- **HTML5/CSS3** - Semantic markup and styling
- **Tailwind CSS** - Utility-first CSS framework
- **No JavaScript** - Pure HTML/CSS for maximum privacy
- **Responsive Design** - Mobile-first approach

### Security & Privacy
- **No Cookies** - Session management without tracking
- **Password Hashing** - Secure password storage with bcrypt
- **Monero Integration** - Private payment processing
- **Input Validation** - Comprehensive security validation

## 📦 Installation

### Quick Install (Kali Linux/Recommended)

```bash
# Download and run the installation script
wget https://raw.githubusercontent.com/yourusername/vidztube/main/install.sh
chmod +x install.sh
./install.sh
```

### Manual Installation

1. **Clone the Repository**
```bash
git clone https://github.com/yourusername/vidztube.git
cd vidztube
```

2. **Install System Dependencies**
```bash
# For Kali Linux/Debian/Ubuntu
sudo apt update
sudo apt install -y python3 python3-pip python3-venv sqlite3 nginx ffmpeg imagemagick

# For Monero integration (optional)
sudo apt install -y libboost-all-dev libssl-dev libzmq3-dev
```

3. **Set Up Python Environment**
```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

4. **Configure the Application**
```bash
# Create data directories
mkdir -p data/videos data/thumbnails data/uploads logs

# Initialize database
python3 -c "from app import init_db; init_db()"

# Set permissions
chmod -R 775 data/
```

5. **Configure Monero Wallet (Optional)**
```bash
# Edit config file
nano ~/.vidztube/config.json

# Add your Monero wallet address
{
    "monero": {
        "wallet_address": "your_monero_address_here"
    }
}
```

6. **Run the Application**
```bash
# Development
python3 app.py

# Production with Gunicorn
gunicorn --workers 4 --bind 0.0.0.0:5000 app:app
```

## 🎮 Usage

### Demo Accounts
- **Regular User**: `demo` / `demo123`
- **Premium User**: `premium` / `premium123`

### Test Accounts
Run the test account generator to create 100 premium accounts:
```bash
python3 generate_test_accounts.py
```

### Management Scripts
```bash
# Start the platform
/opt/vidztube/start.sh

# Stop the platform
/opt/vidztube/stop.sh

# Check status
/opt/vidztube/status.sh
```

## 🎬 Adding Videos

### Manual Upload
1. **Upload Video Files**
```bash
# Copy video files to the videos directory
cp your_video.mp4 /opt/vidztube/data/videos/

# Set proper permissions
chmod 644 /opt/vidztube/data/videos/your_video.mp4
```

2. **Create Thumbnails**
```bash
# Generate thumbnail using ffmpeg
ffmpeg -i your_video.mp4 -ss 00:00:10 -vframes 1 thumbnail.jpg

# Copy to thumbnails directory
cp thumbnail.jpg /opt/vidztube/data/thumbnails/
```

3. **Add to Database**
```sql
-- Connect to database
sqlite3 /opt/vidztube/data/vidztube.db

-- Insert video record
INSERT INTO videos (title, description, filename, thumbnail, duration, is_premium, category_id)
VALUES (
    'Your Video Title',
    'Video description here',
    'your_video.mp4',
    'thumbnail.jpg',
    1800,  -- duration in seconds
    1,     -- 1 for premium, 0 for free
    1      -- category ID
);

-- Add tags
INSERT INTO video_tags (video_id, tag_name) VALUES 
((SELECT id FROM videos WHERE filename = 'your_video.mp4'), 'tag1'),
((SELECT id FROM videos WHERE filename = 'your_video.mp4'), 'tag2');
```

### Automated Upload Script
```python
# upload_video.py
import sqlite3
import os
from datetime import datetime

def upload_video(title, description, filename, thumbnail, duration, is_premium=True, tags=None):
    conn = sqlite3.connect('/opt/vidztube/data/vidztube.db')
    cursor = conn.cursor()
    
    # Insert video
    cursor.execute('''
        INSERT INTO videos (title, description, filename, thumbnail, duration, is_premium)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (title, description, filename, thumbnail, duration, is_premium))
    
    video_id = cursor.lastrowid
    
    # Add tags
    if tags:
        for tag in tags:
            cursor.execute('INSERT INTO video_tags (video_id, tag_name) VALUES (?, ?)', 
                         (video_id, tag))
    
    conn.commit()
    conn.close()
    
    print(f"Video uploaded: {title} (ID: {video_id})")

# Usage
upload_video(
    title="My Awesome Video",
    description="This is a great video about...",
    filename="my_video.mp4",
    thumbnail="my_thumbnail.jpg",
    duration=3600,
    is_premium=True,
    tags=["tutorial", "education", "premium"]
)
```

## 💰 Monero Payment Setup

### 1. Install Monero Wallet
```bash
# Download Monero GUI wallet
wget https://downloads.getmonero.org/gui/monero-gui-linux-x64-v0.18.2.2.tar.bz2
tar -xjf monero-gui-linux-x64-v0.18.2.2.tar.bz2
```

### 2. Configure Wallet RPC
```bash
# Start Monero daemon
./monerod --detach

# Start wallet RPC server
./monero-wallet-rpc --wallet-file your_wallet --password your_password \
    --rpc-bind-port 18082 --disable-rpc-login
```

### 3. Update Configuration
```json
{
    "monero": {
        "wallet_rpc_url": "http://localhost:18082/json_rpc",
        "wallet_address": "your_monero_address",
        "required_confirmations": 3
    }
}
```

## 🔐 Security Features

### Privacy Protection
- **No Email Required**: Username-only registration
- **No Tracking Cookies**: Session management without cookies
- **Monero Payments**: Private cryptocurrency transactions
- **Minimal Data Collection**: Only essential information stored

### Security Measures
- **Password Hashing**: Bcrypt hashing with salt
- **Input Validation**: Comprehensive sanitization
- **File Upload Security**: Type and size validation
- **Database Security**: Parameterized queries

### Access Control
- **Role-Based Access**: Regular and premium user tiers
- **Content Protection**: Premium content access control
- **Download Protection**: Token-based download system

## 🌍 Multi-Language Support

The platform supports 7 languages:
- **English** (en) - Default
- **Español** (es)
- **Русский** (ru)
- **Français** (fr)
- **Português** (pt)
- **中文** (zh)
- **日本語** (ja)

### Adding New Languages
1. Add translation to `app.py` in the `get_translation()` function
2. Add language option to language selector in templates
3. Update the `LANGUAGES` dictionary

## 📊 Database Schema

### Core Tables
- `users` - User accounts and authentication
- `videos` - Video metadata and content
- `categories` - Video categorization
- `video_tags` - Video tagging system

### User Features
- `user_favorites` - User favorite videos
- `user_watch_history` - Video watch history
- `video_ratings` - Video ratings and reviews
- `comments` - Video comments

### Payment System
- `monero_payments` - Payment transactions
- `token_transactions` - Token usage tracking

### Support System
- `support_tickets` - Customer support tickets
- `user_sessions` - Session management

## 🔧 Configuration

### Environment Variables
```bash
# Flask Configuration
export FLASK_APP=app.py
export FLASK_ENV=production
export SECRET_KEY=your_secret_key_here

# Database Configuration
export DATABASE_PATH=/opt/vidztube/data/vidztube.db
export VIDEO_STORAGE_PATH=/opt/vidztube/data/videos
export THUMBNAIL_STORAGE_PATH=/opt/vidztube/data/thumbnails

# Monero Configuration
export XMR_WALLET_ADDRESS=your_monero_address_here
export MONERO_WALLET_RPC=http://localhost:18082/json_rpc
```

### Configuration File
```json
{
    "site": {
        "name": "VIDZTUBE",
        "url": "http://localhost",
        "description": "Premium video streaming platform"
    },
    "database": {
        "path": "data/vidztube.db",
        "backup_enabled": true
    },
    "storage": {
        "video_path": "data/videos",
        "thumbnail_path": "data/thumbnails",
        "max_file_size": "16GB"
    },
    "monero": {
        "enabled": true,
        "wallet_address": "",
        "required_confirmations": 3,
        "min_payment": 0.01
    },
    "security": {
        "session_timeout": 86400,
        "password_min_length": 6,
        "max_login_attempts": 5
    }
}
```

## 🚀 Production Deployment

### 1. SSL Certificate
```bash
# Install certbot
sudo apt install certbot python3-certbot-nginx

# Generate certificate
sudo certbot --nginx -d yourdomain.com
```

### 2. Firewall Configuration
```bash
# Configure UFW
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable
```

### 3. Monitoring
```bash
# Install monitoring tools
sudo apt install htop iotop nethogs

# Set up log monitoring
tail -f /var/log/nginx/access.log
journalctl -u vidztube -f
```

### 4. Backup Strategy
```bash
# Create backup script
tee /opt/vidztube/backup.sh > /dev/null <<'EOF'
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backup/vidztube_$DATE"

mkdir -p $BACKUP_DIR

# Backup database
cp /opt/vidztube/data/vidztube.db $BACKUP_DIR/

# Backup videos (optional, may be large)
# cp -r /opt/vidztube/data/videos $BACKUP_DIR/

# Backup thumbnails
cp -r /opt/vidztube/data/thumbnails $BACKUP_DIR/

# Compress backup
tar -czf $BACKUP_DIR.tar.gz $BACKUP_DIR
rm -rf $BACKUP_DIR

# Keep only last 7 backups
find /backup/ -name "vidztube_*.tar.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_DIR.tar.gz"
EOF

chmod +x /opt/vidztube/backup.sh

# Add to crontab
echo "0 2 * * * /opt/vidztube/backup.sh" | sudo crontab -
```

## 📈 Performance Optimization

### 1. Database Optimization
```sql
-- Add indexes for better performance
CREATE INDEX idx_videos_category ON videos(category_id);
CREATE INDEX idx_videos_created ON videos(created_at);
CREATE INDEX idx_user_history_user ON user_watch_history(user_id);
CREATE INDEX idx_video_ratings_video ON video_ratings(video_id);
```

### 2. Nginx Optimization
```nginx
# Add to nginx configuration
location ~* \.(jpg|jpeg|png|gif|ico|css|js)$ {
    expires 1y;
    add_header Cache-Control "public, immutable";
}

location ~* \.(mp4|webm|ogg)$ {
    expires 7d;
    add_header Cache-Control "public";
}
```

### 3. Python Optimization
```python
# Use connection pooling for database
from sqlalchemy.pool import StaticPool

# Configure Flask with performance settings
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 86400
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 * 1024
```

## 🐛 Troubleshooting

### Common Issues

1. **Database Connection Error**
```bash
# Check database permissions
ls -la /opt/vidztube/data/vidztube.db
sudo chown $USER:$USER /opt/vidztube/data/vidztube.db
```

2. **Video Upload Issues**
```bash
# Check file permissions
chmod 644 /opt/vidztube/data/videos/*
chown $USER:$USER /opt/vidztube/data/videos/*

# Check nginx client_max_body_size
sudo nginx -t
```

3. **Monero Payment Issues**
```bash
# Check wallet RPC connection
curl -X POST http://localhost:18082/json_rpc \
  -d '{"jsonrpc":"2.0","id":"0","method":"get_balance"}' \
  -H 'Content-Type: application/json'
```

4. **Performance Issues**
```bash
# Check system resources
htop
iostat -x 1

# Optimize database
sqlite3 /opt/vidztube/data/vidztube.db "VACUUM;"
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- **Flask** - Web framework
- **Tailwind CSS** - CSS framework
- **Monero** - Privacy-focused cryptocurrency
- **SQLite** - Lightweight database
- **Nginx** - High-performance web server

## 📞 Support

- **Documentation**: Check this README and inline code comments
- **Issues**: Report bugs via GitHub Issues
- **Discussions**: Use GitHub Discussions for questions
- **Email**: support@vidztube.com (for premium users)

---

**VIDZTUBE** - Privacy-focused video streaming platform built with ❤️ for the privacy-conscious community.