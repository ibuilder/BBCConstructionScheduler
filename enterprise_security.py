"""
Enterprise Security Configuration and Monitoring.
"""

import os
import logging
import json
from datetime import datetime, timedelta
from functools import wraps
from flask import request, g, current_app
from flask_login import current_user
import psutil
import time

# Configure enterprise logging
class EnterpriseLogger:
    def __init__(self):
        self.setup_security_logging()
        self.setup_audit_logging()
        self.setup_performance_logging()
    
    def setup_security_logging(self):
        """Setup security event logging."""
        security_formatter = logging.Formatter(
            '%(asctime)s - SECURITY - %(levelname)s - %(message)s'
        )
        
        security_handler = logging.StreamHandler()
        security_handler.setFormatter(security_formatter)
        
        self.security_logger = logging.getLogger('security')
        self.security_logger.setLevel(logging.WARNING)
        self.security_logger.addHandler(security_handler)
    
    def setup_audit_logging(self):
        """Setup audit trail logging."""
        audit_formatter = logging.Formatter(
            '%(asctime)s - AUDIT - %(message)s'
        )
        
        audit_handler = logging.StreamHandler()
        audit_handler.setFormatter(audit_formatter)
        
        self.audit_logger = logging.getLogger('audit')
        self.audit_logger.setLevel(logging.INFO)
        self.audit_logger.addHandler(audit_handler)
    
    def setup_performance_logging(self):
        """Setup performance monitoring logging."""
        perf_formatter = logging.Formatter(
            '%(asctime)s - PERFORMANCE - %(message)s'
        )
        
        perf_handler = logging.StreamHandler()
        perf_handler.setFormatter(perf_formatter)
        
        self.perf_logger = logging.getLogger('performance')
        self.perf_logger.setLevel(logging.WARNING)
        self.perf_logger.addHandler(perf_handler)

# Global logger instance
enterprise_logger = EnterpriseLogger()

class SecurityMonitor:
    """Enterprise security monitoring and alerting."""
    
    def __init__(self):
        self.failed_logins = {}
        self.suspicious_activities = []
        self.system_metrics = {}
    
    def log_security_event(self, event_type, details, user_id=None, severity='WARNING'):
        """Log security events with structured format."""
        event = {
            'timestamp': datetime.utcnow().isoformat(),
            'type': event_type,
            'details': details,
            'user_id': user_id or (current_user.id if current_user.is_authenticated else None),
            'ip_address': request.remote_addr if request else None,
            'user_agent': request.headers.get('User-Agent') if request else None,
            'severity': severity
        }
        
        enterprise_logger.security_logger.log(
            getattr(logging, severity, logging.WARNING),
            json.dumps(event)
        )
        
        # Store for analysis
        self.suspicious_activities.append(event)
        
        # Keep only last 1000 events in memory
        if len(self.suspicious_activities) > 1000:
            self.suspicious_activities = self.suspicious_activities[-1000:]
    
    def log_audit_event(self, action, resource_type, resource_id, details=None):
        """Log audit trail events."""
        event = {
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': current_user.id if current_user.is_authenticated else None,
            'action': action,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'details': details or {},
            'ip_address': request.remote_addr if request else None
        }
        
        enterprise_logger.audit_logger.info(json.dumps(event))
    
    def monitor_performance(self):
        """Monitor system performance metrics."""
        try:
            cpu_percent = psutil.cpu_percent()
            memory = psutil.virtual_memory()
            
            metrics = {
                'timestamp': datetime.utcnow().isoformat(),
                'cpu_percent': cpu_percent,
                'memory_percent': memory.percent,
                'memory_available': memory.available,
                'active_users': len(set(self.failed_logins.keys()))
            }
            
            self.system_metrics = metrics
            
            # Alert on high resource usage
            if cpu_percent > 80:
                self.log_security_event(
                    'HIGH_CPU_USAGE',
                    f'CPU usage at {cpu_percent}%',
                    severity='ERROR'
                )
            
            if memory.percent > 85:
                self.log_security_event(
                    'HIGH_MEMORY_USAGE',
                    f'Memory usage at {memory.percent}%',
                    severity='ERROR'
                )
                
        except Exception as e:
            enterprise_logger.perf_logger.error(f"Performance monitoring error: {e}")

# Global security monitor
security_monitor = SecurityMonitor()

