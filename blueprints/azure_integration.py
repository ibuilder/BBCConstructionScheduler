"""
Microsoft Azure integration for AI analytics, Data Lakes, and Foundry services.
"""

from flask import Blueprint, request, jsonify, render_template, redirect, url_for
from flask_login import login_required, current_user
import os
import json
from datetime import datetime, timedelta
import requests

from app import db
from models import Project, Task, Company

azure_bp = Blueprint('azure', __name__, url_prefix='/azure')

# Azure Configuration
AZURE_TENANT_ID = os.environ.get('AZURE_TENANT_ID')
AZURE_CLIENT_ID = os.environ.get('AZURE_CLIENT_ID')
AZURE_CLIENT_SECRET = os.environ.get('AZURE_CLIENT_SECRET')
AZURE_SUBSCRIPTION_ID = os.environ.get('AZURE_SUBSCRIPTION_ID')

class AzureAIService:
    def __init__(self, access_token=None):
        self.access_token = access_token
        self.base_url = 'https://management.azure.com'
        self.ai_endpoint = os.environ.get('AZURE_AI_ENDPOINT', '')
        self.ai_key = os.environ.get('AZURE_AI_KEY', '')
        
        # Azure AI Foundry Studio endpoints
        self.foundry_endpoint = os.environ.get('AZURE_AI_FOUNDRY_ENDPOINT', '')
        self.foundry_key = os.environ.get('AZURE_AI_FOUNDRY_KEY', '')
        
        # Microsoft Fabric workspace info
        self.fabric_workspace = os.environ.get('MICROSOFT_FABRIC_WORKSPACE_ID', '')
        self.fabric_capacity = os.environ.get('MICROSOFT_FABRIC_CAPACITY_ID', '')
    
    def analyze_project_risks(self, project_data):
        """Use Azure AI to analyze project risks."""
        if not self.ai_endpoint or not self.ai_key:
            return {'error': 'Azure AI not configured'}
        
        try:
            headers = {
                'Ocp-Apim-Subscription-Key': self.ai_key,
                'Content-Type': 'application/json'
            }
            
            # Prepare project data for AI analysis
            analysis_data = {
                'project_name': project_data.get('name'),
                'tasks': project_data.get('tasks', []),
                'budget': project_data.get('budget'),
                'timeline': project_data.get('timeline'),
                'resources': project_data.get('resources', [])
            }
            
            response = requests.post(
                f'{self.ai_endpoint}/projects/risk-analysis',
                headers=headers,
                json=analysis_data,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            return {'error': f'AI analysis failed: {str(e)}'}
    
    def predict_completion_date(self, project_data):
        """Use Azure AI to predict project completion date."""
        try:
            headers = {
                'Ocp-Apim-Subscription-Key': self.ai_key,
                'Content-Type': 'application/json'
            }
            
            prediction_data = {
                'current_progress': project_data.get('progress', 0),
                'tasks_completed': len([t for t in project_data.get('tasks', []) if t.get('status') == 'completed']),
                'total_tasks': len(project_data.get('tasks', [])),
                'average_task_duration': project_data.get('avg_task_duration', 5),
                'resource_availability': project_data.get('resource_utilization', 80)
            }
            
            response = requests.post(
                f'{self.ai_endpoint}/projects/completion-prediction',
                headers=headers,
                json=prediction_data,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            return {'error': f'Prediction failed: {str(e)}'}
    
    def optimize_resource_allocation(self, resource_data):
        """Use Azure AI to optimize resource allocation."""
        try:
            headers = {
                'Ocp-Apim-Subscription-Key': self.ai_key,
                'Content-Type': 'application/json'
            }
            
            response = requests.post(
                f'{self.ai_endpoint}/resources/optimization',
                headers=headers,
                json=resource_data,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            return {'error': f'Resource optimization failed: {str(e)}'}

class AzureDataLake:
    def __init__(self, access_token=None):
        self.access_token = access_token
        self.storage_account = os.environ.get('AZURE_STORAGE_ACCOUNT', '')
        self.storage_key = os.environ.get('AZURE_STORAGE_KEY', '')
        self.container_name = 'construction-analytics'
    
    def upload_project_data(self, project_id, data):
        """Upload project data to Azure Data Lake."""
        try:
            from azure.storage.blob import BlobServiceClient
            
            blob_service = BlobServiceClient(
                account_url=f"https://{self.storage_account}.blob.core.windows.net",
                credential=self.storage_key
            )
            
            # Create container if it doesn't exist
            try:
                blob_service.create_container(self.container_name)
            except:
                pass  # Container already exists
            
            # Upload data as JSON
            blob_name = f"projects/{project_id}/data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            blob_client = blob_service.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            blob_client.upload_blob(
                json.dumps(data, default=str),
                overwrite=True
            )
            
            return {'success': True, 'blob_name': blob_name}
            
        except Exception as e:
            return {'error': f'Data upload failed: {str(e)}'}
    
    def get_analytics_data(self, project_id, days=30):
        """Retrieve analytics data from Data Lake."""
        try:
            from azure.storage.blob import BlobServiceClient
            
            blob_service = BlobServiceClient(
                account_url=f"https://{self.storage_account}.blob.core.windows.net",
                credential=self.storage_key
            )
            
            # List blobs for the project
            container_client = blob_service.get_container_client(self.container_name)
            blobs = list(container_client.list_blobs(name_starts_with=f"projects/{project_id}/"))
            
            # Filter by date range
            cutoff_date = datetime.now() - timedelta(days=days)
            recent_blobs = [b for b in blobs if b.last_modified >= cutoff_date]
            
            analytics_data = []
            for blob in recent_blobs[-10:]:  # Get last 10 entries
                blob_client = blob_service.get_blob_client(
                    container=self.container_name,
                    blob=blob.name
                )
                
                data = json.loads(blob_client.download_blob().readall())
                analytics_data.append({
                    'timestamp': blob.last_modified.isoformat(),
                    'data': data
                })
            
            return {'success': True, 'analytics': analytics_data}
            
        except Exception as e:
            return {'error': f'Analytics retrieval failed: {str(e)}'}

@azure_bp.route('/settings')
@login_required
def settings():
    """Azure integration settings page."""
    if current_user.role not in ['admin', 'manager']:
        return redirect(url_for('dashboard'))
    
    company = Company.query.get(current_user.company_id)
    
    return render_template('azure/settings.html', company=company)

@azure_bp.route('/ai/analyze-project/<int:project_id>', methods=['POST'])
@login_required
def analyze_project(project_id):
    """Run AI analysis on a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Gather project data
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    project_data = {
        'name': project.name,
        'budget': project.budget,
        'progress': project.progress,
        'start_date': project.start_date.isoformat() if project.start_date else None,
        'end_date': project.end_date.isoformat() if project.end_date else None,
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'status': task.status,
            'progress': task.progress,
            'duration': task.duration,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'estimated_cost': task.estimated_cost,
            'actual_cost': task.actual_cost
        } for task in tasks],
        'timeline': {
            'total_duration': sum(task.duration or 0 for task in tasks),
            'completed_tasks': len([t for t in tasks if t.status == 'completed']),
            'total_tasks': len(tasks)
        },
        'avg_task_duration': sum(task.duration or 0 for task in tasks) / len(tasks) if tasks else 0
    }
    
    # Run AI analysis
    ai_service = AzureAIService()
    
    # Get risk analysis
    risk_analysis = ai_service.analyze_project_risks(project_data)
    
    # Get completion prediction
    completion_prediction = ai_service.predict_completion_date(project_data)
    
    # Store data in Data Lake
    data_lake = AzureDataLake()
    upload_result = data_lake.upload_project_data(project_id, {
        'project_data': project_data,
        'analysis_timestamp': datetime.now().isoformat(),
        'risk_analysis': risk_analysis,
        'completion_prediction': completion_prediction
    })
    
    return jsonify({
        'success': True,
        'risk_analysis': risk_analysis,
        'completion_prediction': completion_prediction,
        'data_lake_upload': upload_result
    })

@azure_bp.route('/ai/optimize-resources/<int:project_id>', methods=['POST'])
@login_required
def optimize_resources(project_id):
    """Use Azure AI to optimize project resources."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Gather resource data
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    resource_data = {
        'project_id': project_id,
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'duration': task.duration,
            'assignee': task.assignee,
            'status': task.status,
            'resource_requirements': {
                'crew_size': 4,  # This would come from actual resource assignments
                'equipment_needed': ['excavator', 'crane'],
                'material_quantity': 100
            }
        } for task in tasks],
        'available_resources': {
            'crews': [
                {'id': 1, 'name': 'Crew A', 'capacity': 8, 'hourly_rate': 300},
                {'id': 2, 'name': 'Crew B', 'capacity': 6, 'hourly_rate': 250}
            ],
            'equipment': [
                {'id': 1, 'name': 'Excavator', 'hourly_rate': 150, 'availability': 0.8},
                {'id': 2, 'name': 'Crane', 'hourly_rate': 200, 'availability': 0.6}
            ]
        },
        'constraints': {
            'max_budget': project.budget,
            'deadline': project.end_date.isoformat() if project.end_date else None,
            'overtime_limit': 10  # hours per week
        }
    }
    
    ai_service = AzureAIService()
    optimization_result = ai_service.optimize_resource_allocation(resource_data)
    
    return jsonify({
        'success': True,
        'optimization': optimization_result
    })

