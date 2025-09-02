"""
Enhanced API Blueprint
Comprehensive RESTful API with mobile app support, authentication, and webhooks.
"""

from flask import Blueprint, request, jsonify, g
from flask_login import current_user
from functools import wraps
from datetime import datetime, timedelta
import json
import uuid
import hmac
import hashlib
import secrets
from typing import Dict, List, Optional, Any

from app import db
from models import Project, Task, Phase, Resource, User, Company, APIKey, APIWebhook

enhanced_api_bp = Blueprint('enhanced_api', __name__, url_prefix='/api/v2')

# Enhanced Authentication System

class APIAuth:
    """Enhanced API authentication and authorization."""
    
    @staticmethod
    def generate_api_key(user_id: int, name: str, permissions: List[str] = None) -> Dict:
        """Generate new API key with permissions."""
        key = f"bb_{secrets.token_urlsafe(32)}"
        secret = secrets.token_urlsafe(64)
        
        api_key = APIKey(
            key=key,
            secret=secret,
            name=name,
            user_id=user_id,
            permissions=permissions or ['read'],
            expires_at=datetime.utcnow() + timedelta(days=365),
            last_used=datetime.utcnow()
        )
        
        db.session.add(api_key)
        db.session.commit()
        
        return {
            'key': key,
            'secret': secret,
            'name': name,
            'permissions': permissions or ['read']
        }
    
    @staticmethod
    def validate_api_key(key: str, signature: str = None, timestamp: str = None) -> Optional[APIKey]:
        """Validate API key and optional signature."""
        api_key = APIKey.query.filter_by(key=key, is_active=True).first()
        
        if not api_key:
            return None
        
        # Check expiration
        if api_key.expires_at and api_key.expires_at < datetime.utcnow():
            return None
        
        # Validate signature if provided (for webhook verification)
        if signature and timestamp:
            payload = f"{key}{timestamp}"
            expected_signature = hmac.new(
                api_key.secret.encode(),
                payload.encode(),
                hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(signature, expected_signature):
                return None
        
        # Update last used
        api_key.last_used = datetime.utcnow()
        db.session.commit()
        
        return api_key
    
    @staticmethod
    def check_permission(api_key: APIKey, permission: str) -> bool:
        """Check if API key has specific permission."""
        if not api_key.permissions:
            return permission == 'read'
        
        # Admin permission grants all access
        if 'admin' in api_key.permissions:
            return True
        
        return permission in api_key.permissions

def api_key_required(permissions: List[str] = None):
    """Enhanced API key authentication decorator."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get API key from header or query param
            api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
            
            if not api_key:
                return jsonify({'error': 'API key required'}), 401
            
            # Get signature for webhook validation
            signature = request.headers.get('X-Signature')
            timestamp = request.headers.get('X-Timestamp')
            
            # Validate API key
            key_obj = APIAuth.validate_api_key(api_key, signature, timestamp)
            if not key_obj:
                return jsonify({'error': 'Invalid or expired API key'}), 401
            
            # Check permissions
            required_perms = permissions or ['read']
            for perm in required_perms:
                if not APIAuth.check_permission(key_obj, perm):
                    return jsonify({'error': f'Insufficient permissions: {perm} required'}), 403
            
            # Set context
            g.api_key = key_obj
            g.api_user = key_obj.user
            g.api_company = key_obj.user.company
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Mobile App Endpoints

@enhanced_api_bp.route('/mobile/auth/login', methods=['POST'])
def mobile_login():
    """Mobile app login endpoint."""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        device_id = data.get('device_id')
        device_info = data.get('device_info', {})
        
        if not username or not password:
            return jsonify({'error': 'Username and password required'}), 400
        
        # Authenticate user
        user = User.query.filter_by(username=username, is_active=True).first()
        if not user or not user.check_password(password):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Generate API key for mobile session
        api_key_data = APIAuth.generate_api_key(
            user_id=user.id,
            name=f"Mobile App - {device_id}",
            permissions=['read', 'write', 'mobile']
        )
        
        return jsonify({
            'success': True,
            'user': {
                'id': user.id,
                'username': user.username,
                'full_name': user.full_name,
                'role': user.role,
                'company': {
                    'id': user.company.id,
                    'name': user.company.name
                }
            },
            'api_key': api_key_data['key'],
            'permissions': api_key_data['permissions']
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@enhanced_api_bp.route('/mobile/dashboard')
@api_key_required(['mobile'])
def mobile_dashboard():
    """Mobile dashboard data."""
    user = g.api_user
    company = g.api_company
    
    # Get active projects
    projects = Project.query.filter_by(company_id=company.id, status='active').limit(10).all()
    
    # Get user's assigned tasks
    user_tasks = Task.query.join(Project).filter(
        Task.assigned_to_id == user.id,
        Project.company_id == company.id,
        Task.status.in_(['not_started', 'in_progress'])
    ).order_by(Task.end_date).limit(10).all()
    
    # Get recent activity (placeholder for now)
    recent_activity = []
    
    return jsonify({
        'user': {
            'id': user.id,
            'name': user.full_name,
            'role': user.role
        },
        'projects': [{
            'id': p.id,
            'name': p.name,
            'status': p.status,
            'progress': calculate_project_progress(p),
            'end_date': p.end_date.isoformat()
        } for p in projects],
        'assigned_tasks': [{
            'id': t.id,
            'name': t.name,
            'project_name': t.project.name,
            'status': t.status,
            'progress': t.progress,
            'end_date': t.end_date.isoformat(),
            'priority': t.priority
        } for t in user_tasks],
        'recent_activity': recent_activity
    })

@enhanced_api_bp.route('/mobile/projects')
@api_key_required(['mobile'])
def mobile_projects():
    """Mobile projects list with filtering and pagination."""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status_filter = request.args.get('status')
    search = request.args.get('search')
    
    query = Project.query.filter_by(company_id=g.api_company.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    if search:
        query = query.filter(Project.name.ilike(f'%{search}%'))
    
    projects = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'projects': [{
            'id': p.id,
            'name': p.name,
            'description': p.description,
            'status': p.status,
            'start_date': p.start_date.isoformat(),
            'end_date': p.end_date.isoformat(),
            'progress': calculate_project_progress(p),
            'budget': float(p.budget),
            'location': p.location,
            'client_name': p.client_name,
            'manager': p.project_manager.full_name if p.project_manager else None
        } for p in projects.items],
        'pagination': {
            'page': projects.page,
            'pages': projects.pages,
            'per_page': projects.per_page,
            'total': projects.total,
            'has_next': projects.has_next,
            'has_prev': projects.has_prev
        }
    })

@enhanced_api_bp.route('/mobile/projects/<int:project_id>')
@api_key_required(['mobile'])
def mobile_project_detail(project_id):
    """Mobile project details."""
    project = Project.query.filter_by(
        id=project_id,
        company_id=g.api_company.id
    ).first_or_404()
    
    # Get phases
    phases = Phase.query.filter_by(project_id=project_id).order_by(Phase.order_index).all()
    
    # Get recent tasks
    recent_tasks = Task.query.filter_by(project_id=project_id).order_by(Task.updated_at.desc()).limit(10).all()
    
    return jsonify({
        'project': {
            'id': project.id,
            'name': project.name,
            'description': project.description,
            'status': project.status,
            'start_date': project.start_date.isoformat(),
            'end_date': project.end_date.isoformat(),
            'progress': calculate_project_progress(project),
            'budget': float(project.budget),
            'location': project.location,
            'client_name': project.client_name,
            'manager': project.project_manager.full_name if project.project_manager else None
        },
        'phases': [{
            'id': ph.id,
            'name': ph.name,
            'description': ph.description,
            'start_date': ph.start_date.isoformat(),
            'end_date': ph.end_date.isoformat(),
            'progress': calculate_phase_progress(ph)
        } for ph in phases],
        'recent_tasks': [{
            'id': t.id,
            'name': t.name,
            'status': t.status,
            'progress': t.progress,
            'priority': t.priority,
            'assigned_to': t.assigned_to.full_name if t.assigned_to else None
        } for t in recent_tasks]
    })

@enhanced_api_bp.route('/mobile/tasks')
@api_key_required(['mobile'])
def mobile_tasks():
    """Mobile tasks list with filtering."""
    project_id = request.args.get('project_id', type=int)
    assigned_only = request.args.get('assigned_only', 'false').lower() == 'true'
    status = request.args.get('status')
    priority = request.args.get('priority')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    query = Task.query.join(Project).filter(Project.company_id == g.api_company.id)
    
    if project_id:
        query = query.filter(Task.project_id == project_id)
    
    if assigned_only:
        query = query.filter(Task.assigned_to_id == g.api_user.id)
    
    if status:
        query = query.filter(Task.status == status)
    
    if priority:
        query = query.filter(Task.priority == priority)
    
    tasks = query.order_by(Task.end_date).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'tasks': [{
            'id': t.id,
            'name': t.name,
            'description': t.description,
            'status': t.status,
            'progress': t.progress,
            'priority': t.priority,
            'start_date': t.start_date.isoformat(),
            'end_date': t.end_date.isoformat(),
            'duration': t.duration,
            'project': {
                'id': t.project.id,
                'name': t.project.name
            },
            'assigned_to': t.assigned_to.full_name if t.assigned_to else None,
            'phase': {
                'id': t.phase.id,
                'name': t.phase.name
            } if t.phase else None
        } for t in tasks.items],
        'pagination': {
            'page': tasks.page,
            'pages': tasks.pages,
            'per_page': tasks.per_page,
            'total': tasks.total
        }
    })

@enhanced_api_bp.route('/mobile/tasks/<int:task_id>/update-progress', methods=['POST'])
@api_key_required(['mobile', 'write'])
def mobile_update_task_progress(task_id):
    """Update task progress from mobile app."""
    try:
        data = request.get_json()
        progress = data.get('progress')
        notes = data.get('notes')
        
        if progress is None:
            return jsonify({'error': 'Progress value required'}), 400
        
        if not (0 <= progress <= 100):
            return jsonify({'error': 'Progress must be between 0 and 100'}), 400
        
        task = Task.query.join(Project).filter(
            Task.id == task_id,
            Project.company_id == g.api_company.id
        ).first_or_404()
        
        # Update progress
        old_progress = task.progress
        task.progress = progress
        
        # Auto-update status based on progress
        if progress == 0:
            task.status = 'not_started'
        elif progress == 100:
            task.status = 'completed'
        elif task.status == 'not_started':
            task.status = 'in_progress'
        
        db.session.commit()
        
        # Log activity (if activity tracking is enabled)
        log_activity(
            user_id=g.api_user.id,
            activity_type='task_progress_update',
            details=f"Updated task progress from {old_progress}% to {progress}%",
            resource_type='task',
            resource_id=task_id
        )
        
        # Trigger webhook if configured
        trigger_webhook('task.progress_updated', {
            'task_id': task.id,
            'old_progress': old_progress,
            'new_progress': progress,
            'user_id': g.api_user.id
        })
        
        return jsonify({
            'success': True,
            'task': {
                'id': task.id,
                'progress': task.progress,
                'status': task.status
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Webhook System

@enhanced_api_bp.route('/webhooks', methods=['GET'])
@api_key_required(['admin'])
def list_webhooks():
    """List configured webhooks."""
    webhooks = APIWebhook.query.filter_by(
        company_id=g.api_company.id,
        is_active=True
    ).all()
    
    return jsonify({
        'webhooks': [{
            'id': w.id,
            'name': w.name,
            'url': w.url,
            'events': w.events,
            'is_active': w.is_active,
            'created_at': w.created_at.isoformat()
        } for w in webhooks]
    })

@enhanced_api_bp.route('/webhooks', methods=['POST'])
@api_key_required(['admin'])
def create_webhook():
    """Create new webhook."""
    try:
        data = request.get_json()
        
        webhook = APIWebhook(
            name=data['name'],
            url=data['url'],
            events=data.get('events', []),
            secret=secrets.token_urlsafe(32),
            company_id=g.api_company.id,
            created_by=g.api_user.id
        )
        
        db.session.add(webhook)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'webhook': {
                'id': webhook.id,
                'name': webhook.name,
                'url': webhook.url,
                'events': webhook.events,
                'secret': webhook.secret
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@enhanced_api_bp.route('/webhooks/<int:webhook_id>', methods=['DELETE'])
@api_key_required(['admin'])
def delete_webhook(webhook_id):
    """Delete webhook."""
    webhook = APIWebhook.query.filter_by(
        id=webhook_id,
        company_id=g.api_company.id
    ).first_or_404()
    
    db.session.delete(webhook)
    db.session.commit()
    
    return jsonify({'success': True})

# Real-time synchronization endpoints

@enhanced_api_bp.route('/sync/projects/<int:project_id>/last_modified')
@api_key_required(['mobile'])
def sync_project_last_modified(project_id):
    """Get last modified timestamp for project synchronization."""
    project = Project.query.filter_by(
        id=project_id,
        company_id=g.api_company.id
    ).first_or_404()
    
    # Get latest update timestamp from project, tasks, and phases
    last_modified = project.updated_at
    
    # Check tasks
    latest_task = Task.query.filter_by(project_id=project_id).order_by(Task.updated_at.desc()).first()
    if latest_task and latest_task.updated_at > last_modified:
        last_modified = latest_task.updated_at
    
    # Check phases
    latest_phase = Phase.query.filter_by(project_id=project_id).order_by(Phase.end_date.desc()).first()
    if latest_phase and hasattr(latest_phase, 'updated_at') and latest_phase.updated_at > last_modified:
        last_modified = latest_phase.updated_at
    
    return jsonify({
        'project_id': project_id,
        'last_modified': last_modified.isoformat(),
        'timestamp': datetime.utcnow().isoformat()
    })

@enhanced_api_bp.route('/sync/changes')
@api_key_required(['mobile'])
def sync_changes():
    """Get changes since last sync for mobile app."""
    since = request.args.get('since')
    if not since:
        return jsonify({'error': 'since parameter required'}), 400
    
    try:
        since_dt = datetime.fromisoformat(since.replace('Z', '+00:00'))
    except ValueError:
        return jsonify({'error': 'Invalid since timestamp format'}), 400
    
    # Get changed projects
    changed_projects = Project.query.filter(
        Project.company_id == g.api_company.id,
        Project.updated_at > since_dt
    ).all()
    
    # Get changed tasks
    changed_tasks = Task.query.join(Project).filter(
        Project.company_id == g.api_company.id,
        Task.updated_at > since_dt
    ).all()
    
    return jsonify({
        'changes': {
            'projects': [{
                'id': p.id,
                'name': p.name,
                'status': p.status,
                'updated_at': p.updated_at.isoformat(),
                'action': 'updated'
            } for p in changed_projects],
            'tasks': [{
                'id': t.id,
                'name': t.name,
                'status': t.status,
                'progress': t.progress,
                'project_id': t.project_id,
                'updated_at': t.updated_at.isoformat(),
                'action': 'updated'
            } for t in changed_tasks]
        },
        'sync_timestamp': datetime.utcnow().isoformat()
    })

# Helper functions

def calculate_project_progress(project) -> float:
    """Calculate project progress based on tasks."""
    tasks = Task.query.filter_by(project_id=project.id).all()
    if not tasks:
        return 0.0
    
    total_progress = sum(task.progress for task in tasks)
    return round(total_progress / len(tasks), 2)

def calculate_phase_progress(phase) -> float:
    """Calculate phase progress based on tasks."""
    tasks = Task.query.filter_by(phase_id=phase.id).all()
    if not tasks:
        return 0.0
    
    total_progress = sum(task.progress for task in tasks)
    return round(total_progress / len(tasks), 2)

def log_activity(user_id: int, activity_type: str, details: str, 
                resource_type: str = None, resource_id: int = None):
    """Log user activity."""
    # Implementation would depend on your activity logging system
    pass

def trigger_webhook(event_type: str, data: Dict):
    """Trigger webhook for event."""
    webhooks = APIWebhook.query.filter_by(
        company_id=g.api_company.id,
        is_active=True
    ).filter(APIWebhook.events.contains([event_type])).all()
    
    for webhook in webhooks:
        # Queue webhook delivery (implement with Celery or similar)
        queue_webhook_delivery(webhook, event_type, data)

def queue_webhook_delivery(webhook: 'APIWebhook', event_type: str, data: Dict):
    """Queue webhook delivery for background processing."""
    # Implementation would use task queue like Celery
    import requests
    
    payload = {
        'event': event_type,
        'data': data,
        'timestamp': datetime.utcnow().isoformat(),
        'webhook_id': webhook.id
    }
    
    # Generate signature
    signature = hmac.new(
        webhook.secret.encode(),
        json.dumps(payload).encode(),
        hashlib.sha256
    ).hexdigest()
    
    headers = {
        'Content-Type': 'application/json',
        'X-Webhook-Signature': signature,
        'X-Webhook-Event': event_type
    }
    
    try:
        response = requests.post(webhook.url, json=payload, headers=headers, timeout=30)
        # Log delivery status
    except Exception as e:
        # Log delivery failure
        pass