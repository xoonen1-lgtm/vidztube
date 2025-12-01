#!/usr/bin/env python3
"""
VIDZTUBE - Premium Video Streaming Platform
Backend implementation using Flask without JavaScript frontend
"""

import os
import sqlite3
import hashlib
import secrets
import time
import json
import re
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect, url_for, 
    session, flash, send_file, abort, jsonify, make_response
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# Import Monero integration modules
try:
    import requests
    from monero.address import Address
    from monero.seed import Seed
except ImportError:
    print("Warning: Monero libraries not installed. Payment features will be disabled.")

# Configuration
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_urlsafe(32)
    DATABASE_PATH = os.environ.get('DATABASE_PATH') or 'data/vidztube.db'
    VIDEO_STORAGE_PATH = os.environ.get('VIDEO_STORAGE_PATH') or 'data/videos'
    THUMBNAIL_STORAGE_PATH = os.environ.get('THUMBNAIL_STORAGE_PATH') or 'data/thumbnails'
    UPLOAD_FOLDER = 'data/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024 * 1024  # 16GB max file size
    SESSION_TIMEOUT = 86400  # 24 hours
    
    # Monero settings
    MONERO_WALLET_RPC = os.environ.get('MONERO_WALLET_RPC') or 'http://localhost:18082/json_rpc'
    MONERO_DAEMON_RPC = os.environ.get('MONERO_DAEMON_RPC') or 'http://localhost:18081/json_rpc'
    XMR_WALLET_ADDRESS = os.environ.get('XMR_WALLET_ADDRESS') or ''
    
    # Site settings
    SITE_NAME = "VIDZTUBE"
    TOKENS_PER_DOLLAR = 100
    MIN_PAYMENT_XMR = 0.01
    REQUIRED_CONFIRMATIONS = 3

app = Flask(__name__)
app.config.from_object(Config)

# Ensure directories exist
Path(app.config['DATABASE_PATH']).parent.mkdir(parents=True, exist_ok=True)
Path(app.config['VIDEO_STORAGE_PATH']).mkdir(parents=True, exist_ok=True)
Path(app.config['THUMBNAIL_STORAGE_PATH']).mkdir(parents=True, exist_ok=True)
Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)

# Database connection
def get_db():
    """Get database connection"""
    db = sqlite3.connect(app.config['DATABASE_PATH'])
    db.row_factory = sqlite3.Row
    return db

def init_db():
    """Initialize database with schema"""
    with app.app_context():
        db = get_db()
        with open('database_schema.sql', 'r') as f:
            db.executescript(f.read())
        db.commit()

