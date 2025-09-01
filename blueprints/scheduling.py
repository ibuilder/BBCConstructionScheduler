"""
Scheduling blueprint for Gantt charts, linear scheduling, and pull planning.
"""

from flask import Blueprint, render_template
from flask_login import login_required, current_user

from models import Project, Task

scheduling_bp = Blueprint('scheduling', __name__, url_prefix='/scheduling')

@scheduling_bp.route('/projects/<int:project_id>/gantt')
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

@scheduling_bp.route('/projects/<int:project_id>/linear')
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

@scheduling_bp.route('/projects/<int:project_id>/pull-planning')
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