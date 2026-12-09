import os
import secrets
from datetime import timedelta

class Config:
    POWERBI_ENABLED = os.environ.get('POWERBI_ENABLED', 'false').strip().lower() == 'true'

    # Modo de ejecución
    FLASK_ENV = os.environ.get('FLASK_ENV', 'production')
    DEBUG = FLASK_ENV == 'development'

    # Configuración general - SECRET_KEY requerida en producción
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        if FLASK_ENV == 'development':
            # Random per process: a constant key in a public repo would let anyone
            # who reaches the app sign a session cookie. Sessions end on restart;
            # set SECRET_KEY to keep them.
            SECRET_KEY = secrets.token_hex(32)
        else:
            raise RuntimeError(
                'SECRET_KEY no está configurada. '
                'Establece la variable de entorno SECRET_KEY para producción.'
            )

    # Configuración de base de datos MySQL
    DB_CONFIG = {
        'host': os.environ.get('DB_HOST', 'localhost'),
        'port': int(os.environ.get('DB_PORT', 3306)),
        'user': os.environ.get('DB_USER', 'root'),
        'password': os.environ.get('DB_PASSWORD', ''),
        'database': os.environ.get('DB_NAME', 'intranet_db')
    }

    # Configuración de sesión
    SESSION_TYPE = 'filesystem'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)  # 8 horas por defecto
    SESSION_COOKIE_SECURE = FLASK_ENV != 'development'  # True en producción (HTTPS)
    SESSION_COOKIE_HTTPONLY = True  # Protección contra XSS
    SESSION_COOKIE_SAMESITE = 'Lax'  # Protección contra CSRF
    # CSRF tokens last as long as the session: the chat page stays open for hours.
    WTF_CSRF_TIME_LIMIT = None

    # Configuración de uploads
    UPLOAD_FOLDER = 'static/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB máximo
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'txt', 'png', 'jpg', 'jpeg'}

    # Configuración OAuth - Microsoft
    MICROSOFT_CLIENT_ID = os.environ.get('MICROSOFT_CLIENT_ID', '')
    MICROSOFT_CLIENT_SECRET = os.environ.get('MICROSOFT_CLIENT_SECRET', '')
    MICROSOFT_TENANT_ID = os.environ.get('MICROSOFT_TENANT_ID', 'common')  # 'common' para multi-tenant
    MICROSOFT_AUTHORITY = f"https://login.microsoftonline.com/{MICROSOFT_TENANT_ID}"
    MICROSOFT_REDIRECT_URI = os.environ.get('MICROSOFT_REDIRECT_URI', 'http://localhost:5000/auth/microsoft/callback')
    # MSAL adds openid, profile and offline_access itself and rejects them here.
    MICROSOFT_SCOPE = ['User.Read', 'email']

    # Configuración OAuth - Google
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
    GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI', 'http://localhost:5000/auth/google/callback')
    GOOGLE_SCOPE = [
        'https://www.googleapis.com/auth/userinfo.email',
        'https://www.googleapis.com/auth/userinfo.profile',
        'openid'
    ]
    GOOGLE_DISCOVERY_URL = 'https://accounts.google.com/.well-known/openid-configuration'
