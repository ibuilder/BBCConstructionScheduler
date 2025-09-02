"""
API blueprint for AJAX endpoints and external integrations.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from datetime import datetime
import json
import os

try:
    from security import rate_limit, validate_input, sanitize_html_input, log_security_event
except ImportError:
    # Fallback if security module not available
    def rate_limit(*args, **kwargs):
        def decorator(f):
            return f
        return decorator
    
    def validate_input(data, rules):
        return True, []
    
    def sanitize_html_input(text):
        return text
    
    def log_security_event(event_type, details, user_id=None, ip_address=None):
        pass

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/tasks/<int:task_id>/update-status', methods=['POST'])
@login_required
@rate_limit(max_requests=30, window=60)  # 30 requests per minute
def update_task_status(task_id):
    from models import Project, Task
    from flask import current_app
    db = current_app.extensions['sqlalchemy']
    
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    json_data = request.json or {}
    status = json_data.get('status')
    progress = json_data.get('progress', 0)
    
    if status in ['not_started', 'in_progress', 'completed', 'on_hold']:
        task.status = status
        task.progress = float(progress)
        
        # Auto-update pull planning status
        if status == 'completed':
            task.did_do = True
        elif status == 'in_progress':
            task.will_do = True
        
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'error': 'Invalid status'}), 400


@api_bp.route('/tasks/<int:task_id>', methods=['PUT'])
@login_required
@rate_limit(max_requests=20, window=60)  # 20 requests per minute
def update_task_details(task_id):
    """Update task details via unified editor"""
    from models import Project, Task
    from flask import current_app
    db = current_app.extensions['sqlalchemy']
    
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    json_data = request.json or {}
    
    try:
        # Update basic fields
        if 'name' in json_data:
            task.name = json_data['name']
        if 'description' in json_data:
            task.description = json_data['description']
        if 'status' in json_data:
            task.status = json_data['status']
        if 'priority' in json_data:
            task.priority = json_data['priority']
        if 'progress' in json_data:
            task.progress = float(json_data['progress'])
        if 'duration' in json_data:
            task.duration = int(json_data['duration'])
        
        # Handle date fields
        if 'start_date' in json_data and json_data['start_date']:
            task.start_date = datetime.strptime(json_data['start_date'], '%Y-%m-%d').date()
        if 'end_date' in json_data and json_data['end_date']:
            task.end_date = datetime.strptime(json_data['end_date'], '%Y-%m-%d').date()
        
        # Handle linear schedule specific fields
        if 'start_location' in json_data:
            task.start_location = float(json_data['start_location'])
        if 'end_location' in json_data:
            task.end_location = float(json_data['end_location'])
        if 'production_rate' in json_data:
            task.production_rate = float(json_data['production_rate'])
        
        # Handle assignments
        if 'assigned_to_id' in json_data:
            if json_data['assigned_to_id']:
                task.assigned_to_id = int(json_data['assigned_to_id'])
            else:
                task.assigned_to_id = None
        
        task.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'task': {
                'id': task.id,
                'name': task.name,
                'status': task.status,
                'priority': task.priority,
                'progress': task.progress,
                'start_date': task.start_date.isoformat() if task.start_date else None,
                'end_date': task.end_date.isoformat() if task.end_date else None,
                'updated_at': task.updated_at.isoformat()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/tasks/<int:task_id>/constraints', methods=['GET'])
@login_required
@rate_limit(max_requests=60, window=60)  # 60 requests per minute
def get_task_constraints(task_id):
    """Get constraints for a task"""
    from models import Project, Task
    
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    # For now return mock data - could be enhanced with actual constraints model
    constraints = []
    if task.constraints:
        # Assuming constraints is stored as text, parse or return mock data
        constraints = [
            {'id': 1, 'description': 'Waiting for materials', 'type': 'materials'},
            {'id': 2, 'description': 'Equipment availability', 'type': 'equipment'}
        ]
    
    return jsonify(constraints)


@api_bp.route('/tasks/<int:task_id>/constraints', methods=['POST'])
@login_required
@rate_limit(max_requests=10, window=60)  # 10 requests per minute
def add_task_constraint(task_id):
    """Add a constraint to a task"""
    from models import Project, Task
    from flask import current_app
    db = current_app.extensions['sqlalchemy']
    
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    json_data = request.json or {}
    constraint_text = json_data.get('description', '')
    
    if constraint_text:
        # For now just append to constraints field (could be enhanced with proper model)
        current_constraints = task.constraints or ''
        if current_constraints:
            current_constraints += '; '
        current_constraints += constraint_text
        
        task.constraints = current_constraints
        task.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'success': True, 'id': len(current_constraints.split('; '))})
    
    return jsonify({'error': 'No constraint description provided'}), 400


@api_bp.route('/users', methods=['GET'])
@login_required
@rate_limit(max_requests=30, window=60)  # 30 requests per minute
def get_users():
    """Get users for assignment dropdowns"""
    from models import User
    
    users = User.query.filter(
        User.company_id == current_user.company_id,
        User._is_active == True
    ).all()
    
    return jsonify([
        {
            'id': user.id,
            'username': user.username,
            'full_name': user.full_name or user.username
        }
        for user in users
    ])

@api_bp.route('/pull-planning/<int:task_id>/update', methods=['POST'])
@login_required
@rate_limit(max_requests=20, window=60)  # 20 requests per minute
def update_pull_planning(task_id):
    from models import Project, Task
    from flask import current_app
    db = current_app.extensions['sqlalchemy']
    
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    data = request.json or {}
    task.can_do = data.get('can_do', task.can_do)
    task.will_do = data.get('will_do', task.will_do)
    task.did_do = data.get('did_do', task.did_do)
    
    if 'constraints' in data and data['constraints'] is not None:
        task.constraints = data['constraints']
    
    db.session.commit()
    return jsonify({'success': True})

# API Connector Management Endpoints
@api_bp.route('/connectors/status', methods=['GET'])
@login_required
def get_connector_status():
    """Get status of all configured API connectors."""
    if current_user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        from api_connectors import ConnectorManager, create_connector_from_config
        
        # Get connector configurations from environment/database
        connector_configs = get_connector_configurations()
        
        manager = ConnectorManager()
        
        # Initialize connectors from config
        for name, config in connector_configs.items():
            try:
                connector = create_connector_from_config(config['type'], config)
                manager.register_connector(name, connector)
            except Exception as e:
                continue  # Skip failed connector initialization
        
        status = manager.get_connector_status()
        return jsonify({'connectors': status})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/connectors/test/<connector_name>', methods=['POST'])
@login_required
def test_connector(connector_name):
    """Test a specific API connector connection."""
    if current_user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        from api_connectors import create_connector_from_config
        
        config = request.json or {}
        connector_type = config.get('type')
        
        if not connector_type:
            return jsonify({'error': 'Connector type required'}), 400
        
        connector = create_connector_from_config(connector_type, config)
        is_connected = connector.test_connection()
        
        return jsonify({
            'connector': connector_name,
            'connected': is_connected,
            'test_time': current_app.extensions.get('datetime', {}).get('now', lambda: 'unknown')()
        })
        
    except Exception as e:
        return jsonify({'error': str(e), 'connected': False}), 500

@api_bp.route('/connectors/azure-ai/analyze', methods=['POST'])
@login_required
def azure_ai_analyze():
    """Analyze text using Azure AI services."""
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    try:
        from api_connectors import AzureAIConnector
        
        data = request.json or {}
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'Text content required'}), 400
        
        # Get Azure AI configuration
        config = get_connector_config('azure_ai')
        if not config:
            return jsonify({'error': 'Azure AI not configured'}), 404
        
        connector = AzureAIConnector(
            api_key=config['api_key'],
            endpoint=config['endpoint'],
            region=config.get('region', 'eastus')
        )
        
        analysis = connector.analyze_project_text(text)
        return jsonify(analysis)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/connectors/procore/sync/<int:project_id>', methods=['POST'])
@login_required
def procore_sync_project(project_id):
    """Sync project data from Procore."""
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    try:
        from api_connectors import ProcoreConnector
        from models import Project
        
        # Verify user has access to project
        project = Project.query.filter_by(
            id=project_id, 
            company_id=current_user.company_id
        ).first_or_404()
        
        data = request.json or {}
        procore_project_id = data.get('procore_project_id')
        
        if not procore_project_id:
            return jsonify({'error': 'Procore project ID required'}), 400
        
        # Get Procore configuration
        config = get_connector_config('procore')
        if not config:
            return jsonify({'error': 'Procore not configured'}), 404
        
        connector = ProcoreConnector(
            client_id=config['client_id'],
            client_secret=config['client_secret'],
            access_token=config.get('access_token')
        )
        
        result = connector.sync_schedule_to_local(procore_project_id, project_id)
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/connectors/foundry/sync', methods=['POST'])
@login_required
def foundry_sync_datasets():
    """Sync construction datasets from Microsoft Foundry."""
    if current_user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        from api_connectors import MicrosoftFoundryConnector
        
        # Get Foundry configuration
        config = get_connector_config('microsoft_foundry')
        if not config:
            return jsonify({'error': 'Microsoft Foundry not configured'}), 404
        
        connector = MicrosoftFoundryConnector(
            tenant_id=config['tenant_id'],
            client_id=config['client_id'],
            client_secret=config['client_secret'],
            workspace_id=config['workspace_id']
        )
        
        result = connector.sync_construction_datasets()
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def get_connector_configurations():
    """Get all connector configurations from environment variables."""
    configs = {}
    
    # Azure AI configuration
    if all(os.environ.get(key) for key in ['AZURE_AI_KEY', 'AZURE_AI_ENDPOINT']):
        configs['azure_ai'] = {
            'type': 'azure_ai',
            'api_key': os.environ.get('AZURE_AI_KEY'),
            'endpoint': os.environ.get('AZURE_AI_ENDPOINT'),
            'region': os.environ.get('AZURE_AI_REGION', 'eastus')
        }
    
    # Azure Data Lake configuration
    if all(os.environ.get(key) for key in ['AZURE_STORAGE_ACCOUNT', 'AZURE_STORAGE_KEY']):
        configs['azure_data_lake'] = {
            'type': 'azure_data_lake',
            'account_name': os.environ.get('AZURE_STORAGE_ACCOUNT'),
            'account_key': os.environ.get('AZURE_STORAGE_KEY'),
            'container_name': os.environ.get('AZURE_STORAGE_CONTAINER', 'construction-data')
        }
    
    # Microsoft Foundry configuration
    if all(os.environ.get(key) for key in ['FOUNDRY_TENANT_ID', 'FOUNDRY_CLIENT_ID', 'FOUNDRY_CLIENT_SECRET', 'FOUNDRY_WORKSPACE_ID']):
        configs['microsoft_foundry'] = {
            'type': 'microsoft_foundry',
            'tenant_id': os.environ.get('FOUNDRY_TENANT_ID'),
            'client_id': os.environ.get('FOUNDRY_CLIENT_ID'),
            'client_secret': os.environ.get('FOUNDRY_CLIENT_SECRET'),
            'workspace_id': os.environ.get('FOUNDRY_WORKSPACE_ID')
        }
    
    # Procore configuration
    if all(os.environ.get(key) for key in ['PROCORE_CLIENT_ID', 'PROCORE_CLIENT_SECRET']):
        configs['procore'] = {
            'type': 'procore',
            'client_id': os.environ.get('PROCORE_CLIENT_ID'),
            'client_secret': os.environ.get('PROCORE_CLIENT_SECRET'),
            'access_token': os.environ.get('PROCORE_ACCESS_TOKEN')
        }
    
    return configs

def get_connector_config(connector_name):
    """Get configuration for a specific connector."""
    all_configs = get_connector_configurations()
    return all_configs.get(connector_name)