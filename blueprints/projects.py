"""
Projects blueprint for project management functionality.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import date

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
        User.is_active == True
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