"""
Security utilities and middleware for production deployment.
"""

import re
import html
import time
from functools import wraps
from collections import defaultdict, deque
from datetime import datetime, timedelta

from flask import request, abort, g, current_app, session
from werkzeug.exceptions import TooManyRequests
import logging

# Security logging
security_logger = logging.getLogger('security')
security_logger.setLevel(logging.WARNING)

# Rate limiting storage (in production, use Redis)
rate_limit_storage = defaultdict(lambda: deque())

class SecurityConfig:
    """Security configuration constants."""
    
    # Rate limiting
    MAX_REQUESTS_PER_MINUTE = 60
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_LOCKOUT_DURATION = 900  # 15 minutes
    
    # Content Security Policy
    CSP_POLICY = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com cdn.replit.com; "
        "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com cdn.replit.com; "
        "img-src 'self' data: cdn.jsdelivr.net; "
        "font-src 'self' cdn.jsdelivr.net cdnjs.cloudflare.com; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self';"
    )
    
    # Input validation patterns
    SAFE_USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_.-]{3,50}$')
    SAFE_EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    SAFE_PROJECT_CODE_PATTERN = re.compile(r'^[A-Z0-9-]{3,20}$')
    SAFE_TASK_CODE_PATTERN = re.compile(r'^[A-Z0-9-]{3,20}$')
    
    # Dangerous patterns to detect
    SQL_INJECTION_PATTERNS = [
        r'(\bUNION\b.*\bSELECT\b)',
        r'(\bDROP\b.*\bTABLE\b)',
        r'(\bINSERT\b.*\bINTO\b)',
        r'(\bDELETE\b.*\bFROM\b)',
        r'(\bUPDATE\b.*\bSET\b)',
        r'(\';\s*--)',
        r'(\bEXEC\b.*\()',
        r'(\bSCRIPT\b.*>)',
    ]
    
    XSS_PATTERNS = [
        r'<script[^>]*>.*?</script>',
        r'javascript:',
        r'on\w+\s*=',
        r'<iframe[^>]*>',
        r'<object[^>]*>',
        r'<embed[^>]*>',
    ]


def setup_security_headers(app):
    """Setup security headers for the application."""
    
    @app.after_request
    def add_security_headers(response):
        """Add security headers to all responses."""
        
        # Content Security Policy
        response.headers['Content-Security-Policy'] = SecurityConfig.CSP_POLICY
        
        # XSS Protection
        response.headers['X-XSS-Protection'] = '1; mode=block'
        
        # Content Type Options
        response.headers['X-Content-Type-Options'] = 'nosniff'
        
        # Frame Options
        response.headers['X-Frame-Options'] = 'DENY'
        
        # Strict Transport Security (HTTPS only)
        if request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        
        # Referrer Policy
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # Permissions Policy
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        
        return response
    
    return app


def rate_limit(max_requests=None, window=60, key_func=None):
    """Rate limiting decorator."""
    
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if max_requests is None:
                return f(*args, **kwargs)
            
            # Determine rate limit key
            if key_func:
                key = key_func()
            else:
                key = request.remote_addr
            
            now = time.time()
            window_start = now - window
            
            # Clean old requests
            requests = rate_limit_storage[key]
            while requests and requests[0] < window_start:
                requests.popleft()
            
            # Check rate limit
            if len(requests) >= max_requests:
                security_logger.warning(f"Rate limit exceeded for {key} on {request.endpoint}")
                raise TooManyRequests(description="Rate limit exceeded. Please try again later.")
            
            # Add current request
            requests.append(now)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def validate_input(data, validation_rules):
    """
    Validate input data against security rules.
    
    Args:
        data: Dictionary of input data
        validation_rules: Dictionary of validation rules
    
    Returns:
        Tuple of (is_valid, errors)
    """
    errors = []
    
    for field, rules in validation_rules.items():
        if field not in data:
            if rules.get('required', False):
                errors.append(f"{field} is required")
            continue
        
        value = data[field]
        
        # Check maximum length
        if 'max_length' in rules and len(str(value)) > rules['max_length']:
            errors.append(f"{field} exceeds maximum length of {rules['max_length']}")
        
        # Check minimum length
        if 'min_length' in rules and len(str(value)) < rules['min_length']:
            errors.append(f"{field} must be at least {rules['min_length']} characters")
        
        # Check pattern
        if 'pattern' in rules and not rules['pattern'].match(str(value)):
            errors.append(f"{field} format is invalid")
        
        # Check for dangerous patterns
        if detect_malicious_input(str(value)):
            errors.append(f"{field} contains potentially dangerous content")
            security_logger.warning(f"Malicious input detected in {field}: {value[:100]}")
    
    return len(errors) == 0, errors


