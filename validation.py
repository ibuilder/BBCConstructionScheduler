"""
Enhanced form validation with security measures.
"""

from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, PasswordField, SelectField, DateField, FloatField, IntegerField, BooleanField
from wtforms.validators import DataRequired, Length, Email, ValidationError, Regexp, NumberRange
from wtforms.widgets import TextArea
from security import validate_input, VALIDATION_RULES, sanitize_html_input
from models import User, Company, Project


class SecureTextAreaWidget(TextArea):
    """Custom text area widget that sanitizes input."""
    
    def __call__(self, field, **kwargs):
        if field.data:
            field.data = sanitize_html_input(field.data)
        return super().__call__(field, **kwargs)


class SecureTextAreaField(TextAreaField):
    """Text area field with automatic HTML sanitization."""
    widget = SecureTextAreaWidget()  # type: ignore


class PasswordComplexityValidator:
    """Validate password complexity requirements."""
    
    def __init__(self, min_length=8, require_uppercase=True, require_lowercase=True, 
                 require_digit=True, require_special=False):
        self.min_length = min_length
        self.require_uppercase = require_uppercase
        self.require_lowercase = require_lowercase
        self.require_digit = require_digit
        self.require_special = require_special
    
    def __call__(self, form, field):
        password = field.data
        errors = []
        
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters long")
        
        if self.require_uppercase and not any(c.isupper() for c in password):
            errors.append("Password must contain at least one uppercase letter")
        
        if self.require_lowercase and not any(c.islower() for c in password):
            errors.append("Password must contain at least one lowercase letter")
        
        if self.require_digit and not any(c.isdigit() for c in password):
            errors.append("Password must contain at least one digit")
        
        if self.require_special and not any(c in "!@#$%^&*()_+-=" for c in password):
            errors.append("Password must contain at least one special character")
        
        if errors:
            raise ValidationError('. '.join(errors))


class UniqueUsernameValidator:
    """Validate that username is unique."""
    
    def __init__(self, exclude_user_id=None):
        self.exclude_user_id = exclude_user_id
    
    def __call__(self, form, field):
        query = User.query.filter_by(username=field.data)
        if self.exclude_user_id:
            query = query.filter(User.id != self.exclude_user_id)
        
        if query.first():
            raise ValidationError('Username already exists')


class UniqueEmailValidator:
    """Validate that email is unique."""
    
    def __init__(self, exclude_user_id=None):
        self.exclude_user_id = exclude_user_id
    
    def __call__(self, form, field):
        query = User.query.filter_by(email=field.data)
        if self.exclude_user_id:
            query = query.filter(User.id != self.exclude_user_id)
        
        if query.first():
            raise ValidationError('Email already exists')


class UniqueProjectNumberValidator:
    """Validate that project number is unique within company."""
    
    def __init__(self, company_id=None, exclude_project_id=None):
        self.company_id = company_id
        self.exclude_project_id = exclude_project_id
    
    def __call__(self, form, field):
        from flask_login import current_user
        
        company_id = self.company_id or (current_user.company_id if current_user.is_authenticated else None)
        if not company_id:
            return
        
        query = Project.query.filter_by(project_number=field.data, company_id=company_id)
        if self.exclude_project_id:
            query = query.filter(Project.id != self.exclude_project_id)
        
        if query.first():
            raise ValidationError('Project number already exists in your company')


# Enhanced Forms with Security Validation

class SecureLoginForm(FlaskForm):
    """Secure login form with rate limiting consideration."""
    username = StringField('Username', validators=[
        DataRequired(),
        Length(min=3, max=50),
        Regexp(r'^[a-zA-Z0-9_.-]+$', message='Username contains invalid characters')
    ])
    password = PasswordField('Password', validators=[DataRequired()])


