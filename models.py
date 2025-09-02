from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.dialects.postgresql import JSON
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
    _is_active = db.Column('is_active', db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def deactivate(self):
        self._is_active = False
    
    def activate(self):
        self._is_active = True
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def is_active(self) -> bool:
        """Override UserMixin's is_active property."""
        return bool(self._is_active)
    
    @is_active.setter
    def is_active(self, value):
        """Allow setting is_active for compatibility."""
        self._is_active = value
    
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
    resource_assignments = db.relationship('ResourceAssignment', back_populates='task', lazy=True, cascade='all, delete-orphan')
    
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
    assignments = db.relationship('ResourceAssignment', back_populates='resource', lazy=True, cascade='all, delete-orphan')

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
    
    # Relationships
    task = db.relationship('Task', back_populates='resource_assignments')
    resource = db.relationship('Resource', back_populates='assignments')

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


class BIMModel(db.Model):
    __tablename__ = 'bim_models'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    file_path = db.Column(db.String(500), nullable=False)
    filename = db.Column(db.String(255), nullable=False)  # Original filename
    file_type = db.Column(db.String(10), nullable=False)  # gltf, fbx, obj, etc.
    file_size = db.Column(db.BigInteger)  # File size in bytes
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # For compatibility
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Processing status and results
    processing_status = db.Column(db.String(50), default='uploaded')  # uploaded, processing, completed, failed
    processing_result = db.Column(JSON)  # Processing results and metadata
    
    # 3D Transform properties (stored as JSON arrays [x, y, z])
    position = db.Column(JSON, default=[0, 0, 0])
    rotation = db.Column(JSON, default=[0, 0, 0])
    scale = db.Column(JSON, default=[1, 1, 1])
    
    # BIM Metadata  
    file_metadata = db.Column(JSON)  # General file metadata
    bim_metadata = db.Column(JSON)  # Additional model metadata (materials, textures, etc.)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_bim_models')
    uploader = db.relationship('User', foreign_keys=[uploaded_by_id], backref='uploaded_bim_models')
    annotations = db.relationship('BIMAnnotation', backref='model', lazy=True, cascade='all, delete-orphan')


class BIMAnnotation(db.Model):
    __tablename__ = 'bim_annotations'
    
    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey('bim_models.id'), nullable=False)
    position = db.Column(JSON, nullable=False)  # 3D position [x, y, z]
    text = db.Column(db.Text, nullable=False)
    annotation_type = db.Column(db.String(20), default='info')  # info, warning, error, success, task
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=True)  # Link to project task
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Visual properties
    color = db.Column(db.String(7))  # Hex color code
    icon = db.Column(db.String(50))  # Icon identifier
    is_visible = db.Column(db.Boolean, default=True)
    
    # Relationships
    creator = db.relationship('User', backref='created_annotations')
    task = db.relationship('Task', backref='bim_annotations')


class APIKey(db.Model):
    __tablename__ = 'api_keys'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    secret = db.Column(db.String(128), nullable=False)  # For webhook signatures
    name = db.Column(db.String(200), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    permissions = db.Column(JSON)  # List of permissions
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)
    
    # Usage tracking
    request_count = db.Column(db.Integer, default=0)
    last_ip = db.Column(db.String(45))  # IPv6 compatible
    
    # Relationships
    user = db.relationship('User', backref='api_keys')
    usage_logs = db.relationship('APIUsage', backref='api_key', lazy=True, cascade='all, delete-orphan')


class APIWebhook(db.Model):
    __tablename__ = 'api_webhooks'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    secret = db.Column(db.String(64), nullable=False)  # For signature verification
    events = db.Column(JSON, nullable=False)  # List of events to listen for
    is_active = db.Column(db.Boolean, default=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Delivery tracking
    last_delivery = db.Column(db.DateTime)
    delivery_count = db.Column(db.Integer, default=0)
    failed_deliveries = db.Column(db.Integer, default=0)
    
    # Relationships
    creator = db.relationship('User', backref='created_webhooks')
    delivery_logs = db.relationship('WebhookDelivery', backref='webhook', lazy=True)


class WebhookDelivery(db.Model):
    __tablename__ = 'webhook_deliveries'
    
    id = db.Column(db.Integer, primary_key=True)
    webhook_id = db.Column(db.Integer, db.ForeignKey('api_webhooks.id'), nullable=False)
    event_type = db.Column(db.String(100), nullable=False)
    payload = db.Column(JSON, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # success, failed, pending
    response_code = db.Column(db.Integer)
    response_body = db.Column(db.Text)
    delivered_at = db.Column(db.DateTime, default=datetime.utcnow)
    retry_count = db.Column(db.Integer, default=0)
    next_retry = db.Column(db.DateTime)


class APIUsage(db.Model):
    __tablename__ = 'api_usage'
    
    id = db.Column(db.Integer, primary_key=True)
    api_key_id = db.Column(db.Integer, db.ForeignKey('api_keys.id'), nullable=False)
    endpoint = db.Column(db.String(200), nullable=False)
    method = db.Column(db.String(10), nullable=False)  # GET, POST, PUT, DELETE
    status_code = db.Column(db.Integer, nullable=False)
    response_time = db.Column(db.Float)  # Response time in seconds
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Request details
    request_size = db.Column(db.Integer)  # Request body size in bytes
    response_size = db.Column(db.Integer)  # Response body size in bytes
