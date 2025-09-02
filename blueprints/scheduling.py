"""
Advanced scheduling blueprint for Gantt charts, linear scheduling, pull planning, and schedule optimization.
"""

from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import json
from models import db, Project, Task, TaskDependency, ScheduleSnapshot
from utils.scheduling_algorithms import calculate_critical_path, optimize_schedule, generate_linear_schedule

scheduling_bp = Blueprint('scheduling', __name__, url_prefix='/scheduling')

@scheduling_bp.route('/projects/<int:project_id>/gantt')
@login_required
def gantt_chart(project_id):
    """Interactive Gantt chart view with critical path analysis"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get all tasks with dependencies
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project_id).all()
    
    # Calculate critical path
    critical_path = calculate_critical_path(tasks, dependencies)
    
    # Prepare data for Gantt visualization
    gantt_data = {
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'start': task.start_date.isoformat() if task.start_date else None,
            'end': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration or 1,
            'progress': task.progress,
            'phase': task.phase_id,
            'assignee': task.assigned_to.full_name if task.assigned_to else None,
            'is_critical': task.id in critical_path,
            'dependencies': [dep.predecessor_id for dep in task.predecessors],
            'status': task.status,
            'priority': task.priority
        } for task in tasks],
        'dependencies': [{
            'id': dep.id,
            'predecessor': dep.predecessor_id,
            'successor': dep.successor_id,
            'type': dep.dependency_type,
            'lag': dep.lag
        } for dep in dependencies],
        'critical_path': critical_path,
        'project': {
            'id': project.id,
            'name': project.name,
            'start_date': project.start_date.isoformat() if project.start_date else None,
            'end_date': project.end_date.isoformat() if project.end_date else None
        }
    }
    
    return render_template('scheduling/gantt_chart.html', 
                         project=project, 
                         gantt_data=json.dumps(gantt_data))

@scheduling_bp.route('/projects/<int:project_id>/linear')
@login_required
def linear_schedule(project_id):
    """Linear scheduling view for repetitive construction activities"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get tasks suitable for linear scheduling
    repetitive_tasks = Task.query.filter_by(
        project_id=project_id
    ).filter(
        Task.start_location.isnot(None),
        Task.end_location.isnot(None)
    ).all()
    
    # Generate linear schedule data
    linear_data = generate_linear_schedule(repetitive_tasks)
    
    return render_template('scheduling/linear_schedule.html', 
                         project=project, 
                         linear_data=json.dumps(linear_data))

@scheduling_bp.route('/projects/<int:project_id>/pull-planning')
@login_required
def pull_planning(project_id):
    """Last Planner System pull planning view"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get tasks organized by phases for pull planning
    from sqlalchemy import func
    phases = db.session.query(Task.phase_id, func.count(Task.id)).filter_by(project_id=project_id).group_by(Task.phase_id).all()
    
    phase_data = {}
    for phase_id, task_count in phases:
        if phase_id:
            phase_tasks = Task.query.filter_by(project_id=project_id, phase_id=phase_id).all()
            phase_data[phase_id] = {
                'can_do': [t for t in phase_tasks if t.can_do and not t.will_do],
                'will_do': [t for t in phase_tasks if t.will_do and not t.did_do],
                'did_do': [t for t in phase_tasks if t.did_do],
                'constraints': [t for t in phase_tasks if not t.can_do]
            }
    
    return render_template('scheduling/pull_planning.html', 
                         project=project, 
                         phase_data=phase_data)