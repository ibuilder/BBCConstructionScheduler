"""
Background tasks for external system synchronization (Procore, Asana, etc.).
"""
import requests
import json
from datetime import datetime
import time

from celery_app import celery
from app import db
from models import Project, Task, Resource, Company, User


@celery.task(bind=True, name='tasks.sync.sync_with_procore')
def sync_with_procore(self, project_id, user_id, procore_project_id, procore_company_id, sync_direction='both'):
    """Synchronize project data with Procore."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Initializing Procore sync', 'progress': 10})
        
        project = Project.query.get(project_id)
        user = User.query.get(user_id)
        company = Company.query.get(user.company_id)
        
        if not project or not company or not company.procore_access_token:
            raise Exception('Project not found or Procore not configured')
        
        # Initialize Procore API client
        headers = {
            'Authorization': f'Bearer {company.procore_access_token}',
            'Content-Type': 'application/json'
        }
        
        sync_results = {
            'imported_tasks': 0,
            'exported_tasks': 0,
            'errors': []
        }
        
        # Import from Procore
        if sync_direction in ['from_procore', 'both']:
            self.update_state(state='PROGRESS', meta={'stage': 'Importing from Procore', 'progress': 30})
            
            try:
                import_result = import_from_procore(
                    headers, procore_company_id, procore_project_id, project
                )
                sync_results['imported_tasks'] = import_result['imported_count']
            except Exception as e:
                sync_results['errors'].append(f'Import failed: {str(e)}')
        
        # Export to Procore  
        if sync_direction in ['to_procore', 'both']:
            self.update_state(state='PROGRESS', meta={'stage': 'Exporting to Procore', 'progress': 70})
            
            try:
                export_result = export_to_procore(
                    headers, procore_company_id, procore_project_id, project
                )
                sync_results['exported_tasks'] = export_result['exported_count']
            except Exception as e:
                sync_results['errors'].append(f'Export failed: {str(e)}')
        
        self.update_state(state='PROGRESS', meta={'stage': 'Finalizing sync', 'progress': 95})
        
        # Update project sync status
        project.last_procore_sync = datetime.now()
        project.procore_project_id = procore_project_id
        db.session.commit()
        
        return {
            'status': 'success' if not sync_results['errors'] else 'partial_success',
            'project_id': project_id,
            'imported_tasks': sync_results['imported_tasks'],
            'exported_tasks': sync_results['exported_tasks'],
            'errors': sync_results['errors'],
            'message': f'Procore sync completed. Imported: {sync_results["imported_tasks"]}, Exported: {sync_results["exported_tasks"]}'
        }
        
    except Exception as e:
        raise Exception(f'Procore sync failed: {str(e)}')


@celery.task(bind=True, name='tasks.sync.sync_with_asana')
def sync_with_asana(self, project_id, user_id, asana_project_id, access_token):
    """Synchronize project data with Asana."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Connecting to Asana', 'progress': 15})
        
        project = Project.query.get(project_id)
        if not project:
            raise Exception('Project not found')
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        # Get Asana tasks
        self.update_state(state='PROGRESS', meta={'stage': 'Fetching Asana tasks', 'progress': 40})
        
        response = requests.get(
            f'https://app.asana.com/api/1.0/tasks',
            headers=headers,
            params={'project': asana_project_id, 'limit': 100}
        )
        
        if response.status_code != 200:
            raise Exception(f'Asana API error: {response.status_code}')
        
        asana_tasks = response.json().get('data', [])
        
        self.update_state(state='PROGRESS', meta={'stage': 'Importing Asana tasks', 'progress': 70})
        
        # Import tasks
        imported_count = 0
        for asana_task in asana_tasks:
            # Check if task already exists
            existing_task = Task.query.filter_by(
                name=asana_task['name'],
                project_id=project_id
            ).first()
            
            if not existing_task:
                task = Task()
                task.name = asana_task['name']
                task.description = asana_task.get('notes', '')
                task.project_id = project_id
                task.status = 'completed' if asana_task['completed'] else 'not_started'
                task.external_id = asana_task['gid']
                task.external_system = 'asana'
                
                if asana_task.get('due_on'):
                    task.end_date = datetime.strptime(asana_task['due_on'], '%Y-%m-%d').date()
                
                db.session.add(task)
                imported_count += 1
        
        db.session.commit()
        
        return {
            'status': 'success',
            'project_id': project_id,
            'imported_tasks': imported_count,
            'message': f'Successfully imported {imported_count} tasks from Asana'
        }
        
    except Exception as e:
        raise Exception(f'Asana sync failed: {str(e)}')


