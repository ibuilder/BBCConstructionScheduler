"""
Production Configuration and Environment Setup.
"""

import os
import logging
from datetime import timedelta

class ProductionConfig:
    """Production environment configuration."""
    
    # Security Configuration
    SECRET_KEY = os.environ.get('SESSION_SECRET')
    if not SECRET_KEY:
        raise ValueError("SESSION_SECRET environment variable must be set for production")
    
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    WTF_CSRF_SSL_STRICT = True
    
    # Session Configuration
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=1)
    SESSION_COOKIE_NAME = 'construction_schedule_session'
    
    # Database Configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    if not SQLALCHEMY_DATABASE_URI:
        raise ValueError("DATABASE_URL environment variable must be set")
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 20,
        'pool_timeout': 30,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
        'max_overflow': 30,
        'echo': False,  # Disable SQL logging in production
        'isolation_level': 'READ_COMMITTED'
    }
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = '/tmp/uploads'
    ALLOWED_EXTENSIONS = {
        'image': {'jpg', 'jpeg', 'png', 'gif', 'webp'},
        'document': {'pdf', 'doc', 'docx', 'txt', 'csv', 'xlsx', 'xls'},
        'bim': {'ifc', 'rvt', 'dwg', 'dxf', 'skp', 'nwd', 'nwc', 'step', 'stp'}
    }
    
    # Logging Configuration
    LOG_LEVEL = logging.WARNING
    LOG_FORMAT = '%(asctime)s %(levelname)s %(name)s %(funcName)s():%(lineno)d %(message)s'
    
    # Email Configuration (for notifications)
    MAIL_SERVER = os.environ.get('SMTP_SERVER')
    MAIL_PORT = int(os.environ.get('SMTP_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('SMTP_USERNAME')
    MAIL_PASSWORD = os.environ.get('SMTP_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    
    # Celery Configuration
    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_TIMEZONE = 'UTC'
    
    # External API Configuration
    AZURE_AI_ENDPOINT = os.environ.get('AZURE_AI_ENDPOINT')
    AZURE_AI_KEY = os.environ.get('AZURE_AI_KEY')
    
    # Rate Limiting Configuration
    RATELIMIT_STORAGE_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    RATELIMIT_DEFAULT = "100 per minute"
    
    # Cache Configuration
    CACHE_TYPE = 'redis'
    CACHE_REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/1')
    CACHE_DEFAULT_TIMEOUT = 300
    
    # Security Headers
    SECURITY_HEADERS = {
        'Strict-Transport-Security': 'max-age=31536000; includeSubDomains; preload',
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-XSS-Protection': '1; mode=block',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'Content-Security-Policy': (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com; "
            "img-src 'self' data: cdn.jsdelivr.net; "
            "font-src 'self' cdn.jsdelivr.net cdnjs.cloudflare.com; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        ),
        'Permissions-Policy': 'geolocation=(), microphone=(), camera=()'
    }

class DevelopmentConfig:
    """Development environment configuration."""
    
    SECRET_KEY = os.environ.get('SESSION_SECRET', 'dev-secret-key-change-in-production')
    DEBUG = True
    WTF_CSRF_ENABLED = True
    
    # Database Configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///construction_schedule.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 300,
        'pool_pre_ping': True,
        'echo': True  # Enable SQL logging in development
    }
    
    # Session Configuration (less strict for development)
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    
    # Logging Configuration
    LOG_LEVEL = logging.DEBUG
    
    # Rate limiting (more lenient for development)
    RATELIMIT_DEFAULT = "1000 per minute"

class TestingConfig:
    """Testing environment configuration."""
    
    TESTING = True
    SECRET_KEY = 'test-secret-key'
    WTF_CSRF_ENABLED = False  # Disable CSRF for testing
    
    # Use in-memory SQLite for tests
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Disable rate limiting for tests
    RATELIMIT_ENABLED = False

def get_config():
    """Get configuration based on environment."""
    env = os.environ.get('FLASK_ENV', 'development').lower()
    
    if env == 'production':
        return ProductionConfig
    elif env == 'testing':
        return TestingConfig
    else:
        return DevelopmentConfig

def validate_production_environment():
    """Validate that all required environment variables are set for production."""
    required_vars = [
        'SESSION_SECRET',
        'DATABASE_URL',
    ]
    
    optional_vars = {
        'SMTP_SERVER': 'Email notifications will be disabled',
        'AZURE_AI_ENDPOINT': 'AI analysis features will be disabled',
        'CELERY_BROKER_URL': 'Background tasks will be disabled',
        'REDIS_URL': 'Caching and rate limiting will use fallback'
    }
    
    missing_required = []
    missing_optional = []
    
    for var in required_vars:
        if not os.environ.get(var):
            missing_required.append(var)
    
    for var, description in optional_vars.items():
        if not os.environ.get(var):
            missing_optional.append((var, description))
    
    if missing_required:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing_required)}"
        )
    
    if missing_optional:
        for var, description in missing_optional:
            logging.warning(f"Missing optional environment variable {var}: {description}")
    
    return True

