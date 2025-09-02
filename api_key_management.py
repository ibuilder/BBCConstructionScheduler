"""
API Key Management System
Comprehensive API key creation, validation, and management.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
import secrets
import hashlib
import hmac
import json
from flask import current_app
from app import db

class APIKeyManager:
    """Centralized API key management."""
    
    @staticmethod
    def create_api_key(user_id: int, name: str, permissions: List[str] = None, 
                      expires_in_days: int = 365) -> Dict:
        """Create a new API key with specified permissions."""
        from models import APIKey
        
        # Generate secure key and secret
        key = f"bb_{secrets.token_urlsafe(32)}"
        secret = secrets.token_urlsafe(64)
        
        # Set default permissions
        if permissions is None:
            permissions = ['read']
        
        # Validate permissions
        valid_permissions = {
            'read', 'write', 'admin', 'mobile', 'webhook', 
            'project.read', 'project.write', 'project.admin',
            'task.read', 'task.write', 'task.admin',
            'user.read', 'user.write', 'user.admin'
        }
        
        invalid_perms = set(permissions) - valid_permissions
        if invalid_perms:
            raise ValueError(f"Invalid permissions: {invalid_perms}")
        
        # Create API key record
        api_key = APIKey(
            key=key,
            secret=secret,
            name=name,
            user_id=user_id,
            permissions=permissions,
            expires_at=datetime.utcnow() + timedelta(days=expires_in_days) if expires_in_days else None,
            last_used=datetime.utcnow(),
            is_active=True
        )
        
        db.session.add(api_key)
        db.session.commit()
        
        return {
            'id': api_key.id,
            'key': key,
            'secret': secret,  # Only returned on creation
            'name': name,
            'permissions': permissions,
            'expires_at': api_key.expires_at.isoformat() if api_key.expires_at else None,
            'created_at': api_key.created_at.isoformat()
        }
    
    @staticmethod
    def validate_api_key(key: str, required_permissions: List[str] = None) -> Optional['APIKey']:
        """Validate API key and check permissions."""
        from models import APIKey
        
        api_key = APIKey.query.filter_by(key=key, is_active=True).first()
        
        if not api_key:
            return None
        
        # Check expiration
        if api_key.expires_at and api_key.expires_at < datetime.utcnow():
            return None
        
        # Check permissions
        if required_permissions:
            for perm in required_permissions:
                if not APIKeyManager.has_permission(api_key, perm):
                    return None
        
        # Update last used timestamp
        api_key.last_used = datetime.utcnow()
        db.session.commit()
        
        return api_key
    
    @staticmethod
    def has_permission(api_key: 'APIKey', permission: str) -> bool:
        """Check if API key has specific permission."""
        if not api_key or not api_key.is_active:
            return False
        
        if not api_key.permissions:
            return permission == 'read'
        
        # Admin permission grants all access
        if 'admin' in api_key.permissions:
            return True
        
        # Check exact permission
        if permission in api_key.permissions:
            return True
        
        # Check hierarchical permissions (e.g., project.admin includes project.read)
        permission_hierarchy = {
            'project.admin': ['project.read', 'project.write'],
            'task.admin': ['task.read', 'task.write'],
            'user.admin': ['user.read', 'user.write'],
            'write': ['read'],
            'admin': ['read', 'write']
        }
        
        for api_perm in api_key.permissions:
            if api_perm in permission_hierarchy:
                if permission in permission_hierarchy[api_perm]:
                    return True
        
        return False
    
    @staticmethod
    def revoke_api_key(key_id: int, user_id: int = None) -> bool:
        """Revoke an API key."""
        from models import APIKey
        
        query = APIKey.query.filter_by(id=key_id)
        if user_id:
            query = query.filter_by(user_id=user_id)
        
        api_key = query.first()
        if not api_key:
            return False
        
        api_key.is_active = False
        api_key.revoked_at = datetime.utcnow()
        db.session.commit()
        
        return True
    
    @staticmethod
    def list_api_keys(user_id: int) -> List[Dict]:
        """List all API keys for a user."""
        from models import APIKey
        
        api_keys = APIKey.query.filter_by(user_id=user_id).order_by(APIKey.created_at.desc()).all()
        
        return [{
            'id': key.id,
            'name': key.name,
            'key': key.key[:12] + '...',  # Masked key
            'permissions': key.permissions,
            'is_active': key.is_active,
            'created_at': key.created_at.isoformat(),
            'last_used': key.last_used.isoformat() if key.last_used else None,
            'expires_at': key.expires_at.isoformat() if key.expires_at else None
        } for key in api_keys]
    
    @staticmethod
    def generate_signature(secret: str, payload: str, timestamp: str = None) -> str:
        """Generate HMAC signature for webhook validation."""
        if timestamp is None:
            timestamp = str(int(datetime.utcnow().timestamp()))
        
        message = f"{timestamp}{payload}"
        signature = hmac.new(
            secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"{timestamp}.{signature}"
    
    @staticmethod
    def verify_signature(secret: str, payload: str, signature: str, tolerance: int = 300) -> bool:
        """Verify HMAC signature with timestamp tolerance."""
        try:
            timestamp_str, expected_sig = signature.split('.', 1)
            timestamp = int(timestamp_str)
            
            # Check timestamp tolerance (default 5 minutes)
            current_timestamp = int(datetime.utcnow().timestamp())
            if abs(current_timestamp - timestamp) > tolerance:
                return False
            
            # Verify signature
            message = f"{timestamp}{payload}"
            computed_sig = hmac.new(
                secret.encode(),
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            
            return hmac.compare_digest(expected_sig, computed_sig)
            
        except (ValueError, AttributeError):
            return False

class RateLimiter:
    """Rate limiting for API endpoints."""
    
    def __init__(self, redis_client=None):
        self.redis = redis_client or self._get_redis_client()
    
    def _get_redis_client(self):
        """Get Redis client for rate limiting."""
        try:
            import redis
            return redis.Redis.from_url(current_app.config.get('REDIS_URL', 'redis://localhost:6379'))
        except ImportError:
            return None
    
    def is_allowed(self, key: str, limit: int, window: int) -> bool:
        """Check if request is within rate limit."""
        if not self.redis:
            return True  # Allow if Redis is not available
        
        try:
            current_time = int(datetime.utcnow().timestamp())
            window_start = current_time - window
            
            # Clean old entries
            self.redis.zremrangebyscore(key, 0, window_start)
            
            # Count current requests
            current_count = self.redis.zcard(key)
            
            if current_count >= limit:
                return False
            
            # Add current request
            self.redis.zadd(key, {current_time: current_time})
            self.redis.expire(key, window)
            
            return True
            
        except Exception:
            return True  # Allow on error
    
    def get_remaining(self, key: str, limit: int, window: int) -> int:
        """Get remaining requests in current window."""
        if not self.redis:
            return limit
        
        try:
            current_time = int(datetime.utcnow().timestamp())
            window_start = current_time - window
            
            # Clean old entries
            self.redis.zremrangebyscore(key, 0, window_start)
            
            # Count current requests
            current_count = self.redis.zcard(key)
            
            return max(0, limit - current_count)
            
        except Exception:
            return limit

class APIUsageTracker:
    """Track API usage and analytics."""
    
    @staticmethod
    def log_request(api_key_id: int, endpoint: str, method: str, status_code: int, 
                   response_time: float = None):
        """Log API request for analytics."""
        from models import APIUsage
        
        usage = APIUsage(
            api_key_id=api_key_id,
            endpoint=endpoint,
            method=method,
            status_code=status_code,
            response_time=response_time,
            timestamp=datetime.utcnow()
        )
        
        db.session.add(usage)
        db.session.commit()
    
    @staticmethod
    def get_usage_stats(api_key_id: int, days: int = 30) -> Dict:
        """Get usage statistics for API key."""
        from models import APIUsage
        from sqlalchemy import func
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Total requests
        total_requests = APIUsage.query.filter(
            APIUsage.api_key_id == api_key_id,
            APIUsage.timestamp >= start_date
        ).count()
        
        # Requests by status code
        status_stats = db.session.query(
            APIUsage.status_code,
            func.count(APIUsage.id).label('count')
        ).filter(
            APIUsage.api_key_id == api_key_id,
            APIUsage.timestamp >= start_date
        ).group_by(APIUsage.status_code).all()
        
        # Most used endpoints
        endpoint_stats = db.session.query(
            APIUsage.endpoint,
            func.count(APIUsage.id).label('count')
        ).filter(
            APIUsage.api_key_id == api_key_id,
            APIUsage.timestamp >= start_date
        ).group_by(APIUsage.endpoint).order_by(func.count(APIUsage.id).desc()).limit(10).all()
        
        # Average response time
        avg_response_time = db.session.query(
            func.avg(APIUsage.response_time)
        ).filter(
            APIUsage.api_key_id == api_key_id,
            APIUsage.timestamp >= start_date,
            APIUsage.response_time.isnot(None)
        ).scalar()
        
        return {
            'total_requests': total_requests,
            'status_codes': {str(code): count for code, count in status_stats},
            'top_endpoints': [{'endpoint': ep, 'count': count} for ep, count in endpoint_stats],
            'average_response_time': float(avg_response_time) if avg_response_time else None,
            'period_days': days
        }

# Utility functions for API key integration

def require_api_permissions(permissions: List[str]):
    """Decorator to require specific API permissions."""
    def decorator(f):
        from functools import wraps
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask import g
            
            if not hasattr(g, 'api_key'):
                return {'error': 'API key required'}, 401
            
            for perm in permissions:
                if not APIKeyManager.has_permission(g.api_key, perm):
                    return {'error': f'Permission {perm} required'}, 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_api_rate_limit_key(api_key_id: int, endpoint: str = None) -> str:
    """Generate rate limit key for API key and endpoint."""
    base_key = f"api_rate_limit:{api_key_id}"
    if endpoint:
        base_key += f":{endpoint}"
    return base_key