@celery.task(bind=True, name='tasks.sync.sync_with_monday')
def sync_with_monday(self, project_id, user_id, monday_board_id, api_key):
    """Synchronize project data with Monday.com."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Connecting to Monday.com', 'progress': 15})
        
        project = Project.query.get(project_id)
        if not project:
            raise Exception('Project not found')
        
        headers = {
            'Authorization': api_key,
            'Content-Type': 'application/json'
        }
        
        # Monday.com uses GraphQL API
        query = """
        query {
            boards(ids: [%s]) {
                items {
                    id
                    name
                    column_values {
                        id
                        text
                        value
                    }
                }
            }
        }
        """ % monday_board_id
        
        self.update_state(state='PROGRESS', meta={'stage': 'Fetching Monday.com data', 'progress': 40})
        
        response = requests.post(
            'https://api.monday.com/v2',
            headers=headers,
            json={'query': query}
        )
        
        if response.status_code != 200:
            raise Exception(f'Monday.com API error: {response.status_code}')
        
        data = response.json()
        if 'errors' in data:
            raise Exception(f'Monday.com GraphQL error: {data["errors"]}')
        
        items = data['data']['boards'][0]['items'] if data['data']['boards'] else []
        
        self.update_state(state='PROGRESS', meta={'stage': 'Importing Monday.com items', 'progress': 70})
        
        # Import items as tasks
        imported_count = 0
        for item in items:
            # Check if task already exists
            existing_task = Task.query.filter_by(
                name=item['name'],
                project_id=project_id
            ).first()
            
            if not existing_task:
                task = Task()
                task.name = item['name']
                task.project_id = project_id
                task.external_id = item['id']
                task.external_system = 'monday'
                
                # Parse column values for additional data
                for column in item['column_values']:
                    if column['id'] == 'status' and column['text']:
                        task.status = map_monday_status(column['text'])
                    elif column['id'] == 'date' and column['text']:
                        try:
                            task.end_date = datetime.strptime(column['text'], '%Y-%m-%d').date()
                        except:
                            pass
                
                db.session.add(task)
                imported_count += 1
        
        db.session.commit()
        
        return {
            'status': 'success',
            'project_id': project_id,
            'imported_tasks': imported_count,
            'message': f'Successfully imported {imported_count} items from Monday.com'
        }
        
    except Exception as e:
        raise Exception(f'Monday.com sync failed: {str(e)}')


@celery.task(bind=True, name='tasks.sync.batch_sync_projects')
def batch_sync_projects(self, company_id, user_id, sync_configs):
    """Batch synchronize multiple projects with external systems."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Starting batch sync', 'progress': 5})
        
        results = []
        total_configs = len(sync_configs)
        
        for i, config in enumerate(sync_configs):
            progress = 10 + (i / total_configs * 80)
            self.update_state(state='PROGRESS', meta={
                'stage': f'Syncing project {i+1}/{total_configs}',
                'progress': progress
            })
            
            try:
                if config['system'] == 'procore':
                    result = sync_with_procore.delay(
                        config['project_id'],
                        user_id,
                        config['external_project_id'],
                        config['external_company_id'],
                        config.get('direction', 'both')
                    ).get(timeout=300)  # 5 minute timeout per project
                    
                elif config['system'] == 'asana':
                    result = sync_with_asana.delay(
                        config['project_id'],
                        user_id,
                        config['external_project_id'],
                        config['access_token']
                    ).get(timeout=300)
                    
                elif config['system'] == 'monday':
                    result = sync_with_monday.delay(
                        config['project_id'],
                        user_id,
                        config['external_project_id'],
                        config['api_key']
                    ).get(timeout=300)
                
                results.append({
                    'project_id': config['project_id'],
                    'system': config['system'],
                    'status': 'success',
                    'result': result
                })
                
            except Exception as e:
                results.append({
                    'project_id': config['project_id'],
                    'system': config['system'],
                    'status': 'failed',
                    'error': str(e)
                })
            
            # Small delay between projects
            time.sleep(1)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Batch sync complete', 'progress': 100})
        
        successful_syncs = len([r for r in results if r['status'] == 'success'])
        
        return {
            'status': 'success',
            'total_projects': total_configs,
            'successful_syncs': successful_syncs,
            'failed_syncs': total_configs - successful_syncs,
            'results': results,
            'message': f'Batch sync completed. {successful_syncs}/{total_configs} projects synced successfully'
        }
        
    except Exception as e:
        raise Exception(f'Batch sync failed: {str(e)}')