class SecureUserRegistrationForm(FlaskForm):
    """Secure user registration form."""
    username = StringField('Username', validators=[
        DataRequired(),
        Length(min=3, max=50),
        Regexp(r'^[a-zA-Z0-9_.-]+$', message='Username can only contain letters, numbers, dots, hyphens, and underscores'),
        UniqueUsernameValidator()
    ])
    email = StringField('Email', validators=[
        DataRequired(),
        Email(),
        Length(max=120),
        UniqueEmailValidator()
    ])
    first_name = StringField('First Name', validators=[
        Length(max=50),
        Regexp(r'^[a-zA-Z\s]*$', message='First name can only contain letters and spaces')
    ])
    last_name = StringField('Last Name', validators=[
        Length(max=50),
        Regexp(r'^[a-zA-Z\s]*$', message='Last name can only contain letters and spaces')
    ])
    password = PasswordField('Password', validators=[
        DataRequired(),
        PasswordComplexityValidator()
    ])
    password_confirm = PasswordField('Confirm Password', validators=[
        DataRequired()
    ])
    role = SelectField('Role', choices=[
        ('viewer', 'Viewer'),
        ('scheduler', 'Scheduler'),
        ('manager', 'Manager'),
        ('admin', 'Admin')
    ], default='viewer')
    
    def validate_password_confirm(self, field):
        if field.data != self.password.data:
            raise ValidationError('Passwords must match')


