from flask import render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import and_, or_
from datetime import datetime, date
import json

from app import app, db, login_manager
from models import *
from forms import *
from utils import calculate_task_costs, create_schedule_snapshot, restore_schedule_snapshot

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data, is_active=True).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        flash('Invalid username or password', 'error')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get projects for current user's company
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    
    # Calculate metrics
    total_projects = len(projects)
    active_projects = len([p for p in projects if p.status == 'active'])
    completed_projects = len([p for p in projects if p.status == 'completed'])
    
    # Get recent tasks
    recent_tasks = Task.query.join(Project).filter(
        Project.company_id == current_user.company_id,
        Task.status.in_(['not_started', 'in_progress'])
    ).order_by(Task.start_date.asc()).limit(10).all()
    
    # Get overdue tasks
    overdue_tasks = Task.query.join(Project).filter(
        Project.company_id == current_user.company_id,
        Task.end_date < date.today(),
        Task.status != 'completed'
    ).count()
    
    return render_template('dashboard.html', 
                         projects=projects,
                         total_projects=total_projects,
                         active_projects=active_projects,
                         completed_projects=completed_projects,
                         recent_tasks=recent_tasks,
                         overdue_tasks=overdue_tasks)

# Project Routes
@app.route('/projects')
@login_required
def projects_list():
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    return render_template('projects/list.html', projects=projects)

