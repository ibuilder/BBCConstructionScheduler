from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
import json

class Company(db.Model):
    __tablename__ = 'companies'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(10), unique=True, nullable=False)
    address = db.Column(db.Text)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    users = db.relationship('User', backref='company', lazy=True)
    projects = db.relationship('Project', backref='company', lazy=True)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    role = db.Column(db.String(20), default='viewer')  # admin, manager, scheduler, viewer
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def deactivate(self):
        self.is_active = False
    
    def activate(self):
        self.is_active = True
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def full_name(self):
        return f"{self.first_name or ''} {self.last_name or ''}".strip()

class Project(db.Model):
    __tablename__ = 'projects'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    project_number = db.Column(db.String(50))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    budget = db.Column(db.Numeric(15, 2), default=0.00)
    status = db.Column(db.String(20), default='planning')  # planning, active, on_hold, completed, cancelled
    location = db.Column(db.String(200))
    client_name = db.Column(db.String(200))
    project_manager_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project_manager = db.relationship('User', backref='managed_projects')
    phases = db.relationship('Phase', backref='project', lazy=True, cascade='all, delete-orphan')
    tasks = db.relationship('Task', backref='project', lazy=True, cascade='all, delete-orphan')
    resources = db.relationship('Resource', backref='project', lazy=True, cascade='all, delete-orphan')
    snapshots = db.relationship('ScheduleSnapshot', backref='project', lazy=True, cascade='all, delete-orphan')

class Phase(db.Model):
    __tablename__ = 'phases'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    order_index = db.Column(db.Integer, default=0)
    
    # Linear scheduling properties
    start_location = db.Column(db.Float, default=0.0)
    end_location = db.Column(db.Float, default=0.0)
    
    # Relationships
    tasks = db.relationship('Task', backref='phase', lazy=True)

class Task(db.Model):
    __tablename__ = 'tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    task_code = db.Column(db.String(50))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    duration = db.Column(db.Integer, nullable=False)  # in days
    progress = db.Column(db.Float, default=0.0)  # percentage 0-100
    priority = db.Column(db.String(20), default='medium')  # low, medium, high, critical
    status = db.Column(db.String(20), default='not_started')  # not_started, in_progress, completed, on_hold
    
    # Pull planning properties
    can_do = db.Column(db.Boolean, default=True)
    will_do = db.Column(db.Boolean, default=True)
    did_do = db.Column(db.Boolean, default=False)
    constraints = db.Column(db.Text)  # JSON string of constraints
    
    # Linear scheduling properties
    start_location = db.Column(db.Float, default=0.0)
    end_location = db.Column(db.Float, default=0.0)
    production_rate = db.Column(db.Float, default=1.0)  # units per day
    
    # Cost properties
    budgeted_cost = db.Column(db.Numeric(12, 2), default=0.00)
    actual_cost = db.Column(db.Numeric(12, 2), default=0.00)
    
    # Foreign keys
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    phase_id = db.Column(db.Integer, db.ForeignKey('phases.id'))
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relationships
    assigned_to = db.relationship('User', backref='assigned_tasks')
    predecessors = db.relationship('TaskDependency', foreign_keys='TaskDependency.successor_id', backref='successor_task')
    successors = db.relationship('TaskDependency', foreign_keys='TaskDependency.predecessor_id', backref='predecessor_task')
    resource_assignments = db.relationship('ResourceAssignment', backref='task', lazy=True, cascade='all, delete-orphan')
    
    def get_constraints_list(self):
        if self.constraints:
            try:
                return json.loads(self.constraints)
            except json.JSONDecodeError:
                return []
        return []
    
    def set_constraints_list(self, constraints_list):
        self.constraints = json.dumps(constraints_list) if constraints_list else None

class TaskDependency(db.Model):
    __tablename__ = 'task_dependencies'
    
    id = db.Column(db.Integer, primary_key=True)
    predecessor_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    successor_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    dependency_type = db.Column(db.String(2), default='FS')  # FS, SS, FF, SF
    lag = db.Column(db.Integer, default=0)  # in days

class Resource(db.Model):
    __tablename__ = 'resources'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    resource_type = db.Column(db.String(20), nullable=False)  # crew, material, equipment
    category = db.Column(db.String(50))  # e.g., concrete_crew, rebar, crane
    unit = db.Column(db.String(20), default='each')  # hours, days, each, cubic_yards, tons, etc.
    cost_per_unit = db.Column(db.Numeric(10, 2), default=0.00)
    availability = db.Column(db.Integer, default=1)  # available quantity
    description = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    
    # Crew specific properties
    crew_size = db.Column(db.Integer)  # number of workers
    hourly_rate = db.Column(db.Numeric(8, 2))
    
    # Equipment specific properties
    model_number = db.Column(db.String(100))
    serial_number = db.Column(db.String(100))
    
    # Material specific properties
    supplier = db.Column(db.String(200))
    unit_weight = db.Column(db.Float)
    
    # Relationships
    assignments = db.relationship('ResourceAssignment', backref='resource', lazy=True, cascade='all, delete-orphan')

class ResourceAssignment(db.Model):
    __tablename__ = 'resource_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=1.0)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    cost = db.Column(db.Numeric(12, 2), default=0.00)
    notes = db.Column(db.Text)

class ScheduleSnapshot(db.Model):
    __tablename__ = 'schedule_snapshots'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_baseline = db.Column(db.Boolean, default=False)
    snapshot_data = db.Column(db.Text)  # JSON data of tasks, resources, etc.
    
    # Relationships
    created_by = db.relationship('User', backref='created_snapshots')


class UserInvitation(db.Model):
    __tablename__ = 'user_invitations'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    token = db.Column(db.String(100), unique=True, nullable=False)
    invited_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)
    used_at = db.Column(db.DateTime)
    
    # Relationships
    invited_by = db.relationship('User', backref='sent_invitations')
    company = db.relationship('Company', backref='invitations')


class UserActivity(db.Model):
    __tablename__ = 'user_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)  # login, logout, password_change, etc.
    ip_address = db.Column(db.String(45))  # IPv6 compatible
    user_agent = db.Column(db.String(500))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.Text)  # Additional activity details
    
    # Relationships
    user = db.relationship('User', backref='activities')