class SecureProjectForm(FlaskForm):
    """Secure project creation/editing form."""
    name = StringField('Project Name', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    description = SecureTextAreaField('Description', validators=[
        Length(max=2000)
    ])
    project_number = StringField('Project Number', validators=[
        DataRequired(),
        Length(min=3, max=50),
        Regexp(r'^[A-Z0-9-]+$', message='Project number can only contain uppercase letters, numbers, and hyphens'),
        UniqueProjectNumberValidator()
    ])
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    budget = FloatField('Budget', validators=[
        NumberRange(min=0, max=999999999, message='Budget must be a positive number')
    ])
    status = SelectField('Status', choices=[
        ('planning', 'Planning'),
        ('active', 'Active'),
        ('on_hold', 'On Hold'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], default='planning')
    location = StringField('Location', validators=[Length(max=200)])
    client_name = StringField('Client Name', validators=[Length(max=200)])
    project_manager_id = SelectField('Project Manager', coerce=int, validators=[])
    
    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date must be after start date')


class SecureTaskForm(FlaskForm):
    """Secure task creation/editing form."""
    name = StringField('Task Name', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    description = SecureTextAreaField('Description', validators=[
        Length(max=2000)
    ])
    task_code = StringField('Task Code', validators=[
        DataRequired(),
        Length(min=3, max=50),
        Regexp(r'^[A-Z0-9-]+$', message='Task code can only contain uppercase letters, numbers, and hyphens')
    ])
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    duration = IntegerField('Duration (days)', validators=[
        DataRequired(),
        NumberRange(min=1, max=365, message='Duration must be between 1 and 365 days')
    ])
    progress = FloatField('Progress (%)', validators=[
        NumberRange(min=0, max=100, message='Progress must be between 0 and 100')
    ], default=0.0)
    priority = SelectField('Priority', choices=[
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical')
    ], default='medium')
    status = SelectField('Status', choices=[
        ('not_started', 'Not Started'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('on_hold', 'On Hold'),
        ('cancelled', 'Cancelled')
    ], default='not_started')
    phase_id = SelectField('Phase', coerce=int, validators=[])
    assigned_to_id = SelectField('Assigned To', coerce=int, validators=[])
    can_do = BooleanField('Can Do')
    will_do = BooleanField('Will Do')
    did_do = BooleanField('Did Do')
    start_location = FloatField('Start Location', validators=[
        NumberRange(min=0, max=999999, message='Start location must be a positive number')
    ], default=0.0)
    end_location = FloatField('End Location', validators=[
        NumberRange(min=0, max=999999, message='End location must be a positive number')
    ], default=100.0)
    production_rate = FloatField('Production Rate', validators=[
        NumberRange(min=0.1, max=1000, message='Production rate must be between 0.1 and 1000')
    ], default=1.0)
    budgeted_cost = FloatField('Budgeted Cost', validators=[
        NumberRange(min=0, max=999999999, message='Budgeted cost must be a positive number')
    ], default=0.0)
    actual_cost = FloatField('Actual Cost', validators=[
        NumberRange(min=0, max=999999999, message='Actual cost must be a positive number')
    ], default=0.0)
    
    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date must be after start date')
    
    def validate_end_location(self, field):
        if field.data and self.start_location.data and field.data < self.start_location.data:
            raise ValidationError('End location must be greater than start location')


class SecureResourceForm(FlaskForm):
    """Secure resource creation/editing form."""
    name = StringField('Resource Name', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    resource_type = SelectField('Resource Type', choices=[
        ('crew', 'Crew'),
        ('equipment', 'Equipment'),
        ('material', 'Material')
    ], validators=[DataRequired()])
    category = StringField('Category', validators=[
        Length(max=100),
        Regexp(r'^[a-zA-Z0-9\s_-]*$', message='Category contains invalid characters')
    ])
    unit = StringField('Unit', validators=[
        DataRequired(),
        Length(max=50)
    ])
    cost_per_unit = FloatField('Cost per Unit', validators=[
        DataRequired(),
        NumberRange(min=0, max=999999, message='Cost must be a positive number')
    ])
    availability = IntegerField('Availability', validators=[
        NumberRange(min=0, max=99999, message='Availability must be a positive number')
    ])
    description = SecureTextAreaField('Description', validators=[
        Length(max=2000)
    ])
    
    # Crew-specific fields
    crew_size = IntegerField('Crew Size', validators=[
        NumberRange(min=1, max=100, message='Crew size must be between 1 and 100')
    ])
    hourly_rate = FloatField('Hourly Rate', validators=[
        NumberRange(min=0, max=999999, message='Hourly rate must be a positive number')
    ])
    
    # Equipment-specific fields
    model_number = StringField('Model Number', validators=[
        Length(max=100),
        Regexp(r'^[a-zA-Z0-9\s_-]*$', message='Model number contains invalid characters')
    ])
    serial_number = StringField('Serial Number', validators=[
        Length(max=100),
        Regexp(r'^[a-zA-Z0-9\s_-]*$', message='Serial number contains invalid characters')
    ])
    
    # Material-specific fields
    supplier = StringField('Supplier', validators=[
        Length(max=200)
    ])
    unit_weight = FloatField('Unit Weight', validators=[
        NumberRange(min=0, max=999999, message='Unit weight must be a positive number')
    ])


class SecurePhaseForm(FlaskForm):
    """Secure phase creation/editing form."""
    name = StringField('Phase Name', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    description = SecureTextAreaField('Description', validators=[
        Length(max=2000)
    ])
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    order_index = IntegerField('Order Index', validators=[
        DataRequired(),
        NumberRange(min=1, max=999, message='Order index must be between 1 and 999')
    ])
    start_location = FloatField('Start Location', validators=[
        NumberRange(min=0, max=999999, message='Start location must be a positive number')
    ], default=0.0)
    end_location = FloatField('End Location', validators=[
        NumberRange(min=0, max=999999, message='End location must be a positive number')
    ], default=100.0)
    
    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date must be after start date')
    
    def validate_end_location(self, field):
        if field.data and self.start_location.data and field.data < self.start_location.data:
            raise ValidationError('End location must be greater than start location')


class SecureCompanyForm(FlaskForm):
    """Secure company creation/editing form."""
    name = StringField('Company Name', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    code = StringField('Company Code', validators=[
        DataRequired(),
        Length(min=2, max=10),
        Regexp(r'^[A-Z0-9]+$', message='Company code can only contain uppercase letters and numbers')
    ])
    address = SecureTextAreaField('Address', validators=[
        Length(max=500)
    ])
    phone = StringField('Phone', validators=[
        Length(max=20),
        Regexp(r'^[0-9\s\-\+\(\)]*$', message='Phone number contains invalid characters')
    ])
    email = StringField('Email', validators=[
        Email(),
        Length(max=120)
    ])


def validate_form_security(form_data, validation_type):
    """
    Additional security validation for form data.
    
    Args:
        form_data: Dictionary of form data
        validation_type: Type of validation rules to apply
    
    Returns:
        Tuple of (is_valid, errors)
    """
    if validation_type not in VALIDATION_RULES:
        return True, []
    
    rules = VALIDATION_RULES[validation_type]
    return validate_input(form_data, rules)