#!/usr/bin/env python3
"""
VIDZTUBE Test Account Generator
Generates 100 premium test accounts for development and testing
"""

import sqlite3
import secrets
import string
from werkzeug.security import generate_password_hash
import time

def generate_username(index):
    """Generate a unique username"""
    prefixes = ['user', 'member', 'viewer', 'fan', 'premium', 'vip', 'star', 'pro']
    suffixes = ['123', '2024', 'vid', 'tube', 'watch', 'love', 'best', 'cool']
    
    prefix = prefixes[index % len(prefixes)]
    suffix = suffixes[(index // len(prefixes)) % len(suffixes)]
    number = index + 1
    
    return f"{prefix}{suffix}{number}"

def generate_password(length=12):
    """Generate a secure random password"""
    alphabet = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(secrets.choice(alphabet) for _ in range(length))
    return password

def create_test_accounts(db_path='data/vidztube.db', count=100):
    """Create test accounts in the database"""
    
    print(f"Creating {count} test accounts...")
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    accounts = []
    
    for i in range(count):
        username = generate_username(i)
        password = generate_password()
        
        # Create user with premium status and tokens
        try:
            cursor.execute('''
                INSERT INTO users (username, password_hash, is_premium, tokens)
                VALUES (?, ?, ?, ?)
            ''', (
                username,
                generate_password_hash(password),
                True,  # is_premium
                1000   # tokens
            ))
            
            accounts.append({
                'username': username,
                'password': password,
                'is_premium': True,
                'tokens': 1000
            })
            
            print(f"Created account {i+1}/{count}: {username}")
            
        except sqlite3.IntegrityError:
            print(f"Username {username} already exists, skipping...")
            continue
    
    conn.commit()
    conn.close()
    
    print(f"\nSuccessfully created {len(accounts)} test accounts!")
    
    # Save account details to file
    with open('test_accounts.txt', 'w') as f:
        f.write("VIDZTUBE Test Accounts\n")
        f.write("======================\n\n")
        f.write(f"Generated: {len(accounts)} accounts\n")
        f.write(f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Premium Accounts (All have 1000 tokens):\n")
        f.write("-----------------------------------------\n")
        
        for account in accounts:
            f.write(f"Username: {account['username']}\n")
            f.write(f"Password: {account['password']}\n")
            f.write(f"Premium: Yes\n")
            f.write(f"Tokens: {account['tokens']}\n")
            f.write("-" * 40 + "\n")
    
    print("Account details saved to test_accounts.txt")
    
    return accounts

def simulate_video_activity(db_path='data/vidztube.db', accounts_count=100):
    """Simulate video watching activity for test accounts"""
    
    print("\nSimulating video activity...")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get all video IDs
    cursor.execute('SELECT id FROM videos')
    videos = cursor.fetchall()
    
    if not videos:
        print("No videos found in database. Please add some videos first.")
        return
    
    # Get test user IDs
    cursor.execute('SELECT id FROM users WHERE is_premium = 1 LIMIT ?', (accounts_count,))
    users = cursor.fetchall()
    
    # Simulate watch history
    for user in users:
        user_id = user[0]
        
        # Watch 5-15 random videos
        import random
        watch_count = random.randint(5, 15)
        watched_videos = random.sample(videos, min(watch_count, len(videos)))
        
        for video in watched_videos:
            video_id = video[0]
            watch_duration = random.randint(60, 1800)  # 1-30 minutes
            
            cursor.execute('''
                INSERT OR IGNORE INTO user_watch_history (user_id, video_id, watch_duration)
                VALUES (?, ?, ?)
            ''', (user_id, video_id, watch_duration))
    
    conn.commit()
    conn.close()
    
    print("Video activity simulation completed!")

def simulate_ratings(db_path='data/vidztube.db', accounts_count=100):
    """Simulate video ratings for test accounts"""
    
    print("\nSimulating video ratings...")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get premium videos
    cursor.execute('SELECT id FROM videos WHERE is_premium = 1')
    premium_videos = cursor.fetchall()
    
    if not premium_videos:
        print("No premium videos found.")
        return
    
    # Get test user IDs
    cursor.execute('SELECT id FROM users WHERE is_premium = 1 LIMIT ?', (accounts_count,))
    users = cursor.fetchall()
    
    # Simulate ratings
    import random
    
    for user in users:
        user_id = user[0]
        
        # Rate 3-8 random premium videos
        rate_count = random.randint(3, 8)
        rated_videos = random.sample(premium_videos, min(rate_count, len(premium_videos)))
        
        for video in rated_videos:
            video_id = video[0]
            rating = random.randint(3, 5)  # Mostly positive ratings
            
            cursor.execute('''
                INSERT OR IGNORE INTO video_ratings (user_id, video_id, rating)
                VALUES (?, ?, ?)
            ''', (user_id, video_id, rating))
    
    conn.commit()
    conn.close()
    
    print("Video ratings simulation completed!")

def simulate_favorites(db_path='data/vidztube.db', accounts_count=100):
    """Simulate favorite videos for test accounts"""
    
    print("\nSimulating favorite videos...")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get all videos
    cursor.execute('SELECT id FROM videos')
    videos = cursor.fetchall()
    
    if not videos:
        print("No videos found.")
        return
    
    # Get test user IDs
    cursor.execute('SELECT id FROM users WHERE is_premium = 1 LIMIT ?', (accounts_count,))
    users = cursor.fetchall()
    
    # Simulate favorites
    import random
    
    for user in users:
        user_id = user[0]
        
        # Favorite 2-6 random videos
        fav_count = random.randint(2, 6)
        fav_videos = random.sample(videos, min(fav_count, len(videos)))
        
        for video in fav_videos:
            video_id = video[0]
            
            cursor.execute('''
                INSERT OR IGNORE INTO user_favorites (user_id, video_id)
                VALUES (?, ?)
            ''', (user_id, video_id))
    
    conn.commit()
    conn.close()
    
    print("Favorite videos simulation completed!")

def main():
    """Main function to generate test accounts and simulate activity"""
    
    print("VIDZTUBE Test Account Generator")
    print("================================")
    
    # Check if database exists
    import os
    if not os.path.exists('data/vidztube.db'):
        print("Database not found. Please run the application first to create the database.")
        return
    
    # Generate test accounts
    accounts = create_test_accounts(count=100)
    
    # Simulate activity
    if accounts:
        simulate_video_activity(accounts_count=len(accounts))
        simulate_ratings(accounts_count=len(accounts))
        simulate_favorites(accounts_count=len(accounts))
    
    print("\n" + "="*50)
    print("TEST ACCOUNT GENERATION COMPLETE!")
    print("="*50)
    print(f"✓ {len(accounts)} premium accounts created")
    print("✓ Video watch history simulated")
    print("✓ Video ratings simulated")
    print("✓ Favorite videos simulated")
    print("\nUse these accounts to test the platform:")
    print("- Login with any username from test_accounts.txt")
    print("- All accounts have premium access")
    print("- All accounts have 1000 tokens")
    print("- Accounts have realistic activity history")

if __name__ == "__main__":
    main()