def detect_malicious_input(input_str):
    """Detect potentially malicious input patterns."""
    input_lower = input_str.lower()
    
    # Check for SQL injection patterns
    for pattern in SecurityConfig.SQL_INJECTION_PATTERNS:
        if re.search(pattern, input_lower, re.IGNORECASE):
            return True
    
    # Check for XSS patterns
    for pattern in SecurityConfig.XSS_PATTERNS:
        if re.search(pattern, input_str, re.IGNORECASE):
            return True
    
    return False


def sanitize_html_input(text):
    """Sanitize HTML input to prevent XSS attacks."""
    if not text:
        return text
    
    # Escape HTML characters
    sanitized = html.escape(text)
    
    # Remove any remaining script tags or javascript
    sanitized = re.sub(r'<script[^>]*>.*?</script>', '', sanitized, flags=re.IGNORECASE | re.DOTALL)
    sanitized = re.sub(r'javascript:', '', sanitized, flags=re.IGNORECASE)
    sanitized = re.sub(r'on\w+\s*=\s*["\'][^"\']*["\']', '', sanitized, flags=re.IGNORECASE)
    
    return sanitized


def check_login_attempts(username_or_ip):
    """Check if login attempts exceed security limits."""
    key = f"login_attempts:{username_or_ip}"
    attempts = rate_limit_storage.get(key, deque())
    
    now = time.time()
    lockout_window = now - SecurityConfig.LOGIN_LOCKOUT_DURATION
    
    # Clean old attempts
    while attempts and attempts[0] < lockout_window:
        attempts.popleft()
    
    if len(attempts) >= SecurityConfig.MAX_LOGIN_ATTEMPTS:
        return False
    
    return True


def record_failed_login(username_or_ip):
    """Record a failed login attempt."""
    key = f"login_attempts:{username_or_ip}"
    attempts = rate_limit_storage[key]
    attempts.append(time.time())
    
    security_logger.warning(f"Failed login attempt for {username_or_ip}")


def require_company_access(f):
    """Decorator to ensure user can only access their company's data."""
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_login import current_user
        
        if not current_user.is_authenticated:
            abort(401)
        
        # Extract company ID from URL parameters if present
        view_args = getattr(request, 'view_args', None) or {}
        company_id = view_args.get('company_id')
        project_id = view_args.get('project_id')
        
        if company_id and company_id != current_user.company_id:
            security_logger.warning(f"Unauthorized company access attempt by user {current_user.id}")
            abort(403)
        
        if project_id:
            from models import Project
            project = Project.query.get(project_id)
            if not project or project.company_id != current_user.company_id:
                security_logger.warning(f"Unauthorized project access attempt by user {current_user.id}")
                abort(404)  # Use 404 to avoid information disclosure
        
        return f(*args, **kwargs)
    
    return decorated_function


def log_security_event(event_type, details, user_id=None, ip_address=None):
    """Log security events for monitoring and analysis."""
    from flask_login import current_user
    
    if not user_id and current_user.is_authenticated:
        user_id = current_user.id
    
    if not ip_address:
        ip_address = request.remote_addr
    
    security_logger.warning(f"SECURITY_EVENT: {event_type} | User: {user_id} | IP: {ip_address} | Details: {details}")


def secure_filename(filename):
    """Generate a secure filename by removing dangerous characters."""
    if not filename:
        return 'unnamed_file'
    
    # Remove path separators and dangerous characters
    filename = re.sub(r'[^\w\s.-]', '', filename)
    filename = re.sub(r'[-\s]+', '-', filename)
    
    # Limit length
    if len(filename) > 100:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:95] + ('.' + ext if ext else '')
    
    return filename or 'unnamed_file'


# Input validation rules for common forms
VALIDATION_RULES = {
    'user_registration': {
        'username': {
            'required': True,
            'min_length': 3,
            'max_length': 50,
            'pattern': SecurityConfig.SAFE_USERNAME_PATTERN
        },
        'email': {
            'required': True,
            'max_length': 120,
            'pattern': SecurityConfig.SAFE_EMAIL_PATTERN
        },
        'password': {
            'required': True,
            'min_length': 8,
            'max_length': 128
        }
    },
    'project_creation': {
        'name': {
            'required': True,
            'min_length': 3,
            'max_length': 200
        },
        'project_number': {
            'required': True,
            'min_length': 3,
            'max_length': 50,
            'pattern': SecurityConfig.SAFE_PROJECT_CODE_PATTERN
        },
        'description': {
            'max_length': 2000
        }
    },
    'task_creation': {
        'name': {
            'required': True,
            'min_length': 3,
            'max_length': 200
        },
        'task_code': {
            'required': True,
            'min_length': 3,
            'max_length': 50,
            'pattern': SecurityConfig.SAFE_TASK_CODE_PATTERN
        },
        'description': {
            'max_length': 2000
        }
    }
}