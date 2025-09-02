"""
Procore API integration for schedule data synchronization.
"""

from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
import requests
import json
from datetime import datetime, timedelta
import os

from app import db
from models import Project, Task, Phase, Company

procore_bp = Blueprint('procore', __name__, url_prefix='/procore')

# Procore API Configuration
PROCORE_BASE_URL = 'https://sandbox-api.procore.com/rest/v1.0'
PROCORE_CLIENT_ID = os.environ.get('PROCORE_CLIENT_ID')
PROCORE_CLIENT_SECRET = os.environ.get('PROCORE_CLIENT_SECRET')
PROCORE_REDIRECT_URI = os.environ.get('PROCORE_REDIRECT_URI')

class ProcoreAPI:
    def __init__(self, access_token=None):
        self.access_token = access_token
        self.base_url = PROCORE_BASE_URL
        self.headers = {
            'Authorization': f'Bearer {access_token}' if access_token else None,
            'Content-Type': 'application/json',
            'Procore-Company-Id': None  # Will be set per request
        }
    
    def get_companies(self):
        """Get list of companies the user has access to."""
        if not self.access_token:
            return {'error': 'No access token'}
        
        try:
            response = requests.get(
                f'{self.base_url}/companies',
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'error': str(e)}
    
    def get_projects(self, company_id):
        """Get projects for a specific company."""
        self.headers['Procore-Company-Id'] = str(company_id)
        
        try:
            response = requests.get(
                f'{self.base_url}/projects',
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'error': str(e)}
    
    def get_schedule_activities(self, company_id, project_id):
        """Get schedule activities (tasks) for a project."""
        self.headers['Procore-Company-Id'] = str(company_id)
        
        try:
            response = requests.get(
                f'{self.base_url}/projects/{project_id}/schedule/activities',
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'error': str(e)}
    
    def create_schedule_activity(self, company_id, project_id, activity_data):
        """Create a new schedule activity in Procore."""
        self.headers['Procore-Company-Id'] = str(company_id)
        
        try:
            response = requests.post(
                f'{self.base_url}/projects/{project_id}/schedule/activities',
                headers=self.headers,
                json={'schedule_activity': activity_data},
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'error': str(e)}
    
    def update_schedule_activity(self, company_id, project_id, activity_id, activity_data):
        """Update an existing schedule activity in Procore."""
        self.headers['Procore-Company-Id'] = str(company_id)
        
        try:
            response = requests.patch(
                f'{self.base_url}/projects/{project_id}/schedule/activities/{activity_id}',
                headers=self.headers,
                json={'schedule_activity': activity_data},
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'error': str(e)}

@procore_bp.route('/auth')
@login_required
def auth():
    """Initiate Procore OAuth authentication."""
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions for Procore integration', 'error')
        return redirect(url_for('dashboard'))
    
    # Build OAuth URL
    auth_url = (
        f'https://app.procore.com/oauth/authorize'
        f'?response_type=code'
        f'&client_id={PROCORE_CLIENT_ID}'
        f'&redirect_uri={PROCORE_REDIRECT_URI}'
        f'&scope=project_schedule'
    )
    
    return redirect(auth_url)

@procore_bp.route('/callback')
@login_required
def callback():
    """Handle Procore OAuth callback."""
    code = request.args.get('code')
    if not code:
        flash('Authorization failed', 'error')
        return redirect(url_for('dashboard'))
    
    # Exchange code for access token
    token_data = {
        'grant_type': 'authorization_code',
        'code': code,
        'client_id': PROCORE_CLIENT_ID,
        'client_secret': PROCORE_CLIENT_SECRET,
        'redirect_uri': PROCORE_REDIRECT_URI
    }
    
    try:
        response = requests.post(
            'https://app.procore.com/oauth/token',
            data=token_data,
            timeout=30
        )
        response.raise_for_status()
        token_info = response.json()
        
        # Store token in user's company record
        company = Company.query.get(current_user.company_id)
        if company:
            company.procore_access_token = token_info.get('access_token')
            company.procore_refresh_token = token_info.get('refresh_token')
            company.procore_token_expires = datetime.now() + timedelta(seconds=token_info.get('expires_in', 3600))
            db.session.commit()
            
            flash('Procore integration configured successfully!', 'success')
        else:
            flash('Error saving Procore configuration', 'error')
            
    except requests.exceptions.RequestException as e:
        flash(f'Failed to authenticate with Procore: {str(e)}', 'error')
    
    return redirect(url_for('procore.settings'))

