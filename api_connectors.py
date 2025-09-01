"""
API connectors for external data sources and services.
Includes Microsoft Azure services and Procore integration.
"""

import requests
import json
import os
from datetime import datetime, timedelta
from flask import current_app, flash
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

class BaseAPIConnector:
    """Base class for all API connectors."""
    
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Construction-Scheduler/1.0',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        })
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make authenticated API request."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else {}
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed: {e}")
            raise APIConnectorError(f"API request failed: {str(e)}")
    
    def test_connection(self) -> bool:
        """Test API connection and authentication."""
        raise NotImplementedError("Subclasses must implement test_connection")

class APIConnectorError(Exception):
    """Custom exception for API connector errors."""
    pass

class AzureAIConnector(BaseAPIConnector):
    """Connector for Azure AI services including Cognitive Services and Machine Learning."""
    
    def __init__(self, api_key: str, endpoint: str, region: str = "eastus"):
        self.region = region
        self.endpoint = endpoint
        super().__init__(api_key, endpoint)
        self.session.headers.update({
            'Ocp-Apim-Subscription-Key': api_key
        })
    
    def test_connection(self) -> bool:
        """Test Azure AI connection."""
        try:
            # Test with a simple API call to check connectivity
            response = self._make_request('GET', '/text/analytics/v3.1/languages', 
                                        params={'documents': [{'id': '1', 'text': 'test'}]})
            return True
        except Exception as e:
            logger.error(f"Azure AI connection test failed: {e}")
            return False
    
    def analyze_project_text(self, text: str) -> Dict[str, Any]:
        """Analyze project description or notes using Azure Text Analytics."""
        try:
            documents = [{'id': '1', 'text': text}]
            
            # Get key phrases
            key_phrases_response = self._make_request('POST', '/text/analytics/v3.1/keyPhrases',
                                                    json={'documents': documents})
            
            # Get sentiment
            sentiment_response = self._make_request('POST', '/text/analytics/v3.1/sentiment',
                                                  json={'documents': documents})
            
            key_phrases = key_phrases_response.get('documents', [{}])[0].get('keyPhrases', []) if key_phrases_response else []
            sentiment_data = sentiment_response.get('documents', [{}])[0] if sentiment_response else {}
            
            return {
                'key_phrases': key_phrases,
                'sentiment': sentiment_data.get('sentiment', 'neutral'),
                'confidence_scores': sentiment_data.get('confidenceScores', {})
            }
        except Exception as e:
            logger.error(f"Text analysis failed: {e}")
            return {}
    
    def predict_project_risk(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Use Azure ML to predict project risks."""
        try:
            # Prepare data for ML model
            features = {
                'budget': project_data.get('budget', 0),
                'duration_days': project_data.get('duration', 0),
                'task_count': project_data.get('task_count', 0),
                'resource_count': project_data.get('resource_count', 0),
                'complexity_score': project_data.get('complexity', 1)
            }
            
            # Call ML endpoint (this would be a custom deployed model)
            prediction_response = self._make_request('POST', '/models/project-risk/predict',
                                                   json={'features': features})
            
            return {
                'risk_score': prediction_response.get('risk_score', 0.5) if prediction_response else 0.5,
                'risk_factors': prediction_response.get('factors', []) if prediction_response else [],
                'recommendations': prediction_response.get('recommendations', []) if prediction_response else []
            }
        except Exception as e:
            logger.error(f"Risk prediction failed: {e}")
            return {'risk_score': 0.5, 'risk_factors': [], 'recommendations': []}

class AzureDataLakeConnector(BaseAPIConnector):
    """Connector for Azure Data Lake Storage and Analytics."""
    
    def __init__(self, account_name: str, account_key: str, container_name: str = "construction-data"):
        self.account_name = account_name
        self.account_key = account_key
        self.container_name = container_name
        base_url = f"https://{account_name}.dfs.core.windows.net"
        super().__init__(account_key, base_url)
        
        # Azure Data Lake uses different auth
        self.session.headers.update({
            'Authorization': f'SharedKey {account_name}:{account_key}',
            'x-ms-version': '2020-04-08'
        })
    
    def test_connection(self) -> bool:
        """Test Data Lake connection."""
        try:
            # List files in container
            self._make_request('GET', f'/{self.container_name}?resource=filesystem')
            return True
        except Exception as e:
            logger.error(f"Data Lake connection test failed: {e}")
            return False
    
    def upload_project_data(self, project_id: int, data: Dict[str, Any]) -> bool:
        """Upload project data to Data Lake."""
        try:
            file_path = f"projects/{project_id}/data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
            # Create file
            self._make_request('PUT', f'/{self.container_name}/{file_path}?resource=file')
            
            # Upload data
            self._make_request('PATCH', f'/{self.container_name}/{file_path}?action=append&position=0',
                             data=json.dumps(data),
                             headers={'Content-Type': 'application/octet-stream'})
            
            # Flush data
            self._make_request('PATCH', f'/{self.container_name}/{file_path}?action=flush&position={len(json.dumps(data))}')
            
            return True
        except Exception as e:
            logger.error(f"Data upload failed: {e}")
            return False
    
    def get_historical_data(self, project_type: str, filters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Retrieve historical project data for analysis."""
        try:
            # List files matching criteria
            response = self._make_request('GET', f'/{self.container_name}/historical/{project_type}?resource=directory')
            
            # This would typically involve more complex querying
            # For now, return sample structure
            return [
                {
                    'project_id': 'sample_001',
                    'duration': 120,
                    'budget': 500000,
                    'completion_rate': 0.95,
                    'cost_variance': 0.08
                }
            ]
        except Exception as e:
            logger.error(f"Historical data retrieval failed: {e}")
            return []

class MicrosoftFoundryConnector(BaseAPIConnector):
    """Connector for Microsoft Foundry data platform."""
    
    def __init__(self, tenant_id: str, client_id: str, client_secret: str, workspace_id: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.workspace_id = workspace_id
        self.access_token = None
        
        base_url = f"https://api.fabric.microsoft.com/v1/workspaces/{workspace_id}"
        super().__init__(client_secret, base_url)
    
    def _get_access_token(self) -> str:
        """Get OAuth access token for Foundry API."""
        try:
            auth_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
            auth_data = {
                'grant_type': 'client_credentials',
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'scope': 'https://api.fabric.microsoft.com/.default'
            }
            
            response = requests.post(auth_url, data=auth_data)
            response.raise_for_status()
            
            token_data = response.json()
            self.access_token = token_data['access_token']
            
            # Update session headers
            self.session.headers.update({
                'Authorization': f'Bearer {self.access_token}'
            })
            
            return self.access_token
        except Exception as e:
            logger.error(f"Token acquisition failed: {e}")
            raise APIConnectorError(f"Authentication failed: {str(e)}")
    
    def test_connection(self) -> bool:
        """Test Foundry connection."""
        try:
            if not self.access_token:
                self._get_access_token()
            
            # Test with workspace info
            response = self._make_request('GET', '/info')
            return True
        except Exception as e:
            logger.error(f"Foundry connection test failed: {e}")
            return False
    
    def sync_construction_datasets(self) -> Dict[str, Any]:
        """Sync construction industry datasets from Foundry."""
        try:
            if not self.access_token:
                self._get_access_token()
            
            # Get available datasets
            datasets = self._make_request('GET', '/datasets')
            
            construction_datasets = []
            for dataset in datasets.get('data', []):
                if any(keyword in dataset.get('name', '').lower() 
                      for keyword in ['construction', 'building', 'project', 'schedule']):
                    
                    # Get dataset details
                    details = self._make_request('GET', f'/datasets/{dataset["id"]}')
                    construction_datasets.append(details)
            
            return {
                'datasets_found': len(construction_datasets),
                'datasets': construction_datasets,
                'last_sync': datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Dataset sync failed: {e}")
            return {'datasets_found': 0, 'datasets': [], 'error': str(e)}

class ProcoreConnector(BaseAPIConnector):
    """Connector for Procore construction management platform."""
    
    def __init__(self, client_id: str, client_secret: str, access_token: Optional[str] = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = access_token
        
        base_url = "https://api.procore.com/rest/v1.0"
        # Use client_secret as fallback if no access_token provided
        api_key = access_token if access_token else client_secret
        super().__init__(api_key, base_url)
        
        if access_token:
            self.session.headers.update({
                'Authorization': f'Bearer {access_token}'
            })
    
    def _get_access_token(self, username: str, password: str) -> str:
        """Get OAuth access token for Procore API."""
        try:
            auth_url = "https://login.procore.com/oauth/token"
            auth_data = {
                'grant_type': 'password',
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'username': username,
                'password': password
            }
            
            response = requests.post(auth_url, data=auth_data)
            response.raise_for_status()
            
            token_data = response.json()
            self.access_token = token_data['access_token']
            
            # Update session headers
            self.session.headers.update({
                'Authorization': f'Bearer {self.access_token}'
            })
            
            return self.access_token
        except Exception as e:
            logger.error(f"Procore token acquisition failed: {e}")
            raise APIConnectorError(f"Procore authentication failed: {str(e)}")
    
    def test_connection(self) -> bool:
        """Test Procore connection."""
        try:
            # Test with company info
            response = self._make_request('GET', '/companies')
            return True
        except Exception as e:
            logger.error(f"Procore connection test failed: {e}")
            return False
    
    def get_projects(self, company_id: int) -> List[Dict[str, Any]]:
        """Get list of projects from Procore."""
        try:
            response = self._make_request('GET', f'/projects', 
                                        params={'company_id': company_id})
            return response.get('data', [])
        except Exception as e:
            logger.error(f"Failed to get Procore projects: {e}")
            return []
    
    def get_project_schedule(self, project_id: int) -> Dict[str, Any]:
        """Get project schedule data from Procore."""
        try:
            # Get schedule activities
            activities = self._make_request('GET', f'/projects/{project_id}/schedule/activities')
            
            # Get schedule milestones
            milestones = self._make_request('GET', f'/projects/{project_id}/schedule/milestones')
            
            # Get project information
            project_info = self._make_request('GET', f'/projects/{project_id}')
            
            return {
                'project_info': project_info,
                'activities': activities.get('data', []),
                'milestones': milestones.get('data', []),
                'retrieved_at': datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Failed to get Procore schedule: {e}")
            return {}
    
    def sync_schedule_to_local(self, procore_project_id: int, local_project_id: int) -> Dict[str, Any]:
        """Sync Procore schedule data to local project."""
        try:
            from models import Project, Task, Phase
            from flask import current_app
            db = current_app.extensions['sqlalchemy']
            
            # Get Procore schedule data
            schedule_data = self.get_project_schedule(procore_project_id)
            
            if not schedule_data:
                return {'success': False, 'error': 'No schedule data retrieved'}
            
            # Get local project
            project = Project.query.get(local_project_id)
            if not project:
                return {'success': False, 'error': 'Local project not found'}
            
            tasks_created = 0
            tasks_updated = 0
            
            # Sync activities as tasks
            for activity in schedule_data.get('activities', []):
                activity_id = activity.get('id')
                if not activity_id:
                    continue
                    
                # Check if task exists (by name and project for now, since external_id doesn't exist)
                existing_task = Task.query.filter_by(
                    project_id=local_project_id,
                    name=activity.get('name', 'Unnamed Activity')
                ).first()
                
                if existing_task:
                    # Update existing task
                    existing_task.description = activity.get('description', existing_task.description)
                    if activity.get('start_date'):
                        existing_task.start_date = datetime.fromisoformat(activity.get('start_date', '').replace('Z', '+00:00')).date()
                    if activity.get('finish_date'):
                        existing_task.end_date = datetime.fromisoformat(activity.get('finish_date', '').replace('Z', '+00:00')).date()
                    existing_task.progress = activity.get('percent_complete', existing_task.progress)
                    # Store Procore ID in description for reference
                    if f"Procore ID: {activity_id}" not in existing_task.description:
                        existing_task.description += f" (Procore ID: {activity_id})"
                    tasks_updated += 1
                else:
                    # Create new task
                    task = Task()
                    task.name = activity.get('name', 'Unnamed Activity')
                    task.description = activity.get('description', '') + f" (Procore ID: {activity_id})"
                    task.project_id = local_project_id
                    
                    # Parse dates
                    if activity.get('start_date'):
                        task.start_date = datetime.fromisoformat(activity.get('start_date').replace('Z', '+00:00')).date()
                    if activity.get('finish_date'):
                        task.end_date = datetime.fromisoformat(activity.get('finish_date').replace('Z', '+00:00')).date()
                    
                    # Calculate duration
                    if task.start_date and task.end_date:
                        task.duration = (task.end_date - task.start_date).days
                    
                    task.progress = activity.get('percent_complete', 0)
                    task.status = 'in_progress' if task.progress > 0 else 'not_started'
                    task.priority = 'medium'
                    
                    db.session.add(task)
                    tasks_created += 1
            
            db.session.commit()
            
            return {
                'success': True,
                'tasks_created': tasks_created,
                'tasks_updated': tasks_updated,
                'total_activities': len(schedule_data.get('activities', [])),
                'sync_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            try:
                if 'db' in locals() and db:
                    db.session.rollback()
            except:
                pass
            logger.error(f"Failed to sync Procore schedule: {e}")
            return {'success': False, 'error': str(e)}

class ConnectorManager:
    """Manager class for handling multiple API connectors."""
    
    def __init__(self):
        self.connectors = {}
    
    def register_connector(self, name: str, connector: BaseAPIConnector):
        """Register a new API connector."""
        self.connectors[name] = connector
    
    def get_connector(self, name: str) -> Optional[BaseAPIConnector]:
        """Get a registered connector by name."""
        return self.connectors.get(name)
    
    def test_all_connections(self) -> Dict[str, bool]:
        """Test all registered connectors."""
        results = {}
        for name, connector in self.connectors.items():
            try:
                results[name] = connector.test_connection()
            except Exception as e:
                logger.error(f"Connection test failed for {name}: {e}")
                results[name] = False
        return results
    
    def get_connector_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all connectors."""
        status = {}
        for name, connector in self.connectors.items():
            try:
                is_connected = connector.test_connection()
                status[name] = {
                    'connected': is_connected,
                    'type': type(connector).__name__,
                    'last_check': datetime.now().isoformat()
                }
            except Exception as e:
                status[name] = {
                    'connected': False,
                    'error': str(e),
                    'type': type(connector).__name__,
                    'last_check': datetime.now().isoformat()
                }
        return status

def create_connector_from_config(connector_type: str, config: Dict[str, Any]) -> BaseAPIConnector:
    """Factory function to create connectors from configuration."""
    if connector_type == 'azure_ai':
        return AzureAIConnector(
            api_key=config['api_key'],
            endpoint=config['endpoint'],
            region=config.get('region', 'eastus')
        )
    elif connector_type == 'azure_data_lake':
        return AzureDataLakeConnector(
            account_name=config['account_name'],
            account_key=config['account_key'],
            container_name=config.get('container_name', 'construction-data')
        )
    elif connector_type == 'microsoft_foundry':
        return MicrosoftFoundryConnector(
            tenant_id=config['tenant_id'],
            client_id=config['client_id'],
            client_secret=config['client_secret'],
            workspace_id=config['workspace_id']
        )
    elif connector_type == 'procore':
        return ProcoreConnector(
            client_id=config['client_id'],
            client_secret=config['client_secret'],
            access_token=config.get('access_token')
        )
    else:
        raise ValueError(f"Unknown connector type: {connector_type}")