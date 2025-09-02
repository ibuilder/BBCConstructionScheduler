import pytest
from datetime import date, timedelta
import json

from models import Company, User, Project, Phase, Task, Resource, ResourceAssignment, ScheduleSnapshot, TaskDependency
from app import db


class TestCompany:
    """Test Company model."""
    
    def test_create_company(self, app, test_company):
        """Test company creation."""
        assert test_company.name == 'Test Construction Co'
        assert test_company.code == 'TESTCO'
        assert test_company.is_active is True
        
    def test_company_relationships(self, app, test_company, test_users):
        """Test company relationships."""
        assert len(test_company.users) == 4
        assert test_company.users[0].role in ['admin', 'manager', 'scheduler', 'viewer']


class TestUser:
    """Test User model."""
    
    def test_create_user(self, app, test_users):
        """Test user creation."""
        admin = test_users['admin']
        assert admin.username == 'testadmin'
        assert admin.role == 'admin'
        assert admin.is_active is True
        
    def test_password_hashing(self, app, test_users):
        """Test password hashing and verification."""
        user = test_users['admin']
        assert user.check_password('testpass123') is True
        assert user.check_password('wrongpassword') is False
        
    def test_full_name_property(self, app, test_users):
        """Test full name property."""
        user = test_users['admin']
        assert user.full_name == 'Test Admin'
        
    def test_user_authentication(self, app, test_users):
        """Test user authentication methods."""
        user = test_users['admin']
        assert user.is_authenticated is True
        assert user.is_active is True
        assert user.is_anonymous is False


class TestProject:
    """Test Project model."""
    
    def test_create_project(self, app, test_project):
        """Test project creation."""
        assert test_project.name == 'Test Project'
        assert test_project.project_number == 'TEST-PROJECT-001'
        assert test_project.status == 'active'
        assert test_project.budget == 1000000.00
        
    def test_project_dates(self, app, test_project):
        """Test project date validation."""
        assert test_project.start_date <= test_project.end_date
        assert test_project.start_date == date.today()
        
    def test_project_relationships(self, app, test_project, test_users):
        """Test project relationships."""
        assert test_project.project_manager.username == 'testmanager'
        assert test_project.company.name == 'Test Construction Co'


class TestPhase:
    """Test Phase model."""
    
    def test_create_phase(self, app, test_phase):
        """Test phase creation."""
        assert test_phase.name == 'Test Phase'
        assert test_phase.order_index == 1
        assert test_phase.start_location == 0.0
        assert test_phase.end_location == 100.0
        
    def test_phase_dates(self, app, test_phase):
        """Test phase date validation."""
        assert test_phase.start_date <= test_phase.end_date
        
    def test_phase_project_relationship(self, app, test_phase, test_project):
        """Test phase belongs to project."""
        assert test_phase.project.name == test_project.name


class TestTask:
    """Test Task model."""
    
    def test_create_task(self, app, test_task):
        """Test task creation."""
        assert test_task.name == 'Test Task'
        assert test_task.task_code == 'TSK-TEST-001'
        assert test_task.duration == 5
        assert test_task.progress == 25.0
        assert test_task.status == 'in_progress'
        
    def test_task_pull_planning(self, app, test_task):
        """Test pull planning properties."""
        assert test_task.can_do is True
        assert test_task.will_do is True
        assert test_task.did_do is False
        
    def test_task_constraints(self, app, test_task):
        """Test task constraints functionality."""
        constraints = ['Weather dependent', 'Material delivery required']
        test_task.set_constraints_list(constraints)
        db.session.commit()
        
        retrieved_constraints = test_task.get_constraints_list()
        assert retrieved_constraints == constraints
        
    def test_task_cost_tracking(self, app, test_task):
        """Test task cost tracking."""
        assert test_task.budgeted_cost == 10000.00
        assert test_task.actual_cost == 2500.00
        assert test_task.actual_cost < test_task.budgeted_cost
        
    def test_task_relationships(self, app, test_task, test_users):
        """Test task relationships."""
        assert test_task.assigned_to.username == 'testscheduler'
        assert test_task.phase.name == 'Test Phase'
        assert test_task.project.name == 'Test Project'