# Helper functions
def import_from_procore(headers, company_id, project_id, local_project):
    """Import tasks from Procore project."""
    # Get Procore tasks
    response = requests.get(
        f'https://app.procore.com/vapid/projects/{project_id}/tasks',
        headers=headers,
        params={'company_id': company_id}
    )
    
    if response.status_code != 200:
        raise Exception(f'Procore API error: {response.status_code}')
    
    procore_tasks = response.json()
    imported_count = 0
    
    for procore_task in procore_tasks:
        # Check if task already exists
        existing_task = Task.query.filter_by(
            name=procore_task['name'],
            project_id=local_project.id
        ).first()
        
        if not existing_task:
            task = Task()
            task.name = procore_task['name']
            task.description = procore_task.get('description', '')
            task.project_id = local_project.id
            task.external_id = procore_task['id']
            task.external_system = 'procore'
            
            # Map Procore status to local status
            task.status = map_procore_status(procore_task.get('status', 'not_started'))
            
            if procore_task.get('due_date'):
                task.end_date = datetime.strptime(procore_task['due_date'], '%Y-%m-%d').date()
            
            if procore_task.get('start_date'):
                task.start_date = datetime.strptime(procore_task['start_date'], '%Y-%m-%d').date()
            
            db.session.add(task)
            imported_count += 1
    
    db.session.commit()
    return {'imported_count': imported_count}


def export_to_procore(headers, company_id, project_id, local_project):
    """Export tasks to Procore project."""
    tasks = Task.query.filter_by(project_id=local_project.id).all()
    exported_count = 0
    
    for task in tasks:
        # Skip if already synced
        if task.external_system == 'procore':
            continue
        
        task_data = {
            'name': task.name,
            'description': task.description or '',
            'status': map_local_to_procore_status(task.status),
            'due_date': task.end_date.isoformat() if task.end_date else None,
            'start_date': task.start_date.isoformat() if task.start_date else None
        }
        
        response = requests.post(
            f'https://app.procore.com/vapid/projects/{project_id}/tasks',
            headers=headers,
            params={'company_id': company_id},
            json=task_data
        )
        
        if response.status_code in [200, 201]:
            # Update task with Procore ID
            procore_task = response.json()
            task.external_id = procore_task['id']
            task.external_system = 'procore'
            exported_count += 1
        else:
            # Log error but continue
            continue
    
    db.session.commit()
    return {'exported_count': exported_count}


def map_procore_status(procore_status):
    """Map Procore task status to local status."""
    status_map = {
        'not_started': 'not_started',
        'in_progress': 'in_progress',
        'completed': 'completed',
        'on_hold': 'paused'
    }
    return status_map.get(procore_status.lower(), 'not_started')


def map_local_to_procore_status(local_status):
    """Map local task status to Procore status."""
    status_map = {
        'not_started': 'not_started',
        'in_progress': 'in_progress',
        'completed': 'completed',
        'paused': 'on_hold'
    }
    return status_map.get(local_status, 'not_started')


def map_monday_status(monday_status):
    """Map Monday.com status to local status."""
    status_map = {
        'done': 'completed',
        'working on it': 'in_progress',
        'stuck': 'paused',
        'not started': 'not_started'
    }
    return status_map.get(monday_status.lower(), 'not_started')