def setup_production_logging(app):
    """Setup production-grade logging."""
    if not app.debug:
        # Create logs directory if it doesn't exist
        log_dir = '/var/log/construction-schedule'
        if not os.path.exists(log_dir):
            try:
                os.makedirs(log_dir)
            except PermissionError:
                log_dir = '/tmp/construction-schedule-logs'
                os.makedirs(log_dir, exist_ok=True)
        
        # Main application log
        app_handler = logging.FileHandler(f'{log_dir}/app.log')
        app_handler.setLevel(logging.WARNING)
        app_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s %(name)s [%(pathname)s:%(lineno)d] %(message)s'
        ))
        
        # Security log
        security_handler = logging.FileHandler(f'{log_dir}/security.log')
        security_handler.setLevel(logging.WARNING)
        security_handler.setFormatter(logging.Formatter(
            '%(asctime)s SECURITY %(levelname)s %(message)s'
        ))
        
        # Performance log
        perf_handler = logging.FileHandler(f'{log_dir}/performance.log')
        perf_handler.setLevel(logging.WARNING)
        perf_handler.setFormatter(logging.Formatter(
            '%(asctime)s PERF %(message)s'
        ))
        
        app.logger.addHandler(app_handler)
        app.logger.setLevel(logging.WARNING)
        
        # Add handlers to specific loggers
        logging.getLogger('security').addHandler(security_handler)
        logging.getLogger('performance').addHandler(perf_handler)
    
    return app

def setup_health_check(app):
    """Setup health check endpoint for load balancers."""
    
    @app.route('/health')
    def health_check():
        """Health check endpoint."""
        try:
            from models import User
            # Simple database connectivity check
            User.query.first()
            
            return {
                'status': 'healthy',
                'timestamp': datetime.utcnow().isoformat(),
                'version': '1.0.0'
            }, 200
            
        except Exception as e:
            app.logger.error(f"Health check failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }, 503
    
    @app.route('/metrics')
    def metrics():
        """Basic metrics endpoint for monitoring."""
        try:
            from models import User, Project, Task
            
            metrics = {
                'active_users': User.query.filter_by(is_active=True).count(),
                'total_projects': Project.query.count(),
                'total_tasks': Task.query.count(),
                'timestamp': datetime.utcnow().isoformat()
            }
            
            return metrics, 200
            
        except Exception as e:
            app.logger.error(f"Metrics collection failed: {e}")
            return {'error': 'Metrics unavailable'}, 503
    
    return app

# Database migration safety checks
DATABASE_MIGRATION_CHECKS = {
    'backup_required': True,
    'max_downtime_seconds': 30,
    'require_confirmation': True
}

# Security audit configuration
SECURITY_AUDIT_CONFIG = {
    'password_policy': {
        'min_length': 12,
        'require_uppercase': True,
        'require_lowercase': True,
        'require_digits': True,
        'require_special_chars': True,
        'max_age_days': 90
    },
    'session_policy': {
        'max_duration_hours': 8,
        'require_2fa_for_admin': False,  # Set to True when 2FA is implemented
        'lock_after_failed_attempts': 5
    },
    'api_security': {
        'require_https': True,
        'rate_limit_per_minute': 100,
        'log_all_requests': True,
        'validate_input_strictly': True
    }
}