class TestTaskDependency:
    """Test TaskDependency model."""
    
    def test_create_task_dependency(self, app, test_task):
        """Test task dependency creation."""
        # Create second task
        task2 = Task()
        task2.name = 'Dependent Task'
        task2.description = 'Task that depends on the first'
        task2.task_code = 'TSK-002'
        task2.start_date = date.today() + timedelta(days=6)
        task2.end_date = date.today() + timedelta(days=10)
        task2.duration = 5
        task2.project_id = test_task.project_id
        task2.phase_id = test_task.phase_id
        db.session.add(task2)
        db.session.commit()
        
        # Create dependency
        dependency = TaskDependency()
        dependency.predecessor_id = test_task.id
        dependency.successor_id = task2.id
        dependency.dependency_type = 'FS'
        dependency.lag = 1
        db.session.add(dependency)
        db.session.commit()
        
        assert dependency.dependency_type == 'FS'
        assert dependency.lag == 1
        assert dependency.predecessor_id == test_task.id
        assert dependency.successor_id == task2.id


class TestResource:
    """Test Resource model."""
    
    def test_create_resource(self, app, test_resource):
        """Test resource creation."""
        assert test_resource.name == 'Test Crew'
        assert test_resource.resource_type == 'crew'
        assert test_resource.cost_per_unit == 85.00
        assert test_resource.crew_size == 6
        assert test_resource.is_active is True
        
    def test_resource_types(self, app, test_project):
        """Test different resource types."""
        # Equipment resource
        equipment = Resource()
        equipment.name = 'Test Crane'
        equipment.resource_type = 'equipment'
        equipment.category = 'lifting'
        equipment.unit = 'days'
        equipment.cost_per_unit = 800.00
        equipment.project_id = test_project.id
        equipment.model_number = 'TC-100'
        equipment.serial_number = '12345'
        db.session.add(equipment)
        
        # Material resource
        material = Resource()
        material.name = 'Concrete'
        material.resource_type = 'material'
        material.category = 'structural'
        material.unit = 'cubic_yards'
        material.cost_per_unit = 120.00
        material.project_id = test_project.id
        material.supplier = 'Test Concrete Co'
        material.unit_weight = 4000.0
        db.session.add(material)
        db.session.commit()
        
        assert equipment.resource_type == 'equipment'
        assert equipment.model_number == 'TC-100'
        assert material.resource_type == 'material'
        assert material.supplier == 'Test Concrete Co'


class TestResourceAssignment:
    """Test ResourceAssignment model."""
    
    def test_create_resource_assignment(self, app, test_task, test_resource):
        """Test resource assignment creation."""
        assignment = ResourceAssignment()
        assignment.task_id = test_task.id
        assignment.resource_id = test_resource.id
        assignment.quantity = 40.0
        assignment.start_date = test_task.start_date
        assignment.end_date = test_task.end_date
        assignment.cost = 3400.00
        assignment.notes = 'Crew assignment for foundation work'
        db.session.add(assignment)
        db.session.commit()
        
        assert assignment.quantity == 40.0
        assert assignment.cost == 3400.00
        assert assignment.task.name == test_task.name
        assert assignment.resource.name == test_resource.name


class TestScheduleSnapshot:
    """Test ScheduleSnapshot model."""
    
    def test_create_schedule_snapshot(self, app, test_project, test_users):
        """Test schedule snapshot creation."""
        snapshot_data = {
            'project_name': test_project.name,
            'tasks_count': 5,
            'total_budget': float(test_project.budget),
            'created_at': date.today().isoformat()
        }
        
        snapshot = ScheduleSnapshot()
        snapshot.name = 'Test Baseline'
        snapshot.description = 'Initial project baseline'
        snapshot.project_id = test_project.id
        snapshot.created_by_id = test_users['admin'].id
        snapshot.is_baseline = True
        snapshot.snapshot_data = json.dumps(snapshot_data)
        db.session.add(snapshot)
        db.session.commit()
        
        assert snapshot.name == 'Test Baseline'
        assert snapshot.is_baseline is True
        assert snapshot.created_by.username == 'testadmin'
        
        # Test JSON data parsing
        parsed_data = json.loads(snapshot.snapshot_data)
        assert parsed_data['project_name'] == test_project.name
        assert parsed_data['total_budget'] == float(test_project.budget)