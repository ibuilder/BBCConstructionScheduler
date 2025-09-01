from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, DateField, DecimalField, IntegerField, BooleanField, PasswordField, HiddenField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional
from datetime import date

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField('Password', validators=[DataRequired()])

class ProjectForm(FlaskForm):
    name = StringField('Project Name', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Description')
    project_number = StringField('Project Number', validators=[Length(max=50)])
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    budget = DecimalField('Budget', validators=[Optional(), NumberRange(min=0)])
    status = SelectField('Status', choices=[
        ('planning', 'Planning'),
        ('active', 'Active'),
        ('on_hold', 'On Hold'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], default='planning')
    location = StringField('Location', validators=[Length(max=200)])
    client_name = StringField('Client Name', validators=[Length(max=200)])
    project_manager_id = SelectField('Project Manager', coerce=int, validators=[Optional()])

class PhaseForm(FlaskForm):
    name = StringField('Phase Name', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Description')
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    start_location = DecimalField('Start Location', validators=[Optional(), NumberRange(min=0)])
    end_location = DecimalField('End Location', validators=[Optional(), NumberRange(min=0)])
    order_index = IntegerField('Order', validators=[Optional(), NumberRange(min=0)])

class TaskForm(FlaskForm):
    name = StringField('Task Name', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Description')
    task_code = StringField('Task Code', validators=[Length(max=50)])
    start_date = DateField('Start Date', validators=[DataRequired()])
    end_date = DateField('End Date', validators=[DataRequired()])
    duration = IntegerField('Duration (days)', validators=[DataRequired(), NumberRange(min=1)])
    progress = DecimalField('Progress (%)', validators=[Optional(), NumberRange(min=0, max=100)])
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
        ('on_hold', 'On Hold')
    ], default='not_started')
    phase_id = SelectField('Phase', coerce=int, validators=[Optional()])
    assigned_to_id = SelectField('Assigned To', coerce=int, validators=[Optional()])
    
    # Pull planning
    can_do = BooleanField('Can Do')
    will_do = BooleanField('Will Do')
    did_do = BooleanField('Did Do')
    constraints = TextAreaField('Constraints')
    
    # Linear scheduling
    start_location = DecimalField('Start Location', validators=[Optional(), NumberRange(min=0)])
    end_location = DecimalField('End Location', validators=[Optional(), NumberRange(min=0)])
    production_rate = DecimalField('Production Rate', validators=[Optional(), NumberRange(min=0)])
    
    # Cost
    budgeted_cost = DecimalField('Budgeted Cost', validators=[Optional(), NumberRange(min=0)])
    actual_cost = DecimalField('Actual Cost', validators=[Optional(), NumberRange(min=0)])

class ResourceForm(FlaskForm):
    name = StringField('Resource Name', validators=[DataRequired(), Length(max=200)])
    resource_type = SelectField('Type', choices=[
        ('crew', 'Crew'),
        ('material', 'Material'),
        ('equipment', 'Equipment')
    ], validators=[DataRequired()])
    category = StringField('Category', validators=[Length(max=50)])
    unit = StringField('Unit', validators=[Length(max=20)], default='each')
    cost_per_unit = DecimalField('Cost per Unit', validators=[Optional(), NumberRange(min=0)])
    availability = IntegerField('Availability', validators=[Optional(), NumberRange(min=0)], default=1)
    description = TextAreaField('Description')
    
    # Crew specific
    crew_size = IntegerField('Crew Size', validators=[Optional(), NumberRange(min=1)])
    hourly_rate = DecimalField('Hourly Rate', validators=[Optional(), NumberRange(min=0)])
    
    # Equipment specific
    model_number = StringField('Model Number', validators=[Length(max=100)])
    serial_number = StringField('Serial Number', validators=[Length(max=100)])
    
    # Material specific
    supplier = StringField('Supplier', validators=[Length(max=200)])
    unit_weight = DecimalField('Unit Weight', validators=[Optional(), NumberRange(min=0)])

class ResourceAssignmentForm(FlaskForm):
    resource_id = SelectField('Resource', coerce=int, validators=[DataRequired()])
    quantity = DecimalField('Quantity', validators=[DataRequired(), NumberRange(min=0.1)])
    start_date = DateField('Start Date', validators=[Optional()])
    end_date = DateField('End Date', validators=[Optional()])
    cost = DecimalField('Cost', validators=[Optional(), NumberRange(min=0)])
    notes = TextAreaField('Notes')

class ScheduleSnapshotForm(FlaskForm):
    name = StringField('Snapshot Name', validators=[DataRequired(), Length(max=200)])
    description = TextAreaField('Description')
    is_baseline = BooleanField('Set as Baseline')

class TaskDependencyForm(FlaskForm):
    predecessor_id = SelectField('Predecessor Task', coerce=int, validators=[DataRequired()])
    successor_id = HiddenField(validators=[DataRequired()])
    dependency_type = SelectField('Dependency Type', choices=[
        ('FS', 'Finish to Start'),
        ('SS', 'Start to Start'),
        ('FF', 'Finish to Finish'),
        ('SF', 'Start to Finish')
    ], default='FS')
    lag = IntegerField('Lag (days)', validators=[Optional()], default=0)

class RegistrationForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=50)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=50)])
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(),
        Length(min=8)
    ])
    company_name = StringField('Company Name', validators=[Length(max=200)])
    company_code = StringField('Company Code', validators=[Length(min=2, max=10)])
    terms_accepted = BooleanField('I agree to the Terms of Service', validators=[DataRequired()])

class UserInvitationForm(FlaskForm):
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    role = SelectField('Role', choices=[
        ('admin', 'Administrator'),
        ('manager', 'Project Manager'),
        ('scheduler', 'Scheduler'),
        ('viewer', 'Viewer')
    ], validators=[DataRequired()])
    message = TextAreaField('Personal Message')

class CompanyRegistrationForm(FlaskForm):
    company_name = StringField('Company Name', validators=[DataRequired(), Length(max=200)])
    company_code = StringField('Company Code', validators=[DataRequired(), Length(min=2, max=10)])
    address = TextAreaField('Company Address')
    phone = StringField('Phone Number', validators=[Length(max=20)])
    company_email = StringField('Company Email', validators=[Email()])
    admin_first_name = StringField('Admin First Name', validators=[DataRequired(), Length(max=50)])
    admin_last_name = StringField('Admin Last Name', validators=[DataRequired(), Length(max=50)])
    admin_username = StringField('Admin Username', validators=[DataRequired(), Length(min=3, max=80)])
    admin_email = StringField('Admin Email', validators=[DataRequired(), Email()])
    admin_password = PasswordField('Admin Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    admin_confirm_password = PasswordField('Confirm Admin Password', validators=[
        DataRequired(),
        Length(min=8)
    ])
    terms_accepted = BooleanField('I agree to the Terms of Service', validators=[DataRequired()])