@azure_bp.route('/analytics/dashboard/<int:project_id>')
@login_required
def analytics_dashboard(project_id):
    """Display Azure analytics dashboard for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get analytics data from Data Lake
    data_lake = AzureDataLake()
    analytics_result = data_lake.get_analytics_data(project_id, days=30)
    
    analytics_data = []
    if analytics_result.get('success'):
        analytics_data = analytics_result.get('analytics', [])
    
    return render_template('azure/analytics_dashboard.html', 
                         project=project, 
                         analytics_data=analytics_data)

@azure_bp.route('/foundry/sync/<int:project_id>', methods=['POST'])
@login_required
def sync_with_foundry(project_id):
    """Sync project data with Microsoft Foundry."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # This would integrate with Microsoft Foundry for advanced data analytics
    # For now, return a placeholder response
    
    try:
        from api_connectors import MicrosoftFoundryConnector
        
        # Initialize Fabric connector with environment variables
        tenant_id = os.environ.get('AZURE_TENANT_ID')
        client_id = os.environ.get('AZURE_CLIENT_ID') 
        client_secret = os.environ.get('AZURE_CLIENT_SECRET')
        workspace_id = os.environ.get('MICROSOFT_FABRIC_WORKSPACE_ID')
        
        if all([tenant_id, client_id, client_secret, workspace_id]):
            connector = MicrosoftFoundryConnector(tenant_id, client_id, client_secret, workspace_id)
            
            # Test connection first
            if connector.test_connection():
                # Sync construction datasets
                sync_result = connector.sync_construction_datasets()
                
                return jsonify({
                    'success': True,
                    'message': 'Successfully synced with Microsoft Fabric',
                    'datasets': sync_result.get('datasets', []),
                    'real_time_streaming': True,
                    'features_enabled': [
                        'Real-time data streaming',
                        'Advanced Power BI visualization', 
                        'Machine learning insights',
                        'Predictive maintenance',
                        'Supply chain optimization'
                    ]
                })
        
        return jsonify({
            'success': False,
            'message': 'Microsoft Fabric not configured - set environment variables',
            'required_vars': ['AZURE_TENANT_ID', 'AZURE_CLIENT_ID', 'AZURE_CLIENT_SECRET', 'MICROSOFT_FABRIC_WORKSPACE_ID']
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Fabric integration error: {str(e)}'
        })

