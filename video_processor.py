#!/usr/bin/env python3
"""
VIDZTUBE Video Processing Module
Handles video upload, thumbnail generation, and metadata extraction
"""

import os
import sqlite3
import hashlib
import subprocess
import json
from pathlib import Path
from typing import Dict, Optional, Tuple
import logging
from PIL import Image
import ffmpeg

logger = logging.getLogger(__name__)

class VideoProcessor:
    """Video processing and management"""
    
    def __init__(self, video_storage_path: str, thumbnail_storage_path: str, db_path: str):
        self.video_storage_path = Path(video_storage_path)
        self.thumbnail_storage_path = Path(thumbnail_storage_path)
        self.db_path = db_path
        
        # Ensure directories exist
        self.video_storage_path.mkdir(parents=True, exist_ok=True)
        self.thumbnail_storage_path.mkdir(parents=True, exist_ok=True)
    
    def generate_video_hash(self, file_path: str) -> str:
        """Generate unique hash for video file"""
        hasher = hashlib.sha256()
        
        with open(file_path, 'rb') as f:
            # Read file in chunks for memory efficiency
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        
        return hasher.hexdigest()[:16]
    
    def get_video_metadata(self, file_path: str) -> Dict:
        """Extract video metadata using ffmpeg"""
        try:
            # Probe video file
            probe = ffmpeg.probe(file_path)
            
            video_stream = next((stream for stream in probe['streams'] 
                               if stream['codec_type'] == 'video'), None)
            
            audio_stream = next((stream for stream in probe['streams'] 
                               if stream['codec_type'] == 'audio'), None)
            
            format_info = probe.get('format', {})
            
            metadata = {
                'duration': float(format_info.get('duration', 0)),
                'size': int(format_info.get('size', 0)),
                'bitrate': int(format_info.get('bit_rate', 0)),
                'format_name': format_info.get('format_name', ''),
                'format_long_name': format_info.get('format_long_name', ''),
                'video_codec': video_stream.get('codec_name', '') if video_stream else '',
                'video_width': int(video_stream.get('width', 0)) if video_stream else 0,
                'video_height': int(video_stream.get('height', 0)) if video_stream else 0,
                'video_fps': eval(video_stream.get('r_frame_rate', '0/1')) if video_stream else 0,
                'audio_codec': audio_stream.get('codec_name', '') if audio_stream else '',
                'audio_channels': int(audio_stream.get('channels', 0)) if audio_stream else 0,
                'audio_sample_rate': int(audio_stream.get('sample_rate', 0)) if audio_stream else 0,
            }
            
            return metadata
            
        except Exception as e:
            logger.error(f"Error extracting video metadata: {e}")
            return {}
    
    def generate_thumbnail(self, video_path: str, output_path: str, 
                          timestamp: float = 10.0, width: int = 320, height: int = 180) -> bool:
        """Generate video thumbnail"""
        try:
            # Generate thumbnail using ffmpeg
            (
                ffmpeg
                .input(video_path, ss=timestamp)
                .filter('scale', width, height)
                .output(output_path, vframes=1, format='image2', vcodec='mjpeg')
                .overwrite_output()
                .run(capture_stdout=True, capture_stderr=True)
            )
            
            # Optimize thumbnail
            self.optimize_thumbnail(output_path)
            
            return True
            
        except ffmpeg.Error as e:
            logger.error(f"FFmpeg error generating thumbnail: {e.stderr.decode()}")
            return False
        except Exception as e:
            logger.error(f"Error generating thumbnail: {e}")
            return False
    
    def optimize_thumbnail(self, image_path: str, quality: int = 85) -> bool:
        """Optimize thumbnail image"""
        try:
            with Image.open(image_path) as img:
                # Convert to RGB if necessary
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')
                
                # Save with optimization
                img.save(image_path, 'JPEG', quality=quality, optimize=True)
            
            return True
            
        except Exception as e:
            logger.error(f"Error optimizing thumbnail: {e}")
            return False
    
    def generate_multiple_thumbnails(self, video_path: str, output_dir: str, 
                                   count: int = 3) -> List[str]:
        """Generate multiple thumbnails at different timestamps"""
        
        # Get video duration
        metadata = self.get_video_metadata(video_path)
        duration = metadata.get('duration', 0)
        
        if duration == 0:
            return []
        
        thumbnails = []
        timestamps = [duration * i / (count + 1) for i in range(1, count + 1)]
        
        for i, timestamp in enumerate(timestamps):
            thumbnail_path = os.path.join(output_dir, f"thumb_{i+1}.jpg")
            
            if self.generate_thumbnail(video_path, thumbnail_path, timestamp):
                thumbnails.append(f"thumb_{i+1}.jpg")
        
        return thumbnails
    
    def validate_video_file(self, file_path: str) -> Tuple[bool, str]:
        """Validate video file format and integrity"""
        
        # Check file exists
        if not os.path.exists(file_path):
            return False, "File does not exist"
        
        # Check file size (max 16GB)
        file_size = os.path.getsize(file_path)
        max_size = 16 * 1024 * 1024 * 1024  # 16GB
        
        if file_size > max_size:
            return False, f"File too large. Maximum size: 16GB"
        
        # Check file extension
        allowed_extensions = ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v']
        file_extension = os.path.splitext(file_path)[1].lower()
        
        if file_extension not in allowed_extensions:
            return False, f"Invalid file format. Allowed: {', '.join(allowed_extensions)}"
        
        # Try to probe file with ffmpeg
        try:
            probe = ffmpeg.probe(file_path)
            
            # Check if video stream exists
            video_streams = [s for s in probe['streams'] if s['codec_type'] == 'video']
            if not video_streams:
                return False, "No video stream found"
            
            # Check if file is corrupted
            duration = float(probe.get('format', {}).get('duration', 0))
            if duration == 0:
                return False, "Unable to determine video duration"
            
            return True, "Valid video file"
            
        except ffmpeg.Error as e:
            return False, f"Invalid or corrupted video file: {e.stderr.decode()}"
        except Exception as e:
            return False, f"Error validating file: {e}"
    
    def process_video_upload(self, file_path: str, title: str, description: str = "", 
                           category_id: int = None, tags: list = None, 
                           is_premium: bool = False, is_free: bool = False) -> Dict:
        """Process video upload and save to database"""
        
        # Validate video file
        is_valid, message = self.validate_video_file(file_path)
        if not is_valid:
            return {'error': message}
        
        # Generate unique filename
        video_hash = self.generate_video_hash(file_path)
        original_filename = os.path.basename(file_path)
        file_extension = os.path.splitext(original_filename)[1]
        unique_filename = f"{video_hash}{file_extension}"
        
        # Move video to storage
        destination_path = self.video_storage_path / unique_filename
        os.rename(file_path, destination_path)
        
        # Extract metadata
        metadata = self.get_video_metadata(str(destination_path))
        
        # Generate thumbnail
        thumbnail_filename = f"{video_hash}.jpg"
        thumbnail_path = self.thumbnail_storage_path / thumbnail_filename
        
        thumbnail_generated = self.generate_thumbnail(
            str(destination_path), 
            str(thumbnail_path)
        )
        
        if not thumbnail_generated:
            # Use default thumbnail
            thumbnail_filename = "default_thumbnail.jpg"
        
        # Insert into database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO videos 
                (title, description, filename, thumbnail, duration, 
                 is_premium, is_free, category_id, size)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                title,
                description,
                unique_filename,
                thumbnail_filename,
                int(metadata.get('duration', 0)),
                is_premium,
                is_free,
                category_id,
                metadata.get('size', 0)
            ))
            
            video_id = cursor.lastrowid
            
            # Add tags
            if tags:
                for tag in tags:
                    cursor.execute('''
                        INSERT INTO video_tags (video_id, tag_name)
                        VALUES (?, ?)
                    ''', (video_id, tag))
            
            conn.commit()
            
            return {
                'success': True,
                'video_id': video_id,
                'filename': unique_filename,
                'thumbnail': thumbnail_filename,
                'metadata': metadata
            }
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            
            # Clean up files
            if destination_path.exists():
                destination_path.unlink()
            if thumbnail_path.exists():
                thumbnail_path.unlink()
            
            return {'error': f'Database error: {e}'}
        
        finally:
            conn.close()
    
    def get_video_stream_url(self, video_id: int, user_id: int = None) -> str:
        """Get secure video stream URL"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get video info
            cursor.execute('''
                SELECT v.*, u.is_premium, u.tokens
                FROM videos v
                LEFT JOIN users u ON u.id = ?
                WHERE v.id = ?
            ''', (user_id, video_id))
            
            video = cursor.fetchone()
            
            if not video:
                return None
            
            # Check access permissions
            if video['is_premium'] and (not user_id or not video['is_premium']):
                return None
            
            # Generate secure token
            import secrets
            token = secrets.token_urlsafe(32)
            
            # Store token in database (optional)
            # cursor.execute('INSERT INTO video_tokens (video_id, user_id, token, expires_at) VALUES (?, ?, ?, ?)',
            #               (video_id, user_id, token, datetime.now() + timedelta(hours=24)))
            # conn.commit()
            
            # Return secure URL
            return f"/videos/{video['filename']}?token={token}"
            
        finally:
            conn.close()
    
    def update_video_stats(self, video_id: int, views_increment: int = 1) -> bool:
        """Update video statistics"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE videos 
                SET views = views + ?, last_accessed = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (views_increment, video_id))
            
            conn.commit()
            return cursor.rowcount > 0
            
        except Exception as e:
            logger.error(f"Error updating video stats: {e}")
            return False
        
        finally:
            conn.close()
    
    def delete_video(self, video_id: int) -> bool:
        """Delete video and associated files"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get video info
            cursor.execute('SELECT filename, thumbnail FROM videos WHERE id = ?', (video_id,))
            video = cursor.fetchone()
            
            if not video:
                return False
            
            # Delete from database
            cursor.execute('DELETE FROM videos WHERE id = ?', (video_id,))
            cursor.execute('DELETE FROM video_tags WHERE video_id = ?', (video_id,))
            cursor.execute('DELETE FROM user_favorites WHERE video_id = ?', (video_id,))
            cursor.execute('DELETE FROM user_watch_history WHERE video_id = ?', (video_id,))
            cursor.execute('DELETE FROM video_ratings WHERE video_id = ?', (video_id,))
            cursor.execute('DELETE FROM comments WHERE video_id = ?', (video_id,))
            
            conn.commit()
            
            # Delete files
            video_path = self.video_storage_path / video['filename']
            thumbnail_path = self.thumbnail_storage_path / video['thumbnail']
            
            if video_path.exists():
                video_path.unlink()
            
            if thumbnail_path.exists() and video['thumbnail'] != 'default_thumbnail.jpg':
                thumbnail_path.unlink()
            
            return True
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error deleting video: {e}")
            return False
        
        finally:
            conn.close()
    
    def get_storage_stats(self) -> Dict:
        """Get storage usage statistics"""
        
        try:
            # Calculate video storage
            video_size = sum(f.stat().st_size for f in self.video_storage_path.glob('**/*') if f.is_file())
            video_count = len(list(self.video_storage_path.glob('*')))
            
            # Calculate thumbnail storage
            thumbnail_size = sum(f.stat().st_size for f in self.thumbnail_storage_path.glob('**/*') if f.is_file())
            thumbnail_count = len(list(self.thumbnail_storage_path.glob('*')))
            
            return {
                'videos': {
                    'count': video_count,
                    'size': video_size,
                    'size_human': self._format_size(video_size)
                },
                'thumbnails': {
                    'count': thumbnail_count,
                    'size': thumbnail_size,
                    'size_human': self._format_size(thumbnail_size)
                },
                'total_size': video_size + thumbnail_size,
                'total_size_human': self._format_size(video_size + thumbnail_size)
            }
            
        except Exception as e:
            logger.error(f"Error getting storage stats: {e}")
            return {}
    
    def _format_size(self, size_bytes: int) -> str:
        """Format file size in human readable format"""
        
        if size_bytes == 0:
            return "0B"
        
        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = 0
        
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        
        return f"{size_bytes:.2f} {size_names[i]}"

def main():
    """Example usage and testing"""
    
    # Initialize video processor
    processor = VideoProcessor(
        video_storage_path="data/videos",
        thumbnail_storage_path="data/thumbnails",
        db_path="data/vidztube.db"
    )
    
    # Get storage stats
    stats = processor.get_storage_stats()
    print(f"Storage statistics: {stats}")
    
    # Test video validation
    test_video = "test_video.mp4"
    if os.path.exists(test_video):
        is_valid, message = processor.validate_video_file(test_video)
        print(f"Video validation: {is_valid} - {message}")
        
        if is_valid:
            # Extract metadata
            metadata = processor.get_video_metadata(test_video)
            print(f"Video metadata: {metadata}")
            
            # Generate thumbnail
            thumbnail_path = "test_thumbnail.jpg"
            if processor.generate_thumbnail(test_video, thumbnail_path):
                print("Thumbnail generated successfully")
            else:
                print("Failed to generate thumbnail")

if __name__ == "__main__":
    main()