def audit_trail(action, resource_type):
    """Decorator for audit trail logging."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            result = f(*args, **kwargs)
            
            # Extract resource ID from args/kwargs
            resource_id = None
            if args:
                resource_id = args[0] if isinstance(args[0], (int, str)) else None
            
            security_monitor.log_audit_event(
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details={'function': f.__name__}
            )
            
            return result
        return decorated_function
    return decorator

def enterprise_auth_required(roles=None):
    """Enhanced authentication with role checking and logging."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                security_monitor.log_security_event(
                    'UNAUTHORIZED_ACCESS_ATTEMPT',
                    f'Unauthenticated access to {request.endpoint}',
                    severity='WARNING'
                )
                return jsonify({'error': 'Authentication required'}), 401
            
            if roles and current_user.role not in roles:
                security_monitor.log_security_event(
                    'INSUFFICIENT_PERMISSIONS',
                    f'User {current_user.id} with role {current_user.role} attempted to access {request.endpoint}',
                    user_id=current_user.id,
                    severity='WARNING'
                )
                return jsonify({'error': 'Insufficient permissions'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def validate_api_input(validation_rules):
    """Validate API input with security checks."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                from security import validate_input, sanitize_html_input
                
                json_data = request.json or {}
                
                # Basic validation
                is_valid, errors = validate_input(json_data, validation_rules)
                
                if not is_valid:
                    security_monitor.log_security_event(
                        'INVALID_INPUT_REJECTED',
                        f'Invalid input in {request.endpoint}: {errors}',
                        user_id=current_user.id if current_user.is_authenticated else None,
                        severity='WARNING'
                    )
                    return jsonify({'error': 'Invalid input', 'details': errors}), 400
                
                # Sanitize string inputs
                for key, value in json_data.items():
                    if isinstance(value, str):
                        json_data[key] = sanitize_html_input(value)
                
                # Replace request.json for the decorated function
                request.json = json_data
                
                return f(*args, **kwargs)
                
            except Exception as e:
                security_monitor.log_security_event(
                    'INPUT_VALIDATION_ERROR',
                    f'Error validating input: {str(e)}',
                    severity='ERROR'
                )
                return jsonify({'error': 'Validation error'}), 400
        return decorated_function
    return decorator

class ProductionConfig:
    """Production security configuration."""
    
    # Security settings
    SESSION_TIMEOUT = 3600  # 1 hour
    MAX_LOGIN_ATTEMPTS = 5
    LOCKOUT_DURATION = 900  # 15 minutes
    
    # Rate limiting
    API_RATE_LIMIT = 100  # requests per minute
    LOGIN_RATE_LIMIT = 5   # attempts per minute
    
    # File upload settings
    MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS = {
        'images': {'jpg', 'jpeg', 'png', 'gif', 'webp'},
        'documents': {'pdf', 'doc', 'docx', 'txt', 'csv', 'xlsx'},
        'bim': {'ifc', 'rvt', 'dwg', 'dxf', 'skp', 'nwd', 'nwc'}
    }
    
    # Database security
    DB_POOL_SIZE = 20
    DB_MAX_OVERFLOW = 30
    DB_POOL_TIMEOUT = 30
    DB_POOL_RECYCLE = 3600
    
    # Monitoring
    PERFORMANCE_MONITOR_INTERVAL = 60  # seconds
    LOG_RETENTION_DAYS = 90
    
def setup_enterprise_security(app):
    """Setup enterprise security features."""
    
    @app.before_request
    def security_before_request():
        """Security checks before each request."""
        # Performance monitoring
        g.request_start_time = time.time()
        
        # Check for suspicious patterns
        user_agent = request.headers.get('User-Agent', '')
        if 'bot' in user_agent.lower() and not any(allowed in user_agent.lower() for allowed in ['googlebot', 'bingbot']):
            security_monitor.log_security_event(
                'SUSPICIOUS_USER_AGENT',
                f'Suspicious user agent: {user_agent}',
                severity='INFO'
            )
    
    @app.after_request
    def security_after_request(response):
        """Security checks after each request."""
        # Log slow requests
        if hasattr(g, 'request_start_time'):
            duration = time.time() - g.request_start_time
            if duration > 5.0:  # Log requests taking more than 5 seconds
                enterprise_logger.perf_logger.warning(
                    f"Slow request: {request.endpoint} took {duration:.3f}s"
                )
        
        # Add security headers if not already present
        if 'X-Content-Type-Options' not in response.headers:
            response.headers['X-Content-Type-Options'] = 'nosniff'
        
        if 'X-Frame-Options' not in response.headers:
            response.headers['X-Frame-Options'] = 'DENY'
        
        return response
    
    # Setup periodic monitoring
    def monitor_system():
        """Periodic system monitoring."""
        security_monitor.monitor_performance()
    
    # In production, this would be handled by a background task
    # For now, we'll monitor on request
    app.before_request(monitor_system)
    
    return app

def get_security_dashboard_data():
    """Get security dashboard metrics."""
    return {
        'recent_security_events': security_monitor.suspicious_activities[-10:],
        'system_metrics': security_monitor.system_metrics,
        'failed_login_count': len(security_monitor.failed_logins),
        'timestamp': datetime.utcnow().isoformat()
    }

# Input validation rules for API endpoints
API_VALIDATION_RULES = {
    'task_update': {
        'name': {'required': False, 'max_length': 200},
        'description': {'required': False, 'max_length': 2000},
        'status': {'required': False, 'pattern': r'^(not_started|in_progress|completed|on_hold)$'},
        'priority': {'required': False, 'pattern': r'^(low|medium|high|critical)$'},
        'progress': {'required': False, 'min_value': 0, 'max_value': 100}
    },
    'user_create': {
        'username': {'required': True, 'min_length': 3, 'max_length': 50},
        'email': {'required': True, 'max_length': 120},
        'role': {'required': True, 'pattern': r'^(admin|manager|scheduler|viewer)$'}
    },
    'project_create': {
        'name': {'required': True, 'min_length': 3, 'max_length': 200},
        'description': {'required': False, 'max_length': 2000}
    }
}