# Session management without cookies
def create_session(user_id, ip_address=None, user_agent=None):
    """Create user session without cookies"""
    db = get_db()
    session_token = secrets.token_urlsafe(32)
    expires_at = datetime.now() + timedelta(seconds=app.config['SESSION_TIMEOUT'])
    
    db.execute('''
        INSERT INTO user_sessions (user_id, session_token, ip_address, user_agent, expires_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, session_token, ip_address, user_agent, expires_at))
    db.commit()
    
    return session_token

def get_user_from_session(session_token):
    """Get user from session token"""
    if not session_token:
        return None
    
    db = get_db()
    user = db.execute('''
        SELECT u.* FROM users u
        JOIN user_sessions s ON u.id = s.user_id
        WHERE s.session_token = ? AND s.is_active = TRUE AND s.expires_at > datetime('now')
    ''', (session_token,)).fetchone()
    
    return user

def require_login(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.headers.get('X-Session-Token') or request.args.get('session_token')
        user = get_user_from_session(session_token)
        
        if not user:
            if request.is_json:
                return jsonify({'error': 'Authentication required'}), 401
            else:
                flash('Please login to access this page', 'warning')
                return redirect(url_for('login', next=request.url))
        
        request.current_user = user
        return f(*args, **kwargs)
    
    return decorated_function

def require_premium(f):
    """Decorator to require premium account"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not hasattr(request, 'current_user') or not request.current_user:
            if request.is_json:
                return jsonify({'error': 'Authentication required'}), 401
            else:
                return redirect(url_for('login'))
        
        if not request.current_user['is_premium']:
            if request.is_json:
                return jsonify({'error': 'Premium account required'}), 403
            else:
                flash('Premium account required for this content', 'warning')
                return redirect(url_for('premium_required'))
        
        return f(*args, **kwargs)
    
    return decorated_function

# Language support
LANGUAGES = {
    'en': 'English',
    'es': 'Español',
    'ru': 'Русский',
    'fr': 'Français',
    'pt': 'Português',
    'zh': '中文',
    'ja': '日本語'
}

def get_translation(lang='en'):
    """Get translation dictionary for language"""
    translations = {
        'en': {
            'site_title': 'VIDZTUBE - Premium Video Streaming',
            'home': 'Home',
            'videos': 'Videos',
            'free_videos': 'Free Videos',
            'premium_videos': 'Premium Videos',
            'login': 'Login',
            'register': 'Register',
            'logout': 'Logout',
            'account': 'Account',
            'settings': 'Settings',
            'favorites': 'Favorites',
            'history': 'History',
            'premium': 'Premium',
            'tokens': 'Tokens',
            'upload': 'Upload',
            'search': 'Search',
            'categories': 'Categories',
            'tags': 'Tags',
            'description': 'Description',
            'duration': 'Duration',
            'views': 'Views',
            'rating': 'Rating',
            'download': 'Download',
            'add_to_favorites': 'Add to Favorites',
            'remove_from_favorites': 'Remove from Favorites',
            'watch_later': 'Watch Later',
            'share': 'Share',
            'report': 'Report',
            'comment': 'Comment',
            'comments': 'Comments',
            'post_comment': 'Post Comment',
            'username': 'Username',
            'password': 'Password',
            'confirm_password': 'Confirm Password',
            'email_optional': 'Email (Optional)',
            'captcha': 'Captcha',
            'submit': 'Submit',
            'cancel': 'Cancel',
            'save': 'Save',
            'delete': 'Delete',
            'edit': 'Edit',
            'update': 'Update',
            'create_account': 'Create Account',
            'already_have_account': 'Already have an account?',
            'dont_have_account': "Don't have an account?",
            'forgot_password': 'Forgot Password?',
            'remember_me': 'Remember Me',
            'premium_required': 'Premium Account Required',
            'premium_content': 'This content requires a premium account',
            'upgrade_to_premium': 'Upgrade to Premium',
            'payment_with_monero': 'Payment with Monero (XMR)',
            'monero_address': 'Monero Address',
            'payment_amount': 'Payment Amount',
            'transaction_id': 'Transaction ID',
            'confirm_payment': 'Confirm Payment',
            'payment_instructions': 'Send the exact amount to the address shown below',
            'waiting_for_confirmation': 'Waiting for blockchain confirmation...',
            'payment_confirmed': 'Payment confirmed! Your account has been upgraded.',
            'tokens_balance': 'Tokens Balance',
            'buy_tokens': 'Buy Tokens',
            'tokens_price': '1 USD = 100 Tokens',
            'insufficient_tokens': 'Insufficient tokens',
            'video_requires_tokens': 'This video requires {tokens} tokens to download',
            'confirm_download': 'Confirm Download',
            'download_started': 'Download started',
            'no_favorites': 'No favorite videos yet',
            'no_history': 'No watch history yet',
            'no_videos': 'No videos found',
            'no_results': 'No results found',
            'search_results': 'Search Results',
            'sort_by': 'Sort By',
            'newest': 'Newest',
            'oldest': 'Oldest',
            'most_viewed': 'Most Viewed',
            'highest_rated': 'Highest Rated',
            'longest': 'Longest',
            'shortest': 'Shortest',
            'filter_by_category': 'Filter by Category',
            'filter_by_tags': 'Filter by Tags',
            'all_categories': 'All Categories',
            'all_tags': 'All Tags',
            'support': 'Support',
            'contact_support': 'Contact Support',
            'ticket_subject': 'Subject',
            'ticket_message': 'Message',
            'submit_ticket': 'Submit Ticket',
            'ticket_submitted': 'Support ticket submitted successfully',
            'my_tickets': 'My Support Tickets',
            'ticket_status_open': 'Open',
            'ticket_status_in_progress': 'In Progress',
            'ticket_status_resolved': 'Resolved',
            'ticket_status_closed': 'Closed',
            'language': 'Language',
            'select_language': 'Select Language',
            'dark_mode': 'Dark Mode',
            'light_mode': 'Light Mode',
            'terms_of_service': 'Terms of Service',
            'privacy_policy': 'Privacy Policy',
            'about': 'About',
            'help': 'Help',
            'faq': 'FAQ'
        },
        'es': {
            'site_title': 'VIDZTUBE - Streaming de Video Premium',
            'home': 'Inicio',
            'videos': 'Videos',
            'free_videos': 'Videos Gratis',
            'premium_videos': 'Videos Premium',
            'login': 'Iniciar Sesión',
            'register': 'Registrarse',
            'logout': 'Cerrar Sesión',
            'account': 'Cuenta',
            'settings': 'Configuración',
            'favorites': 'Favoritos',
            'history': 'Historial',
            'premium': 'Premium',
            'tokens': 'Tokens',
            'upload': 'Subir',
            'search': 'Buscar',
            'categories': 'Categorías',
            'tags': 'Etiquetas',
            'description': 'Descripción',
            'duration': 'Duración',
            'views': 'Vistas',
            'rating': 'Calificación',
            'download': 'Descargar',
            'add_to_favorites': 'Añadir a Favoritos',
            'remove_from_favorites': 'Eliminar de Favoritos',
            'watch_later': 'Ver Más Tarde',
            'share': 'Compartir',
            'report': 'Reportar',
            'comment': 'Comentar',
            'comments': 'Comentarios',
            'post_comment': 'Publicar Comentario',
            'username': 'Nombre de Usuario',
            'password': 'Contraseña',
            'confirm_password': 'Confirmar Contraseña',
            'email_optional': 'Email (Opcional)',
            'captcha': 'Captcha',
            'submit': 'Enviar',
            'cancel': 'Cancelar',
            'save': 'Guardar',
            'delete': 'Eliminar',
            'edit': 'Editar',
            'update': 'Actualizar',
            'create_account': 'Crear Cuenta',
            'already_have_account': '¿Ya tienes una cuenta?',
            'dont_have_account': '¿No tienes una cuenta?',
            'forgot_password': '¿Olvidaste tu contraseña?',
            'remember_me': 'Recordarme',
            'premium_required': 'Se Requiere Cuenta Premium',
            'premium_content': 'Este contenido requiere una cuenta premium',
            'upgrade_to_premium': 'Actualizar a Premium',
            'payment_with_monero': 'Pago con Monero (XMR)',
            'monero_address': 'Dirección Monero',
            'payment_amount': 'Monto del Pago',
            'transaction_id': 'ID de Transacción',
            'confirm_payment': 'Confirmar Pago',
            'payment_instructions': 'Envía la cantidad exacta a la dirección mostrada abajo',
            'waiting_for_confirmation': 'Esperando confirmación de blockchain...',
            'payment_confirmed': '¡Pago confirmado! Tu cuenta ha sido actualizada.',
            'tokens_balance': 'Balance de Tokens',
            'buy_tokens': 'Comprar Tokens',
            'tokens_price': '1 USD = 100 Tokens',
            'insufficient_tokens': 'Tokens insuficientes',
            'video_requires_tokens': 'Este video requiere {tokens} tokens para descargar',
            'confirm_download': 'Confirmar Descarga',
            'download_started': 'Descarga iniciada',
            'no_favorites': 'Aún no tienes videos favoritos',
            'no_history': 'Aún no tienes historial de reproducción',
            'no_videos': 'No se encontraron videos',
            'no_results': 'No se encontraron resultados',
            'search_results': 'Resultados de Búsqueda',
            'sort_by': 'Ordenar Por',
            'newest': 'Más Nuevo',
            'oldest': 'Más Antiguo',
            'most_viewed': 'Más Visto',
            'highest_rated': 'Mejor Calificado',
            'longest': 'Más Largo',
            'shortest': 'Más Corto',
            'filter_by_category': 'Filtrar por Categoría',
            'filter_by_tags': 'Filtrar por Etiquetas',
            'all_categories': 'Todas las Categorías',
            'all_tags': 'Todas las Etiquetas',
            'support': 'Soporte',
            'contact_support': 'Contactar Soporte',
            'ticket_subject': 'Asunto',
            'ticket_message': 'Mensaje',
            'submit_ticket': 'Enviar Ticket',
            'ticket_submitted': 'Ticket de soporte enviado exitosamente',
            'my_tickets': 'Mis Tickets de Soporte',
            'ticket_status_open': 'Abierto',
            'ticket_status_in_progress': 'En Progreso',
            'ticket_status_resolved': 'Resuelto',
            'ticket_status_closed': 'Cerrado',
            'language': 'Idioma',
            'select_language': 'Seleccionar Idioma',
            'dark_mode': 'Modo Oscuro',
            'light_mode': 'Modo Claro',
            'terms_of_service': 'Términos de Servicio',
            'privacy_policy': 'Política de Privacidad',
            'about': 'Acerca de',
            'help': 'Ayuda',
            'faq': 'Preguntas Frecuentes'
        }
    }
    return translations.get(lang, translations['en'])

# Routes
@app.route('/')
def index():
    """Home page with featured videos"""
    db = get_db()
    
    # Get featured premium videos
    featured_videos = db.execute('''
        SELECT v.*, c.name as category_name,
               (SELECT AVG(rating) FROM video_ratings WHERE video_id = v.id) as avg_rating,
               (SELECT COUNT(*) FROM video_ratings WHERE video_id = v.id) as rating_count
        FROM videos v
        LEFT JOIN categories c ON v.category_id = c.id
        WHERE v.is_premium = TRUE
        ORDER BY v.views DESC, v.created_at DESC
        LIMIT 12
    ''').fetchall()
    
    # Get free videos
    free_videos = db.execute('''
        SELECT v.*, c.name as category_name
        FROM videos v
        LEFT JOIN categories c ON v.category_id = c.id
        WHERE v.is_free = TRUE
        ORDER BY v.created_at DESC
        LIMIT 8
    ''').fetchall()
    
    # Get categories
    categories = db.execute('SELECT * FROM categories ORDER BY name').fetchall()
    
    # Get current user if logged in
    session_token = request.headers.get('X-Session-Token') or request.args.get('session_token')
    current_user = get_user_from_session(session_token)
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('index.html',
                         featured_videos=featured_videos,
                         free_videos=free_videos,
                         categories=categories,
                         current_user=current_user,
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('Username and password are required', 'error')
            return redirect(url_for('login'))
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        
        if user and check_password_hash(user['password_hash'], password):
            # Create session
            session_token = create_session(user['id'], request.remote_addr, request.user_agent.string)
            
            # Update last login
            db.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', (user['id'],))
            db.commit()
            
            flash('Login successful!', 'success')
            next_page = request.args.get('next')
            if next_page:
                return redirect(f"{next_page}?session_token={session_token}")
            else:
                return redirect(url_for('dashboard', session_token=session_token))
        else:
            flash('Invalid username or password', 'error')
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('login.html', translations=trans, languages=LANGUAGES, current_lang=lang)

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration with captcha"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        captcha_response = request.form.get('captcha')
        
        # Verify captcha (simple math problem)
        expected_captcha = session.get('captcha_answer')
        if not expected_captcha or str(captcha_response) != str(expected_captcha):
            flash('Invalid captcha answer', 'error')
            return redirect(url_for('register'))
        
        # Validate input
        if not username or not password:
            flash('Username and password are required', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return redirect(url_for('register'))
        
        if len(username) < 3 or len(username) > 50:
            flash('Username must be between 3 and 50 characters', 'error')
            return redirect(url_for('register'))
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'error')
            return redirect(url_for('register'))
        
        # Check if username exists
        db = get_db()
        existing_user = db.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
        
        if existing_user:
            flash('Username already exists', 'error')
            return redirect(url_for('register'))
        
        # Create user
        password_hash = generate_password_hash(password)
        db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, password_hash))
        db.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    # Generate captcha
    import random
    num1 = random.randint(1, 10)
    num2 = random.randint(1, 10)
    captcha_answer = num1 + num2
    session['captcha_answer'] = captcha_answer
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('register.html', 
                         captcha_question=f"{num1} + {num2} = ?",
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/logout')
def logout():
    """User logout"""
    session_token = request.headers.get('X-Session-Token') or request.args.get('session_token')
    
    if session_token:
        db = get_db()
        db.execute('UPDATE user_sessions SET is_active = FALSE WHERE session_token = ?', (session_token,))
        db.commit()
    
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
@require_login
def dashboard():
    """User dashboard"""
    db = get_db()
    current_user = request.current_user
    
    # Get user's favorite videos
    favorites = db.execute('''
        SELECT v.* FROM videos v
        JOIN user_favorites f ON v.id = f.video_id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
    ''', (current_user['id'],)).fetchall()
    
    # Get watch history
    history = db.execute('''
        SELECT v.*, h.watched_at, h.watch_duration FROM videos v
        JOIN user_watch_history h ON v.id = h.video_id
        WHERE h.user_id = ?
        ORDER BY h.watched_at DESC
        LIMIT 20
    ''', (current_user['id'],)).fetchall()
    
    # Get user statistics
    stats = {
        'total_favorites': db.execute('SELECT COUNT(*) FROM user_favorites WHERE user_id = ?', (current_user['id'],)).fetchone()[0],
        'total_watched': db.execute('SELECT COUNT(*) FROM user_watch_history WHERE user_id = ?', (current_user['id'],)).fetchone()[0],
        'total_tokens': current_user['tokens'],
        'is_premium': current_user['is_premium']
    }
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('dashboard.html',
                         current_user=current_user,
                         favorites=favorites,
                         history=history,
                         stats=stats,
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/videos')
def videos():
    """Video listing page"""
    db = get_db()
    
    # Get query parameters
    category = request.args.get('category')
    tags = request.args.get('tags')
    search = request.args.get('search')
    sort = request.args.get('sort', 'newest')
    page = int(request.args.get('page', 1))
    per_page = 20
    
    # Build query
    query = '''
        SELECT v.*, c.name as category_name,
               (SELECT AVG(rating) FROM video_ratings WHERE video_id = v.id) as avg_rating,
               (SELECT COUNT(*) FROM video_ratings WHERE video_id = v.id) as rating_count
        FROM videos v
        LEFT JOIN categories c ON v.category_id = c.id
        WHERE 1=1
    '''
    params = []
    
    if category:
        query += ' AND c.slug = ?'
        params.append(category)
    
    if search:
        query += ' AND (v.title LIKE ? OR v.description LIKE ?'
        search_term = f'%{search}%'
        params.extend([search_term, search_term])
        
        if tags:
            query += ' OR v.id IN (SELECT video_id FROM video_tags WHERE tag_name LIKE ?)'
            params.append(search_term)
        
        query += ')'
    
    if tags:
        query += ' AND v.id IN (SELECT video_id FROM video_tags WHERE tag_name LIKE ?)'
        params.append(f'%{tags}%')
    
    # Sorting
    if sort == 'newest':
        query += ' ORDER BY v.created_at DESC'
    elif sort == 'oldest':
        query += ' ORDER BY v.created_at ASC'
    elif sort == 'most_viewed':
        query += ' ORDER BY v.views DESC'
    elif sort == 'highest_rated':
        query += ' ORDER BY avg_rating DESC NULLS LAST'
    elif sort == 'longest':
        query += ' ORDER BY v.duration DESC'
    elif sort == 'shortest':
        query += ' ORDER BY v.duration ASC'
    
    # Pagination
    offset = (page - 1) * per_page
    query += ' LIMIT ? OFFSET ?'
    params.extend([per_page, offset])
    
    videos = db.execute(query, params).fetchall()
    
    # Get total count for pagination
    count_query = 'SELECT COUNT(*) FROM videos v LEFT JOIN categories c ON v.category_id = c.id WHERE 1=1'
    count_params = []
    
    if category:
        count_query += ' AND c.slug = ?'
        count_params.append(category)
    
    if search:
        count_query += ' AND (v.title LIKE ? OR v.description LIKE ?'
        search_term = f'%{search}%'
        count_params.extend([search_term, search_term])
        
        if tags:
            count_query += ' OR v.id IN (SELECT video_id FROM video_tags WHERE tag_name LIKE ?)'
            count_params.append(search_term)
        
        count_query += ')'
    
    total_videos = db.execute(count_query, count_params).fetchone()[0]
    total_pages = (total_videos + per_page - 1) // per_page
    
    # Get categories for filter
    categories = db.execute('SELECT * FROM categories ORDER BY name').fetchall()
    
    # Get current user
    session_token = request.headers.get('X-Session-Token') or request.args.get('session_token')
    current_user = get_user_from_session(session_token)
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('videos.html',
                         videos=videos,
                         categories=categories,
                         current_user=current_user,
                         pagination={
                             'page': page,
                             'total_pages': total_pages,
                             'total_videos': total_videos
                         },
                         filters={
                             'category': category,
                             'tags': tags,
                             'search': search,
                             'sort': sort
                         },
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/video/<int:video_id>')
def video_detail(video_id):
    """Video detail page"""
    db = get_db()
    
    # Get video
    video = db.execute('''
        SELECT v.*, c.name as category_name,
               (SELECT AVG(rating) FROM video_ratings WHERE video_id = v.id) as avg_rating,
               (SELECT COUNT(*) FROM video_ratings WHERE video_id = v.id) as rating_count
        FROM videos v
        LEFT JOIN categories c ON v.category_id = c.id
        WHERE v.id = ?
    ''', (video_id,)).fetchone()
    
    if not video:
        abort(404)
    
    # Check access
    session_token = request.headers.get('X-Session-Token') or request.args.get('session_token')
    current_user = get_user_from_session(session_token)
    
    if video['is_premium'] and (not current_user or not current_user['is_premium']):
        flash('This video requires a premium account', 'warning')
        return redirect(url_for('premium_required'))
    
    # Get video tags
    tags = db.execute('SELECT tag_name FROM video_tags WHERE video_id = ?', (video_id,)).fetchall()
    
    # Get comments (for premium videos)
    comments = []
    if video['is_premium']:
        comments = db.execute('''
            SELECT c.*, u.username FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.video_id = ?
            ORDER BY c.created_at DESC
        ''', (video_id,)).fetchall()
    
    # Update view count
    db.execute('UPDATE videos SET views = views + 1 WHERE id = ?', (video_id,))
    
    # Add to watch history if logged in
    if current_user:
        db.execute('''
            INSERT OR REPLACE INTO user_watch_history (user_id, video_id, watch_duration)
            VALUES (?, ?, 0)
        ''', (current_user['id'], video_id))
    
    db.commit()
    
    # Check if video is favorited
    is_favorited = False
    if current_user:
        favorite = db.execute('SELECT id FROM user_favorites WHERE user_id = ? AND video_id = ?', 
                            (current_user['id'], video_id)).fetchone()
        is_favorited = favorite is not None
    
    # Get user rating if exists
    user_rating = None
    if current_user:
        rating = db.execute('SELECT rating FROM video_ratings WHERE user_id = ? AND video_id = ?', 
                          (current_user['id'], video_id)).fetchone()
        user_rating = rating['rating'] if rating else None
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('video_detail.html',
                         video=video,
                         tags=tags,
                         comments=comments,
                         current_user=current_user,
                         is_favorited=is_favorited,
                         user_rating=user_rating,
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/video/<int:video_id>/download')
@require_premium
def download_video(video_id):
    """Download video (premium only)"""
    db = get_db()
    current_user = request.current_user
    
    # Get video
    video = db.execute('SELECT * FROM videos WHERE id = ?', (video_id,)).fetchone()
    
    if not video:
        abort(404)
    
    # Check if user has enough tokens
    if current_user['tokens'] < 100:
        flash('Insufficient tokens for download', 'error')
        return redirect(url_for('buy_tokens'))
    
    # Deduct tokens
    db.execute('UPDATE users SET tokens = tokens - 100 WHERE id = ?', (current_user['id'],))
    
    # Record token transaction
    db.execute('''
        INSERT INTO token_transactions (user_id, video_id, tokens_spent, transaction_type, description)
        VALUES (?, ?, ?, 'download', 'Video download')
    ''', (current_user['id'], video_id, 100))
    
    db.commit()
    
    # Send file
    video_path = os.path.join(app.config['VIDEO_STORAGE_PATH'], video['filename'])
    
    if os.path.exists(video_path):
        return send_file(video_path, as_attachment=True, download_name=video['title'] + '.mp4')
    else:
        abort(404)

@app.route('/toggle_favorite/<int:video_id>', methods=['POST'])
@require_login
def toggle_favorite(video_id):
    """Toggle video favorite status"""
    db = get_db()
    current_user = request.current_user
    
    # Check if already favorited
    existing = db.execute('SELECT id FROM user_favorites WHERE user_id = ? AND video_id = ?', 
                         (current_user['id'], video_id)).fetchone()
    
    if existing:
        db.execute('DELETE FROM user_favorites WHERE user_id = ? AND video_id = ?', 
                  (current_user['id'], video_id))
        action = 'removed'
    else:
        db.execute('INSERT INTO user_favorites (user_id, video_id) VALUES (?, ?)', 
                  (current_user['id'], video_id))
        action = 'added'
    
    db.commit()
    
    if request.is_json:
        return jsonify({'success': True, 'action': action})
    else:
        flash(f'Video {action} from favorites', 'success')
        return redirect(url_for('video_detail', video_id=video_id))

@app.route('/rate_video/<int:video_id>', methods=['POST'])
@require_premium
def rate_video(video_id):
    """Rate video (premium only)"""
    db = get_db()
    current_user = request.current_user
    
    rating = request.form.get('rating')
    
    if not rating or not rating.isdigit() or not (1 <= int(rating) <= 5):
        return jsonify({'error': 'Invalid rating'}), 400
    
    rating = int(rating)
    
    # Check if video exists and is premium
    video = db.execute('SELECT * FROM videos WHERE id = ? AND is_premium = TRUE', (video_id,)).fetchone()
    
    if not video:
        return jsonify({'error': 'Video not found or not premium'}), 404
    
    # Insert or update rating
    db.execute('''
        INSERT OR REPLACE INTO video_ratings (user_id, video_id, rating)
        VALUES (?, ?, ?)
    ''', (current_user['id'], video_id, rating))
    
    db.commit()
    
    if request.is_json:
        return jsonify({'success': True, 'rating': rating})
    else:
        flash('Rating submitted successfully', 'success')
        return redirect(url_for('video_detail', video_id=video_id))

@app.route('/premium')
def premium_required():
    """Premium required page"""
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('premium_required.html',
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/upgrade', methods=['GET', 'POST'])
@require_login
def upgrade_to_premium():
    """Upgrade to premium with Monero payment"""
    db = get_db()
    current_user = request.current_user
    
    if current_user['is_premium']:
        flash('You already have a premium account', 'info')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        amount_usd = float(request.form.get('amount', 10.0))
        
        # Get XMR price
        xmr_price_usd = 150.0  # Should be fetched from API
        amount_xmr = amount_usd / xmr_price_usd
        
        # Generate unique payment address
        payment_address = app.config['XMR_WALLET_ADDRESS']
        if not payment_address:
            flash('Payment system not configured', 'error')
            return redirect(url_for('upgrade_to_premium'))
        
        # Create payment record
        transaction_id = secrets.token_hex(16)
        db.execute('''
            INSERT INTO monero_payments (user_id, transaction_id, payment_address, amount_xmr, amount_usd, tokens_granted)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (current_user['id'], transaction_id, payment_address, amount_xmr, amount_usd, amount_usd * 100))
        
        db.commit()
        
        flash('Payment instructions generated', 'info')
        return redirect(url_for('payment_status', transaction_id=transaction_id))
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('upgrade.html',
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/payment/<transaction_id>')
@require_login
def payment_status(transaction_id):
    """Check payment status"""
    db = get_db()
    current_user = request.current_user
    
    payment = db.execute('''
        SELECT * FROM monero_payments
        WHERE transaction_id = ? AND user_id = ?
    ''', (transaction_id, current_user['id'])).fetchone()
    
    if not payment:
        abort(404)
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('payment_status.html',
                         payment=payment,
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/buy_tokens', methods=['GET', 'POST'])
@require_login
def buy_tokens():
    """Buy tokens with Monero"""
    db = get_db()
    current_user = request.current_user
    
    if request.method == 'POST':
        amount_usd = float(request.form.get('amount', 10.0))
        
        # Get XMR price
        xmr_price_usd = 150.0  # Should be fetched from API
        amount_xmr = amount_usd / xmr_price_usd
        tokens = int(amount_usd * 100)
        
        # Generate payment
        payment_address = app.config['XMR_WALLET_ADDRESS']
        if not payment_address:
            flash('Payment system not configured', 'error')
            return redirect(url_for('buy_tokens'))
        
        transaction_id = secrets.token_hex(16)
        db.execute('''
            INSERT INTO monero_payments (user_id, transaction_id, payment_address, amount_xmr, amount_usd, tokens_granted)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (current_user['id'], transaction_id, payment_address, amount_xmr, amount_usd, tokens))
        
        db.commit()
        
        return redirect(url_for('payment_status', transaction_id=transaction_id))
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('buy_tokens.html',
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/support', methods=['GET', 'POST'])
@require_login
def support():
    """Support tickets"""
    db = get_db()
    current_user = request.current_user
    
    if request.method == 'POST':
        subject = request.form.get('subject')
        message = request.form.get('message')
        priority = request.form.get('priority', 'medium')
        
        if not subject or not message:
            flash('Subject and message are required', 'error')
            return redirect(url_for('support'))
        
        db.execute('''
            INSERT INTO support_tickets (user_id, subject, message, priority)
            VALUES (?, ?, ?, ?)
        ''', (current_user['id'], subject, message, priority))
        db.commit()
        
        flash('Support ticket submitted successfully', 'success')
        return redirect(url_for('support'))
    
    # Get user's tickets
    tickets = db.execute('''
        SELECT * FROM support_tickets
        WHERE user_id = ?
        ORDER BY created_at DESC
    ''', (current_user['id'],)).fetchall()
    
    lang = request.args.get('lang', 'en')
    trans = get_translation(lang)
    
    return render_template('support.html',
                         tickets=tickets,
                         translations=trans,
                         languages=LANGUAGES,
                         current_lang=lang)

@app.route('/api/check_payment/<transaction_id>')
@require_login
def check_payment(transaction_id):
    """API endpoint to check payment status"""
    db = get_db()
    current_user = request.current_user
    
    payment = db.execute('''
        SELECT * FROM monero_payments
        WHERE transaction_id = ? AND user_id = ?
    ''', (transaction_id, current_user['id'])).fetchone()
    
    if not payment:
        return jsonify({'error': 'Payment not found'}), 404
    
    # Here you would check the Monero blockchain
    # For now, we'll simulate confirmation after 30 seconds
    if payment['status'] == 'pending':
        # Simulate blockchain confirmation
        import time
        if time.time() - payment['created_at'] > 30:  # 30 seconds for demo
            db.execute('''
                UPDATE monero_payments 
                SET status = 'confirmed', confirmed_at = CURRENT_TIMESTAMP, confirmations = 3
                WHERE transaction_id = ?
            ''', (transaction_id,))
            
            # Update user account
            if not current_user['is_premium']:
                db.execute('UPDATE users SET is_premium = TRUE WHERE id = ?', (current_user['id'],))
            
            db.execute('UPDATE users SET tokens = tokens + ? WHERE id = ?', 
                      (payment['tokens_granted'], current_user['id']))
            
            db.commit()
            
            return jsonify({
                'status': 'confirmed',
                'message': 'Payment confirmed successfully'
            })
    
    return jsonify({
        'status': payment['status'],
        'confirmations': payment['confirmations'],
        'required_confirmations': app.config['REQUIRED_CONFIRMATIONS']
    })

# Initialize database on first run
if __name__ == '__main__':
    if not os.path.exists(app.config['DATABASE_PATH']):
        print("Initializing database...")
        init_db()
        print("Database initialized successfully!")
    
    app.run(debug=True, host='0.0.0.0', port=5000)