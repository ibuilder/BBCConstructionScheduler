import pytest
import tempfile
import os
from datetime import date, timedelta

from app import app as flask_app, db
from models import Company, User, Project, Phase, Task, Resource


@pytest.fixture
def app():
    """Return the Flask app for testing."""
    flask_app.config['TESTING'] = True
    flask_app.config['WTF_CSRF_ENABLED'] = False
    return flask_app


@pytest.fixture
def client(app):
    """Create a test client for the app."""
    with app.test_client() as client:
        with app.app_context():
            yield client


@pytest.fixture
def test_company(app):
    """Create a test company for testing."""
    # Check if test company already exists
    existing = Company.query.filter_by(code='TESTCO').first()
    if existing:
        return existing
        
    company = Company()
    company.name = 'Test Construction Co'
    company.code = 'TESTCO'
    company.address = '123 Test St'
    company.phone = '555-TEST'
    company.email = 'test@testco.com'
    company.is_active = True
    db.session.add(company)
    
    try:
        db.session.commit()
    except:
        db.session.rollback()
        # Try to find existing again
        existing = Company.query.filter_by(code='TESTCO').first()
        if existing:
            return existing
        raise
        
    return company


@pytest.fixture
def test_users(app, test_company):
    """Create test users with different roles."""
    users = {}
    
    user_configs = [
        ('testadmin', 'admin', 'admin@testco.com'),
        ('testmanager', 'manager', 'manager@testco.com'),
        ('testscheduler', 'scheduler', 'scheduler@testco.com'),
        ('testviewer', 'viewer', 'viewer@testco.com')
    ]
    
    for username, role, email in user_configs:
        # Check if user already exists and ensure it has correct properties
        existing = User.query.filter_by(username=username).first()
        if existing:
            existing.is_active = True
            existing.role = role
            existing.company_id = test_company.id
            users[role] = existing
            continue
            
        user = User()
        user.username = username
        user.email = email
        user.first_name = 'Test'
        user.last_name = role.title()
        user.role = role
        user.company_id = test_company.id
        user.set_password('testpass123')
        # Set is_active after password is set
        user.is_active = True
        db.session.add(user)
        users[role] = user
    
    try:
        db.session.commit()
    except:
        db.session.rollback()
        # Get existing users
        for username, role, email in user_configs:
            existing = User.query.filter_by(username=username).first()
            if existing:
                users[role] = existing
    
    return users


@pytest.fixture
def test_project(app, test_company, test_users):
    """Create a test project."""
    # Check if test project already exists
    existing = Project.query.filter_by(project_number='TEST-PROJECT-001').first()
    if existing:
        return existing
        
    project = Project()
    project.name = 'Test Project'
    project.description = 'A test construction project'
    project.project_number = 'TEST-PROJECT-001'
    project.start_date = date.today()
    project.end_date = date.today() + timedelta(days=180)
    project.budget = 1000000.00
    project.status = 'active'
    project.location = 'Test Location'
    project.client_name = 'Test Client'
    if 'manager' in test_users:
        project.project_manager_id = test_users['manager'].id
    project.company_id = test_company.id
    db.session.add(project)
    
    try:
        db.session.commit()
    except:
        db.session.rollback()
        existing = Project.query.filter_by(project_number='TEST-PROJECT-001').first()
        if existing:
            return existing
        raise
        
    return project


@pytest.fixture
def test_phase(app, test_project):
    """Create a test phase."""
    phase = Phase()
    phase.name = 'Test Phase'
    phase.description = 'A test phase'
    phase.start_date = date.today()
    phase.end_date = date.today() + timedelta(days=30)
    phase.project_id = test_project.id
    phase.order_index = 1
    phase.start_location = 0.0
    phase.end_location = 100.0
    db.session.add(phase)
    db.session.commit()
    return phase


@pytest.fixture
def test_task(app, test_project, test_phase, test_users):
    """Create a test task."""
    task = Task()
    task.name = 'Test Task'
    task.description = 'A test task'
    task.task_code = 'TSK-TEST-001'
    task.start_date = date.today()
    task.end_date = date.today() + timedelta(days=5)
    task.duration = 5
    task.progress = 25.0
    task.priority = 'medium'
    task.status = 'in_progress'
    task.can_do = True
    task.will_do = True
    task.did_do = False
    task.budgeted_cost = 10000.00
    task.actual_cost = 2500.00
    task.project_id = test_project.id
    task.phase_id = test_phase.id
    if 'scheduler' in test_users:
        task.assigned_to_id = test_users['scheduler'].id
    db.session.add(task)
    db.session.commit()
    return task


@pytest.fixture
def test_resource(app, test_project):
    """Create a test resource."""
    resource = Resource()
    resource.name = 'Test Crew'
    resource.resource_type = 'crew'
    resource.category = 'general'
    resource.unit = 'hours'
    resource.cost_per_unit = 85.00
    resource.availability = 8
    resource.description = 'Test construction crew'
    resource.project_id = test_project.id
    resource.crew_size = 6
    resource.hourly_rate = 85.00
    resource.is_active = True
    db.session.add(resource)
    db.session.commit()
    return resource


def login_user(client, username='testadmin', password='testpass123'):
    """Helper function to log in a user."""
    return client.post('/auth/login', data={
        'username': username,
        'password': password
    }, follow_redirects=True)