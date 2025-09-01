"""
API blueprint for AJAX endpoints and external integrations.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
import json
import os

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/tasks/<int:task_id>/update-status', methods=['POST'])
@login_required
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

@api_bp.route('/pull-planning/<int:task_id>/update', methods=['POST'])
@login_required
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