@procore_bp.route('/settings')
@login_required
def settings():
    """Procore integration settings page."""
    company = Company.query.get(current_user.company_id)
    
    # Check if we have a valid token
    has_token = (
        company and 
        company.procore_access_token and 
        company.procore_token_expires and 
        company.procore_token_expires > datetime.now()
    )
    
    procore_projects = []
    if has_token:
        # Get Procore projects
        api = ProcoreAPI(company.procore_access_token)
        companies_result = api.get_companies()
        
        if 'error' not in companies_result and companies_result:
            # Use first company for now
            procore_company_id = companies_result[0]['id']
            projects_result = api.get_projects(procore_company_id)
            
            if 'error' not in projects_result:
                procore_projects = projects_result
    
    return render_template('procore/settings.html', 
                         company=company, 
                         has_token=has_token,
                         procore_projects=procore_projects)

@procore_bp.route('/sync/projects/<int:project_id>', methods=['POST'])
@login_required
def sync_project(project_id):
    """Sync a project with Procore."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    company = Company.query.get(current_user.company_id)
    if not company or not company.procore_access_token:
        return jsonify({'error': 'Procore not configured'}), 400
    
    data = request.get_json()
    procore_project_id = data.get('procore_project_id')
    procore_company_id = data.get('procore_company_id')
    sync_direction = data.get('direction', 'both')  # 'to_procore', 'from_procore', 'both'
    
    if not procore_project_id or not procore_company_id:
        return jsonify({'error': 'Procore project and company IDs required'}), 400
    
    api = ProcoreAPI(company.procore_access_token)
    
    try:
        if sync_direction in ['from_procore', 'both']:
            # Import from Procore
            result = import_from_procore(api, procore_company_id, procore_project_id, project)
            if 'error' in result:
                return jsonify(result), 400
        
        if sync_direction in ['to_procore', 'both']:
            # Export to Procore
            result = export_to_procore(api, procore_company_id, procore_project_id, project)
            if 'error' in result:
                return jsonify(result), 400
        
        return jsonify({
            'success': True,
            'message': 'Project synchronized successfully with Procore'
        })
        
    except Exception as e:
        return jsonify({'error': f'Sync failed: {str(e)}'}), 500

def import_from_procore(api, procore_company_id, procore_project_id, project):
    """Import schedule data from Procore."""
    # Get activities from Procore
    activities_result = api.get_schedule_activities(procore_company_id, procore_project_id)
    
    if 'error' in activities_result:
        return activities_result
    
    activities = activities_result
    
    # Create a default phase if none exists
    phase = Phase.query.filter_by(project_id=project.id).first()
    if not phase:
        phase = Phase()
        phase.name = 'Imported from Procore'
        phase.project_id = project.id
        db.session.add(phase)
        db.session.flush()
    
    imported_count = 0
    
    for activity in activities:
        # Check if task already exists (by name)
        existing_task = Task.query.filter_by(
            project_id=project.id,
            name=activity.get('name', '')
        ).first()
        
        if not existing_task:
            task = Task()
            task.name = activity.get('name', 'Untitled Task')
            task.description = activity.get('description', '')
            task.project_id = project.id
            task.phase_id = phase.id
            
            # Map Procore fields to our fields
            if activity.get('start_date'):
                try:
                    task.start_date = datetime.strptime(activity['start_date'], '%Y-%m-%d')
                except ValueError:
                    pass
            
            if activity.get('finish_date'):
                try:
                    task.end_date = datetime.strptime(activity['finish_date'], '%Y-%m-%d')
                except ValueError:
                    pass
            
            task.duration = activity.get('duration', 1)
            task.progress = activity.get('percent_complete', 0.0)
            
            # Map status
            procore_status = activity.get('status', '').lower()
            if 'complete' in procore_status:
                task.status = 'completed'
            elif 'progress' in procore_status or 'active' in procore_status:
                task.status = 'in_progress'
            else:
                task.status = 'not_started'
            
            # Store Procore ID for future syncing
            task.external_id = str(activity.get('id', ''))
            
            db.session.add(task)
            imported_count += 1
    
    db.session.commit()
    
    return {
        'success': True,
        'imported_count': imported_count
    }

def export_to_procore(api, procore_company_id, procore_project_id, project):
    """Export schedule data to Procore."""
    tasks = Task.query.filter_by(project_id=project.id).all()
    
    exported_count = 0
    
    for task in tasks:
        # Prepare activity data for Procore
        activity_data = {
            'name': task.name,
            'description': task.description or '',
            'duration': task.duration or 1,
            'percent_complete': task.progress or 0.0
        }
        
        if task.start_date:
            activity_data['start_date'] = task.start_date.strftime('%Y-%m-%d')
        
        if task.end_date:
            activity_data['finish_date'] = task.end_date.strftime('%Y-%m-%d')
        
        # Map our status to Procore status
        status_mapping = {
            'not_started': 'Not Started',
            'in_progress': 'In Progress',
            'completed': 'Complete',
            'on_hold': 'Not Started'
        }
        activity_data['status'] = status_mapping.get(task.status, 'Not Started')
        
        # Check if task already exists in Procore
        if task.external_id:
            # Update existing activity
            result = api.update_schedule_activity(
                procore_company_id, 
                procore_project_id, 
                task.external_id, 
                activity_data
            )
        else:
            # Create new activity
            result = api.create_schedule_activity(
                procore_company_id, 
                procore_project_id, 
                activity_data
            )
            
            if 'error' not in result and result.get('id'):
                # Store the Procore ID
                task.external_id = str(result['id'])
        
        if 'error' not in result:
            exported_count += 1
    
    db.session.commit()
    
    return {
        'success': True,
        'exported_count': exported_count
    }

@procore_bp.route('/webhook', methods=['POST'])
def webhook():
    """Handle Procore webhooks for real-time updates."""
    # Verify webhook signature if needed
    # signature = request.headers.get('X-Procore-Signature')
    
    try:
        payload = request.get_json()
        event_type = payload.get('event_type')
        
        if event_type == 'schedule_activity.updated':
            handle_activity_update(payload)
        elif event_type == 'schedule_activity.created':
            handle_activity_creation(payload)
        elif event_type == 'schedule_activity.deleted':
            handle_activity_deletion(payload)
        
        return jsonify({'status': 'success'}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

def handle_activity_update(payload):
    """Handle Procore activity update webhook."""
    activity_data = payload.get('resource', {})
    procore_activity_id = str(activity_data.get('id', ''))
    
    # Find the corresponding task
    task = Task.query.filter_by(external_id=procore_activity_id).first()
    
    if task:
        # Update task with Procore data
        task.name = activity_data.get('name', task.name)
        task.progress = activity_data.get('percent_complete', task.progress)
        
        # Update status
        procore_status = activity_data.get('status', '').lower()
        if 'complete' in procore_status:
            task.status = 'completed'
        elif 'progress' in procore_status:
            task.status = 'in_progress'
        else:
            task.status = 'not_started'
        
        db.session.commit()

def handle_activity_creation(payload):
    """Handle Procore activity creation webhook."""
    # This would create a new task based on Procore activity
    pass

def handle_activity_deletion(payload):
    """Handle Procore activity deletion webhook."""
    # This would handle deletion of activities in Procore
    pass