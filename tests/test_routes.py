import pytest
import json
from datetime import date, timedelta

from conftest import login_user


class TestBasicRoutes:
    """Test basic application routes."""
    
    def test_index_page(self, client):
        """Test index page loads correctly."""
        response = client.get('/')
        assert response.status_code == 200
        
    def test_index_redirects_when_logged_in(self, client, test_users):
        """Test index redirects to dashboard when user is logged in."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/', follow_redirects=True)
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'Projects' in response.data


class TestDashboardRoutes:
    """Test dashboard functionality."""
    
    def test_dashboard_access_logged_in(self, client, test_users):
        """Test dashboard access for logged in user."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Dashboard' in response.data
        
    def test_dashboard_metrics(self, client, test_users, test_project):
        """Test dashboard shows project metrics."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/dashboard')
        assert response.status_code == 200
        
        # Should show project information
        assert b'Test Project' in response.data


class TestProjectRoutes:
    """Test project-related routes."""
    
    def test_projects_list(self, client, test_users, test_project):
        """Test projects list page."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/projects')
        assert response.status_code == 200
        assert b'Test Project' in response.data
        
    def test_project_detail(self, client, test_users, test_project):
        """Test project detail page."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}')
        assert response.status_code == 200
        assert b'Test Project' in response.data
        assert b'TEST-001' in response.data
        
    def test_project_detail_company_isolation(self, client, test_users, test_project, app):
        """Test users can only access their company's projects."""
        from models import Company, User, Project
        from app import db
        
        # Create another company and project
        other_company = Company(name='Other Co', code='OTHER', is_active=True)
        db.session.add(other_company)
        db.session.commit()
        
        other_project = Project(
            name='Other Project',
            project_number='OTHER-001',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=30),
            company_id=other_company.id
        )
        db.session.add(other_project)
        db.session.commit()
        
        # Try to access other company's project
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{other_project.id}')
        assert response.status_code == 404
        
    def test_create_project_get(self, client, test_users):
        """Test project creation form loads."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/projects/new')
        assert response.status_code == 200
        assert b'Create Project' in response.data or b'New Project' in response.data
        
    def test_create_project_post(self, client, test_users, test_company):
        """Test project creation via POST."""
        login_user(client, 'testadmin', 'testpass123')
        
        project_data = {
            'name': 'New Test Project',
            'description': 'A new project for testing',
            'project_number': 'TEST-NEW-001',
            'start_date': date.today().isoformat(),
            'end_date': (date.today() + timedelta(days=90)).isoformat(),
            'budget': 500000.00,
            'status': 'planning',
            'location': 'Test Location',
            'client_name': 'Test Client',
            'project_manager_id': 0  # No manager selected
        }
        
        response = client.post('/projects/new', data=project_data, follow_redirects=True)
        assert response.status_code == 200
        assert b'New Test Project' in response.data


class TestTaskRoutes:
    """Test task-related routes."""
    
    def test_tasks_list(self, client, test_users, test_project, test_task):
        """Test tasks list page."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/tasks')
        assert response.status_code == 200
        assert b'Test Task' in response.data
        
    def test_create_task_get(self, client, test_users, test_project):
        """Test task creation form loads."""
        login_user(client, 'testscheduler', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/tasks/new')
        assert response.status_code == 200
        assert b'Create Task' in response.data or b'New Task' in response.data
        
    def test_create_task_post(self, client, test_users, test_project, test_phase):
        """Test task creation via POST."""
        login_user(client, 'testscheduler', 'testpass123')
        
        task_data = {
            'name': 'New Test Task',
            'description': 'A new task for testing',
            'task_code': 'TSK-NEW-001',
            'start_date': date.today().isoformat(),
            'end_date': (date.today() + timedelta(days=7)).isoformat(),
            'duration': 7,
            'progress': 0.0,
            'priority': 'medium',
            'status': 'not_started',
            'phase_id': test_phase.id,
            'assigned_to_id': 0,
            'can_do': True,
            'will_do': False,
            'did_do': False,
            'start_location': 0.0,
            'end_location': 50.0,
            'production_rate': 1.0,
            'budgeted_cost': 5000.00,
            'actual_cost': 0.00
        }
        
        response = client.post(f'/projects/{test_project.id}/tasks/new', 
                             data=task_data, follow_redirects=True)
        assert response.status_code == 200
        
    def test_edit_task_get(self, client, test_users, test_task):
        """Test task edit form loads."""
        login_user(client, 'testscheduler', 'testpass123')
        response = client.get(f'/tasks/{test_task.id}/edit')
        assert response.status_code == 200
        assert b'Edit Task' in response.data or b'Test Task' in response.data
        
    def test_edit_task_post(self, client, test_users, test_task):
        """Test task editing via POST."""
        login_user(client, 'testscheduler', 'testpass123')
        
        updated_data = {
            'name': 'Updated Test Task',
            'description': test_task.description,
            'task_code': test_task.task_code,
            'start_date': test_task.start_date.isoformat(),
            'end_date': test_task.end_date.isoformat(),
            'duration': test_task.duration,
            'progress': 50.0,  # Updated progress
            'priority': 'high',  # Updated priority
            'status': 'in_progress',
            'phase_id': test_task.phase_id,
            'assigned_to_id': test_task.assigned_to_id,
            'can_do': True,
            'will_do': True,
            'did_do': False,
            'start_location': test_task.start_location,
            'end_location': test_task.end_location,
            'production_rate': test_task.production_rate,
            'budgeted_cost': test_task.budgeted_cost,
            'actual_cost': test_task.actual_cost
        }
        
        response = client.post(f'/tasks/{test_task.id}/edit', 
                             data=updated_data, follow_redirects=True)
        assert response.status_code == 200


class TestResourceRoutes:
    """Test resource-related routes."""
    
    def test_resources_list(self, client, test_users, test_project, test_resource):
        """Test resources list page."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/resources')
        assert response.status_code == 200
        assert b'Test Crew' in response.data
        
    def test_create_resource_get(self, client, test_users, test_project):
        """Test resource creation form loads."""
        login_user(client, 'testmanager', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/resources/new')
        assert response.status_code == 200
        assert b'Create Resource' in response.data or b'New Resource' in response.data
        
    def test_create_resource_post(self, client, test_users, test_project):
        """Test resource creation via POST."""
        login_user(client, 'testmanager', 'testpass123')
        
        resource_data = {
            'name': 'New Test Equipment',
            'resource_type': 'equipment',
            'category': 'lifting',
            'unit': 'days',
            'cost_per_unit': 800.00,
            'availability': 1,
            'description': 'Test equipment for lifting',
            'model_number': 'TEST-100',
            'serial_number': 'SN-12345'
        }
        
        response = client.post(f'/projects/{test_project.id}/resources/new', 
                             data=resource_data, follow_redirects=True)
        assert response.status_code == 200


class TestSchedulingRoutes:
    """Test scheduling-related routes."""
    
    def test_gantt_chart_access(self, client, test_users, test_project, test_task):
        """Test Gantt chart page loads."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/gantt')
        assert response.status_code == 200
        assert b'Gantt' in response.data or b'Timeline' in response.data
        
    def test_linear_schedule_access(self, client, test_users, test_project, test_task):
        """Test linear schedule page loads."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/linear')
        assert response.status_code == 200
        assert b'Linear' in response.data
        
    def test_pull_planning_access(self, client, test_users, test_project, test_task):
        """Test pull planning page loads."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/pull-planning')
        assert response.status_code == 200
        assert b'Pull Planning' in response.data


class TestSnapshotRoutes:
    """Test schedule snapshot routes."""
    
    def test_snapshots_list(self, client, test_users, test_project):
        """Test snapshots list page."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get(f'/projects/{test_project.id}/snapshots')
        assert response.status_code == 200
        assert b'Snapshots' in response.data or b'Baseline' in response.data
        
    def test_create_snapshot_post(self, client, test_users, test_project):
        """Test snapshot creation via POST."""
        login_user(client, 'testscheduler', 'testpass123')
        
        snapshot_data = {
            'name': 'Test Snapshot',
            'description': 'A test schedule snapshot',
            'is_baseline': False
        }
        
        response = client.post(f'/projects/{test_project.id}/snapshots/create', 
                             data=snapshot_data, follow_redirects=True)
        assert response.status_code == 200


class TestAPIRoutes:
    """Test API endpoints."""
    
    def test_update_task_status_api(self, client, test_users, test_task):
        """Test task status update API."""
        login_user(client, 'testscheduler', 'testpass123')
        
        update_data = {
            'status': 'completed',
            'progress': 100.0
        }
        
        response = client.post(f'/api/tasks/{test_task.id}/update-status',
                             data=json.dumps(update_data),
                             content_type='application/json')
        
        assert response.status_code == 200
        response_data = json.loads(response.data)
        assert response_data['success'] is True
        
    def test_update_pull_planning_api(self, client, test_users, test_task):
        """Test pull planning update API."""
        login_user(client, 'testscheduler', 'testpass123')
        
        update_data = {
            'can_do': True,
            'will_do': True,
            'did_do': True,
            'constraints': 'All constraints resolved'
        }
        
        response = client.post(f'/api/pull-planning/{test_task.id}/update',
                             data=json.dumps(update_data),
                             content_type='application/json')
        
        assert response.status_code == 200
        response_data = json.loads(response.data)
        assert response_data['success'] is True
        
    def test_api_authorization(self, client, test_users, test_task):
        """Test API endpoints require proper authorization."""
        # Test without login
        update_data = {'status': 'completed'}
        response = client.post(f'/api/tasks/{test_task.id}/update-status',
                             data=json.dumps(update_data),
                             content_type='application/json')
        
        assert response.status_code == 302  # Redirect to login
        
        # Test with viewer role (should be denied)
        login_user(client, 'testviewer', 'testpass123')
        response = client.post(f'/api/tasks/{test_task.id}/update-status',
                             data=json.dumps(update_data),
                             content_type='application/json')
        
        assert response.status_code == 403  # Forbidden