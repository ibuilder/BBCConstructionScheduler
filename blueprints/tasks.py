"""
Tasks blueprint for task management functionality.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime

from app import db
from models import Project, Task, Phase, User
from forms import TaskForm

tasks_bp = Blueprint('tasks', __name__, url_prefix='/tasks')

@tasks_bp.route('/projects/<int:project_id>/tasks')
@login_required
def list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    return render_template('tasks/list.html', project=project, tasks=tasks)

@tasks_bp.route('/projects/<int:project_id>/tasks/new', methods=['GET', 'POST'])
@login_required
def create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to create tasks', 'error')
        return redirect(url_for('tasks.list', project_id=project_id))
    
    form = TaskForm()
    
    # Populate choices
    phases = Phase.query.filter_by(project_id=project_id).all()
    form.phase_id.choices = [('0', '-- Select Phase --')] + [(str(p.id), p.name) for p in phases]
    
    users = User.query.filter(
        User.company_id == current_user.company_id,
        User._is_active == True
    ).all()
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
        return redirect(url_for('tasks.list', project_id=project_id))
    
    return render_template('tasks/create.html', form=form, project=project)

@tasks_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    task = Task.query.join(Project).filter(
        Task.id == id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to edit tasks', 'error')
        return redirect(url_for('tasks.list', project_id=task.project_id))
    
    form = TaskForm(obj=task)
    
    # Populate choices
    phases = Phase.query.filter_by(project_id=task.project_id).all()
    form.phase_id.choices = [('0', '-- Select Phase --')] + [(str(p.id), p.name) for p in phases]
    
    users = User.query.filter(
        User.company_id == current_user.company_id,
        User._is_active == True
    ).all()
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
        return redirect(url_for('tasks.list', project_id=task.project_id))
    
    return render_template('tasks/edit.html', form=form, task=task)