@app.route('/projects/new', methods=['GET', 'POST'])
@login_required
def project_create():
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create projects', 'error')
        return redirect(url_for('projects_list'))
    
    form = ProjectForm()
    
    # Populate project manager choices
    managers = User.query.filter(
        User.company_id == current_user.company_id,
        User.role.in_(['admin', 'manager']),
        User.is_active.is_(True)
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
        return redirect(url_for('project_detail', id=project.id))
    
    return render_template('projects/create.html', form=form)

@app.route('/projects/<int:id>')
@login_required
def project_detail(id):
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

# Task Routes
@app.route('/projects/<int:project_id>/tasks')
@login_required
def tasks_list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    return render_template('tasks/list.html', project=project, tasks=tasks)

@app.route('/projects/<int:project_id>/tasks/new', methods=['GET', 'POST'])
@login_required
def task_create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to create tasks', 'error')
        return redirect(url_for('tasks_list', project_id=project_id))
    
    form = TaskForm()
    
    # Populate choices
    phases = Phase.query.filter_by(project_id=project_id).all()
    form.phase_id.choices = [('0', '-- Select Phase --')] + [(str(p.id), p.name) for p in phases]
    
    users = User.query.filter(User.company_id == current_user.company_id, User.is_active.is_(True)).all()
    form.assigned_to_id.choices = [('0', '-- Assign To --')] + [(str(u.id), u.full_name or u.username) for u in users]
    
    if form.validate_on_submit():
        task = Task()
        task.name = form.name.data
        task.description = form.description.data
        task.task_code = form.task_code.data
        task.start_date = form.start_date.data
        task.end_date = form.end_date.data
        task.duration = form.duration.data
        task.progress = form.progress.data or 0.0
        task.priority = form.priority.data
        task.status = form.status.data
        task.phase_id = int(form.phase_id.data) if form.phase_id.data != '0' else None
        task.assigned_to_id = int(form.assigned_to_id.data) if form.assigned_to_id.data != '0' else None
        task.can_do = form.can_do.data
        task.will_do = form.will_do.data
        task.did_do = form.did_do.data
        task.constraints = form.constraints.data
        task.start_location = form.start_location.data or 0.0
        task.end_location = form.end_location.data or 0.0
        task.production_rate = form.production_rate.data or 1.0
        task.budgeted_cost = form.budgeted_cost.data or 0.00
        task.actual_cost = form.actual_cost.data or 0.00
        task.project_id = project_id
        db.session.add(task)
        db.session.commit()
        flash('Task created successfully!', 'success')
        return redirect(url_for('tasks_list', project_id=project_id))
    
    return render_template('tasks/create.html', form=form, project=project)

@app.route('/tasks/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def task_edit(id):
    task = Task.query.join(Project).filter(
        Task.id == id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to edit tasks', 'error')
        return redirect(url_for('tasks_list', project_id=task.project_id))
    
    form = TaskForm(obj=task)
    
    # Populate choices
    phases = Phase.query.filter_by(project_id=task.project_id).all()
    form.phase_id.choices = [('0', '-- Select Phase --')] + [(str(p.id), p.name) for p in phases]
    
    users = User.query.filter(User.company_id == current_user.company_id, User.is_active.is_(True)).all()
    form.assigned_to_id.choices = [('0', '-- Assign To --')] + [(str(u.id), u.full_name or u.username) for u in users]
    
    if form.validate_on_submit():
        form.populate_obj(task)
        if form.phase_id.data == '0':
            task.phase_id = None
        else:
            task.phase_id = int(form.phase_id.data)
        if form.assigned_to_id.data == '0':
            task.assigned_to_id = None
        else:
            task.assigned_to_id = int(form.assigned_to_id.data)
        task.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Task updated successfully!', 'success')
        return redirect(url_for('tasks_list', project_id=task.project_id))
    
    return render_template('tasks/edit.html', form=form, task=task)

# Gantt Chart Route
@app.route('/projects/<int:project_id>/gantt')
@login_required
def gantt_chart(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    
    # Prepare data for Gantt chart
    gantt_data = []
    for task in tasks:
        gantt_data.append({
            'id': task.id,
            'name': task.name,
            'start': task.start_date.isoformat(),
            'end': task.end_date.isoformat(),
            'progress': task.progress,
            'status': task.status,
            'priority': task.priority,
            'assigned_to': task.assigned_to.full_name if task.assigned_to else 'Unassigned'
        })
    
    return render_template('gantt.html', project=project, gantt_data=gantt_data)

# Linear Scheduling Route
@app.route('/projects/<int:project_id>/linear')
@login_required
def linear_schedule(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    
    # Prepare data for linear scheduling
    linear_data = []
    for task in tasks:
        if task.start_location is not None and task.end_location is not None:
            linear_data.append({
                'id': task.id,
                'name': task.name,
                'start_date': task.start_date.isoformat(),
                'end_date': task.end_date.isoformat(),
                'start_location': float(task.start_location),
                'end_location': float(task.end_location),
                'production_rate': float(task.production_rate),
                'status': task.status
            })
    
    return render_template('linear_schedule.html', project=project, linear_data=linear_data)

# Pull Planning Route
@app.route('/projects/<int:project_id>/pull-planning')
@login_required
def pull_planning(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    
    # Organize tasks by pull planning status
    can_do_tasks = [t for t in tasks if t.can_do and not t.will_do]
    will_do_tasks = [t for t in tasks if t.will_do and not t.did_do]
    did_do_tasks = [t for t in tasks if t.did_do]
    constraint_tasks = [t for t in tasks if not t.can_do]
    
    return render_template('pull_planning.html', 
                         project=project,
                         can_do_tasks=can_do_tasks,
                         will_do_tasks=will_do_tasks,
                         did_do_tasks=did_do_tasks,
                         constraint_tasks=constraint_tasks)

# Resource Routes
@app.route('/projects/<int:project_id>/resources')
@login_required
def resources_list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    resources = Resource.query.filter_by(project_id=project_id, is_active=True).all()
    
    # Categorize resources
    crews = [r for r in resources if r.resource_type == 'crew']
    materials = [r for r in resources if r.resource_type == 'material']
    equipment = [r for r in resources if r.resource_type == 'equipment']
    
    return render_template('resources/list.html', 
                         project=project,
                         crews=crews,
                         materials=materials,
                         equipment=equipment)

@app.route('/projects/<int:project_id>/resources/new', methods=['GET', 'POST'])
@login_required
def resource_create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create resources', 'error')
        return redirect(url_for('resources_list', project_id=project_id))
    
    form = ResourceForm()
    
    if form.validate_on_submit():
        resource = Resource()
        resource.name = form.name.data
        resource.resource_type = form.resource_type.data
        resource.category = form.category.data
        resource.unit = form.unit.data
        resource.cost_per_unit = form.cost_per_unit.data or 0.00
        resource.availability = form.availability.data or 1
        resource.description = form.description.data
        resource.crew_size = form.crew_size.data
        resource.hourly_rate = form.hourly_rate.data
        resource.model_number = form.model_number.data
        resource.serial_number = form.serial_number.data
        resource.supplier = form.supplier.data
        resource.unit_weight = form.unit_weight.data
        resource.project_id = project_id
        db.session.add(resource)
        db.session.commit()
        flash('Resource created successfully!', 'success')
        return redirect(url_for('resources_list', project_id=project_id))
    
    return render_template('resources/create.html', form=form, project=project)

# Schedule Snapshot Routes
@app.route('/projects/<int:project_id>/snapshots')
@login_required
def snapshots_list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    snapshots = ScheduleSnapshot.query.filter_by(project_id=project_id).order_by(ScheduleSnapshot.created_at.desc()).all()
    return render_template('snapshots/list.html', project=project, snapshots=snapshots)

@app.route('/projects/<int:project_id>/snapshots/create', methods=['POST'])
@login_required
def snapshot_create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to create snapshots', 'error')
        return redirect(url_for('snapshots_list', project_id=project_id))
    
    form = ScheduleSnapshotForm()
    if form.validate_on_submit():
        snapshot_data = create_schedule_snapshot(project_id)
        
        # If this is set as baseline, remove baseline flag from other snapshots
        if form.is_baseline.data:
            ScheduleSnapshot.query.filter_by(project_id=project_id, is_baseline=True).update({'is_baseline': False})
        
        snapshot = ScheduleSnapshot()
        snapshot.name = form.name.data
        snapshot.description = form.description.data
        snapshot.project_id = project_id
        snapshot.created_by_id = current_user.id
        snapshot.is_baseline = form.is_baseline.data
        snapshot.snapshot_data = json.dumps(snapshot_data)
        db.session.add(snapshot)
        db.session.commit()
        flash('Schedule snapshot created successfully!', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'error')
    
    return redirect(url_for('snapshots_list', project_id=project_id))

@app.route('/snapshots/<int:snapshot_id>/compare')
@login_required
def snapshot_compare(snapshot_id):
    snapshot = ScheduleSnapshot.query.join(Project).filter(
        ScheduleSnapshot.id == snapshot_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    # Get baseline for comparison
    baseline = ScheduleSnapshot.query.filter_by(
        project_id=snapshot.project_id,
        is_baseline=True
    ).first()
    
    current_tasks = Task.query.filter_by(project_id=snapshot.project_id).all()
    
    return render_template('snapshots/compare.html', 
                         snapshot=snapshot,
                         baseline=baseline,
                         current_tasks=current_tasks)

# API Routes for AJAX
@app.route('/api/tasks/<int:task_id>/update-status', methods=['POST'])
@login_required
def api_update_task_status(task_id):
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    json_data = request.json or {}
    status = json_data.get('status')
    progress = json_data.get('progress', 0)
    
    if status in ['not_started', 'in_progress', 'completed', 'on_hold']:
        task.status = status
        task.progress = float(progress)
        
        # Auto-update pull planning status
        if status == 'completed':
            task.did_do = True
        elif status == 'in_progress':
            task.will_do = True
        
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'error': 'Invalid status'}), 400

@app.route('/api/pull-planning/<int:task_id>/update', methods=['POST'])
@login_required
def api_update_pull_planning(task_id):
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    data = request.json or {}
    task.can_do = data.get('can_do', task.can_do)
    task.will_do = data.get('will_do', task.will_do)
    task.did_do = data.get('did_do', task.did_do)
    
    if 'constraints' in data and data['constraints'] is not None:
        task.constraints = data['constraints']
    
    db.session.commit()
    return jsonify({'success': True})
