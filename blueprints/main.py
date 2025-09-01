"""
Main blueprint for dashboard and basic routes.
"""

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import date

from models import Project, Task

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')

@main_bp.route('/dashboard')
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

@main_bp.route('/admin')
@login_required
def admin():
    if current_user.role != 'admin':
        flash('Admin access required', 'error')
        return redirect(url_for('main.dashboard'))
    return render_template('admin/dashboard.html')

@main_bp.route('/admin/connectors')
@login_required
def admin_connectors():
    if current_user.role != 'admin':
        flash('Admin access required', 'error')
        return redirect(url_for('main.dashboard'))
    return render_template('admin/connectors.html')