@azure_bp.route('/ai/insights/<int:project_id>')
@login_required
def get_ai_insights(project_id):
    """Get AI-powered insights for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # This would call Azure AI services for real insights
    # For now, return sample insights
    
    insights = {
        'risks': [
            {
                'type': 'schedule',
                'level': 'high',
                'description': 'Weather delays may impact foundation work',
                'probability': 0.7,
                'impact': 'Could delay project by 5-7 days',
                'mitigation': 'Consider alternative foundation methods or indoor work'
            },
            {
                'type': 'budget',
                'level': 'medium',
                'description': 'Material costs trending above estimates',
                'probability': 0.6,
                'impact': 'Potential 8% budget overrun',
                'mitigation': 'Negotiate bulk pricing or alternative suppliers'
            }
        ],
        'opportunities': [
            {
                'type': 'efficiency',
                'description': 'Crew B consistently outperforming schedule',
                'impact': 'Potential to finish 3 days early',
                'recommendation': 'Assign Crew B to critical path activities'
            },
            {
                'type': 'cost_savings',
                'description': 'Equipment utilization below optimal',
                'impact': 'Potential $15K savings through optimization',
                'recommendation': 'Redistribute equipment across tasks'
            }
        ],
        'predictions': {
            'completion_date': '2024-03-15',
            'final_budget': project.budget * 1.02 if project.budget else 0,
            'quality_score': 94,
            'client_satisfaction': 91
        }
    }
    
    return jsonify({
        'success': True,
        'insights': insights,
        'generated_at': datetime.now().isoformat()
    })