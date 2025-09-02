"""
Projects blueprint for project management functionality.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from datetime import date, timedelta
import json

from app import db
from models import Project, Task, Phase, Resource, User
from forms import ProjectForm

projects_bp = Blueprint('projects', __name__, url_prefix='/projects')

@projects_bp.route('/')
@login_required
def list():
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    return render_template('projects/list.html', projects=projects)

@projects_bp.route('/new', methods=['GET', 'POST'])
@login_required
def create():
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create projects', 'error')
        return redirect(url_for('projects.list'))
    
    form = ProjectForm()
    
    # Populate project manager choices
    managers = User.query.filter(
        User.company_id == current_user.company_id,
        User.role.in_(['admin', 'manager']),
        User._is_active == True
    ).all()
    form.project_manager_id.choices = [('0', '-- Select Manager --')] + [(str(u.id), u.full_name or u.username) for u in managers]
    
    if form.validate_on_submit():
        project = Project()
        project.name = form.name.data
        project.description = form.description.data
        project.project_number = form.project_number.data
        project.start_date = form.start_date.data
        project.end_date = form.end_date.data
        project.budget = form.budget.data or 0.00
        project.status = form.status.data
        project.location = form.location.data
        project.client_name = form.client_name.data
        project.project_manager_id = int(form.project_manager_id.data) if form.project_manager_id.data != '0' else None
        project.company_id = current_user.company_id
        db.session.add(project)
        db.session.commit()
        flash('Project created successfully!', 'success')
        return redirect(url_for('projects.detail', id=project.id))
    
    return render_template('projects/create.html', form=form)

@projects_bp.route('/new/wizard', methods=['GET', 'POST'])
@login_required
def create_wizard():
    """Create project using guided wizard."""
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create projects', 'error')
        return redirect(url_for('projects.list'))
    
    form = ProjectForm()
    
    # Populate project manager choices
    managers = User.query.filter(
        User.company_id == current_user.company_id,
        User.role.in_(['admin', 'manager']),
        User._is_active == True
    ).all()
    form.project_manager_id.choices = [('0', '-- Select Manager --')] + [(str(u.id), u.full_name or u.username) for u in managers]
    
    if form.validate_on_submit():
        # Get template and additional data from form
        project_template = request.form.get('project_template', 'custom')
        location_units = request.form.get('location_units', 'meters')
        project_length = request.form.get('project_length', 0)
        
        # Create project
        project = Project()
        project.name = form.name.data
        project.description = form.description.data
        project.project_number = form.project_number.data
        project.start_date = form.start_date.data
        project.end_date = form.end_date.data
        project.budget = form.budget.data or 0.00
        project.status = form.status.data
        project.location = form.location.data
        project.client_name = form.client_name.data
        project.project_manager_id = int(form.project_manager_id.data) if form.project_manager_id.data != '0' else None
        project.company_id = current_user.company_id
        
        db.session.add(project)
        db.session.flush()  # Get project ID
        
        # Create phases and tasks based on template
        if project_template != 'custom':
            create_project_from_template(project.id, project_template, project.start_date, float(project_length) if project_length else 0)
        
        db.session.commit()
        flash('Project created successfully with template phases!', 'success')
        return redirect(url_for('projects.detail', id=project.id))
    
    return render_template('projects/create_wizard.html', form=form)

def create_project_from_template(project_id, template_name, start_date, project_length=0):
    """Create phases and tasks based on project template."""
    
    # Project template configurations
    templates = {
        'commercial': [
            {'name': 'Site Preparation', 'duration': 14, 'description': 'Site clearing, excavation, utilities', 'tasks': [
                {'name': 'Site Survey', 'duration': 3, 'description': 'Topographic and boundary survey'},
                {'name': 'Site Clearing', 'duration': 5, 'description': 'Vegetation removal and site preparation'},
                {'name': 'Excavation', 'duration': 6, 'description': 'Foundation excavation and grading'}
            ]},
            {'name': 'Foundation', 'duration': 21, 'description': 'Foundation and below-grade work', 'tasks': [
                {'name': 'Footings', 'duration': 7, 'description': 'Foundation footings installation'},
                {'name': 'Foundation Walls', 'duration': 10, 'description': 'Concrete foundation walls'},
                {'name': 'Waterproofing', 'duration': 4, 'description': 'Foundation waterproofing and drainage'}
            ]},
            {'name': 'Structural', 'duration': 45, 'description': 'Steel/concrete frame construction', 'tasks': [
                {'name': 'Steel Erection', 'duration': 20, 'description': 'Structural steel frame'},
                {'name': 'Concrete Slabs', 'duration': 15, 'description': 'Floor and roof slabs'},
                {'name': 'Structural Connections', 'duration': 10, 'description': 'Final connections and bracing'}
            ]},
            {'name': 'Envelope', 'duration': 30, 'description': 'Roofing, exterior walls, windows', 'tasks': [
                {'name': 'Roofing', 'duration': 12, 'description': 'Roof installation and waterproofing'},
                {'name': 'Exterior Walls', 'duration': 15, 'description': 'Curtain wall and cladding'},
                {'name': 'Windows & Doors', 'duration': 8, 'description': 'Window and door installation'}
            ]},
            {'name': 'MEP Rough-in', 'duration': 28, 'description': 'Mechanical, electrical, plumbing', 'tasks': [
                {'name': 'Electrical Rough-in', 'duration': 10, 'description': 'Electrical conduit and boxes'},
                {'name': 'Plumbing Rough-in', 'duration': 8, 'description': 'Water supply and drainage'},
                {'name': 'HVAC Installation', 'duration': 10, 'description': 'Ductwork and equipment'}
            ]},
            {'name': 'Interior', 'duration': 35, 'description': 'Drywall, flooring, finish work', 'tasks': [
                {'name': 'Drywall', 'duration': 12, 'description': 'Drywall installation and finishing'},
                {'name': 'Flooring', 'duration': 15, 'description': 'Floor finishes installation'},
                {'name': 'Paint & Trim', 'duration': 8, 'description': 'Painting and trim work'}
            ]},
            {'name': 'Final', 'duration': 14, 'description': 'Testing, inspection, handover', 'tasks': [
                {'name': 'MEP Testing', 'duration': 5, 'description': 'Systems testing and commissioning'},
                {'name': 'Final Inspection', 'duration': 4, 'description': 'Building code compliance inspection'},
                {'name': 'Handover', 'duration': 5, 'description': 'Client walkthrough and handover'}
            ]}
        ],
        'residential': [
            {'name': 'Permits & Approvals', 'duration': 10, 'description': 'Building permits and approvals', 'tasks': [
                {'name': 'Permit Application', 'duration': 5, 'description': 'Submit building permit application'},
                {'name': 'Plan Review', 'duration': 5, 'description': 'City plan review and approval'}
            ]},
            {'name': 'Site Work', 'duration': 7, 'description': 'Site preparation and utilities', 'tasks': [
                {'name': 'Site Preparation', 'duration': 3, 'description': 'Site clearing and grading'},
                {'name': 'Utility Connections', 'duration': 4, 'description': 'Water, sewer, and electrical connections'}
            ]},
            {'name': 'Foundation', 'duration': 14, 'description': 'Foundation and basement', 'tasks': [
                {'name': 'Excavation', 'duration': 4, 'description': 'Foundation excavation'},
                {'name': 'Foundation Pour', 'duration': 6, 'description': 'Concrete foundation'},
                {'name': 'Basement Walls', 'duration': 4, 'description': 'Basement wall construction'}
            ]},
            {'name': 'Framing', 'duration': 21, 'description': 'Structural framing', 'tasks': [
                {'name': 'Floor Framing', 'duration': 7, 'description': 'Floor joist installation'},
                {'name': 'Wall Framing', 'duration': 10, 'description': 'Wall stud framing'},
                {'name': 'Roof Framing', 'duration': 4, 'description': 'Roof trusses and sheathing'}
            ]},
            {'name': 'MEP & Insulation', 'duration': 18, 'description': 'Utilities and insulation', 'tasks': [
                {'name': 'Rough Electrical', 'duration': 6, 'description': 'Electrical wiring'},
                {'name': 'Rough Plumbing', 'duration': 6, 'description': 'Plumbing installation'},
                {'name': 'Insulation', 'duration': 6, 'description': 'Wall and attic insulation'}
            ]},
            {'name': 'Finish Work', 'duration': 28, 'description': 'Interior and exterior finishes', 'tasks': [
                {'name': 'Drywall', 'duration': 8, 'description': 'Drywall installation and finishing'},
                {'name': 'Flooring', 'duration': 10, 'description': 'Floor finish installation'},
                {'name': 'Kitchen & Baths', 'duration': 10, 'description': 'Kitchen and bathroom finishes'}
            ]},
            {'name': 'Final Inspection', 'duration': 7, 'description': 'Final inspections and cleanup', 'tasks': [
                {'name': 'Final Electrical', 'duration': 2, 'description': 'Final electrical inspection'},
                {'name': 'Final Plumbing', 'duration': 2, 'description': 'Final plumbing inspection'},
                {'name': 'Certificate of Occupancy', 'duration': 3, 'description': 'Final occupancy approval'}
            ]}
        ],
        'infrastructure': [
            {'name': 'Survey & Design', 'duration': 21, 'description': 'Surveying and final design', 'tasks': [
                {'name': 'Site Survey', 'duration': 7, 'description': 'Topographic and boundary survey'},
                {'name': 'Geotechnical Investigation', 'duration': 7, 'description': 'Soil and foundation analysis'},
                {'name': 'Final Design', 'duration': 7, 'description': 'Engineering design completion'}
            ]},
            {'name': 'Permitting', 'duration': 14, 'description': 'Permits and environmental', 'tasks': [
                {'name': 'Environmental Review', 'duration': 7, 'description': 'Environmental impact assessment'},
                {'name': 'Construction Permits', 'duration': 7, 'description': 'Construction permit approval'}
            ]},
            {'name': 'Earthwork', 'duration': 35, 'description': 'Excavation and grading', 'tasks': [
                {'name': 'Mass Excavation', 'duration': 15, 'description': 'Large scale excavation'},
                {'name': 'Fine Grading', 'duration': 10, 'description': 'Precision grading work'},
                {'name': 'Drainage Installation', 'duration': 10, 'description': 'Storm drainage systems'}
            ]},
            {'name': 'Structural', 'duration': 42, 'description': 'Bridge/roadway construction', 'tasks': [
                {'name': 'Foundation Work', 'duration': 14, 'description': 'Bridge foundations and abutments'},
                {'name': 'Structural Elements', 'duration': 21, 'description': 'Bridge decks and superstructure'},
                {'name': 'Roadway Base', 'duration': 7, 'description': 'Roadway base preparation'}
            ]},
            {'name': 'Systems', 'duration': 28, 'description': 'Traffic, lighting, utilities', 'tasks': [
                {'name': 'Utilities Installation', 'duration': 10, 'description': 'Underground utilities'},
                {'name': 'Traffic Systems', 'duration': 10, 'description': 'Traffic signals and signs'},
                {'name': 'Lighting', 'duration': 8, 'description': 'Street and area lighting'}
            ]},
            {'name': 'Testing & Commissioning', 'duration': 14, 'description': 'Testing and final acceptance', 'tasks': [
                {'name': 'Load Testing', 'duration': 5, 'description': 'Structural load testing'},
                {'name': 'Systems Testing', 'duration': 5, 'description': 'Traffic and lighting systems test'},
                {'name': 'Final Acceptance', 'duration': 4, 'description': 'Final inspection and acceptance'}
            ]}
        ],
        'renovation': [
            {'name': 'Planning & Permits', 'duration': 10, 'description': 'Design and permit approval', 'tasks': [
                {'name': 'Design Development', 'duration': 5, 'description': 'Renovation design completion'},
                {'name': 'Permit Approval', 'duration': 5, 'description': 'Renovation permits'}
            ]},
            {'name': 'Demolition', 'duration': 7, 'description': 'Selective demolition', 'tasks': [
                {'name': 'Interior Demolition', 'duration': 4, 'description': 'Interior demolition work'},
                {'name': 'Debris Removal', 'duration': 3, 'description': 'Construction debris removal'}
            ]},
            {'name': 'Structural', 'duration': 14, 'description': 'Structural modifications', 'tasks': [
                {'name': 'Structural Reinforcement', 'duration': 7, 'description': 'Structural strengthening'},
                {'name': 'Opening Creation', 'duration': 7, 'description': 'New openings and modifications'}
            ]},
            {'name': 'MEP Upgrades', 'duration': 18, 'description': 'Systems upgrade and rough-in', 'tasks': [
                {'name': 'Electrical Upgrade', 'duration': 6, 'description': 'Electrical system upgrade'},
                {'name': 'Plumbing Upgrade', 'duration': 6, 'description': 'Plumbing system upgrade'},
                {'name': 'HVAC Upgrade', 'duration': 6, 'description': 'HVAC system upgrade'}
            ]},
            {'name': 'Finishes', 'duration': 21, 'description': 'New finishes and fixtures', 'tasks': [
                {'name': 'Drywall & Paint', 'duration': 8, 'description': 'Drywall repair and painting'},
                {'name': 'Flooring', 'duration': 8, 'description': 'New flooring installation'},
                {'name': 'Fixtures', 'duration': 5, 'description': 'Lighting and plumbing fixtures'}
            ]},
            {'name': 'Cleanup & Handover', 'duration': 5, 'description': 'Final cleanup and handover', 'tasks': [
                {'name': 'Final Cleanup', 'duration': 3, 'description': 'Construction cleanup'},
                {'name': 'Client Walkthrough', 'duration': 2, 'description': 'Final walkthrough and handover'}
            ]}
        ]
    }
    
    if template_name not in templates:
        return
    
    template_phases = templates[template_name]
    current_date = start_date
    location_increment = project_length / len(template_phases) if project_length > 0 else 0
    
    for phase_index, phase_data in enumerate(template_phases):
        # Create phase
        phase = Phase()
        phase.name = phase_data['name']
        phase.description = phase_data['description']
        phase.start_date = current_date
        phase.end_date = current_date + timedelta(days=phase_data['duration'])
        phase.project_id = project_id
        phase.order_index = phase_index
        
        # Linear scheduling locations
        if project_length > 0:
            phase.start_location = phase_index * location_increment
            phase.end_location = (phase_index + 1) * location_increment
        
        db.session.add(phase)
        db.session.flush()  # Get phase ID
        
        # Create tasks for this phase
        task_start_date = current_date
        tasks_data = phase_data.get('tasks', [])
        
        for task_index, task_data in enumerate(tasks_data):
            task = Task()
            task.name = task_data['name']
            task.description = task_data['description']
            task.start_date = task_start_date
            task.duration = task_data['duration']
            task.end_date = task_start_date + timedelta(days=task_data['duration'])
            task.project_id = project_id
            task.phase_id = phase.id
            task.priority = 'medium'
            task.status = 'not_started'
            task.budgeted_cost = 0.00
            task.actual_cost = 0.00
            
            # Linear scheduling for tasks
            if project_length > 0:
                task.start_location = phase.start_location
                task.end_location = phase.end_location
                task.production_rate = location_increment / task_data['duration'] if task_data['duration'] > 0 else 0
            
            db.session.add(task)
            
            # Move to next task start date (tasks within phase can overlap)
            if task_index < len(tasks_data) - 1:
                task_start_date += timedelta(days=max(1, task_data['duration'] // 3))
        
        # Move to next phase start date
        current_date = phase.end_date

@projects_bp.route('/<int:id>/tasks/mobile')
@login_required
def mobile_task_management(id):
    """Mobile-optimized task management interface."""
    project = Project.query.filter_by(id=id, company_id=current_user.company_id).first_or_404()
    
    # Get tasks assigned to current user or all tasks if manager/admin
    if current_user.role in ['admin', 'manager']:
        tasks = Task.query.filter_by(project_id=id).order_by(Task.start_date.asc()).all()
    else:
        tasks = Task.query.filter_by(project_id=id, assigned_to_id=current_user.id).order_by(Task.start_date.asc()).all()
    
    # Filter for today's tasks
    from datetime import date
    today_tasks = [t for t in tasks if t.start_date <= date.today() <= t.end_date]
    
    # Get phases
    phases = Phase.query.filter_by(project_id=id).order_by(Phase.order_index.asc()).all()
    
    # Get team members
    team_members = User.query.filter_by(company_id=current_user.company_id, is_active=True).all()
    
    # Calculate metrics
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t.status == 'completed'])
    in_progress_tasks = len([t for t in tasks if t.status == 'in_progress'])
    overdue_tasks = len([t for t in tasks if t.end_date < date.today() and t.status != 'completed'])
    progress = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    
    # Mock data for field worker dashboard
    assigned_tasks_count = len([t for t in tasks if t.assigned_to_id == current_user.id])
    completed_today = len([t for t in today_tasks if t.status == 'completed'])
    team_size = len(team_members)
    safety_days = 42  # Mock safety metric
    
    # Mock notifications
    notifications = [
        {'type': 'warning', 'title': 'Weather Alert', 'message': 'Rain expected this afternoon', 'created_at': date.today()},
        {'type': 'info', 'title': 'Schedule Update', 'message': 'Foundation phase moved up 2 days', 'created_at': date.today()},
        {'type': 'success', 'title': 'Milestone Complete', 'message': 'Site preparation completed', 'created_at': date.today()}
    ]
    
    return render_template('mobile/field_dashboard.html', 
                         project=project, 
                         tasks=tasks,
                         today_tasks=today_tasks,
                         phases=phases, 
                         team_members=team_members,
                         total_tasks=total_tasks,
                         completed_tasks=completed_tasks,
                         in_progress_tasks=in_progress_tasks,
                         overdue_tasks=overdue_tasks,
                         progress=progress,
                         assigned_tasks_count=assigned_tasks_count,
                         completed_today=completed_today,
                         team_size=team_size,
                         safety_days=safety_days,
                         notifications=notifications)

@projects_bp.route('/<int:id>')
@login_required
def detail(id):
    project = Project.query.filter_by(id=id, company_id=current_user.company_id).first_or_404()
    
    # Get project tasks
    tasks = Task.query.filter_by(project_id=id).order_by(Task.start_date.asc()).all()
    phases = Phase.query.filter_by(project_id=id).order_by(Phase.order_index.asc()).all()
    resources = Resource.query.filter_by(project_id=id, is_active=True).all()
    
    # Calculate project metrics
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t.status == 'completed'])
    in_progress_tasks = len([t for t in tasks if t.status == 'in_progress'])
    overdue_tasks = len([t for t in tasks if t.end_date < date.today() and t.status != 'completed'])
    
    progress = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    
    return render_template('projects/detail.html', 
                         project=project,
                         tasks=tasks,
                         phases=phases,
                         resources=resources,
                         total_tasks=total_tasks,
                         completed_tasks=completed_tasks,
                         in_progress_tasks=in_progress_tasks,
                         overdue_tasks=overdue_tasks,
                         progress=progress)