"""
API endpoints for advanced scheduling operations
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import json
from models import db, Project, Task, TaskDependency, ScheduleSnapshot, Resource
from utils.scheduling_algorithms import (
    calculate_critical_path, optimize_schedule, analyze_schedule_conflicts,
    calculate_project_metrics
)

scheduling_api_bp = Blueprint('scheduling_api', __name__, url_prefix='/api/scheduling')

@scheduling_api_bp.route('/update-task-dates', methods=['POST'])
@login_required
def update_task_dates():
    """API endpoint to update task dates from Gantt chart"""
    data = request.get_json()
    task_id = data.get('task_id')
    start_date = datetime.fromisoformat(data.get('start_date')) if data.get('start_date') else None
    end_date = datetime.fromisoformat(data.get('end_date')) if data.get('end_date') else None
    
    task = Task.query.get_or_404(task_id)
    
    # Verify user has access to this task's project
    if task.project.company_id != current_user.company_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Update task dates
    task.start_date = start_date.date() if start_date else None
    task.end_date = end_date.date() if end_date else None
    if start_date and end_date:
        task.duration = (end_date.date() - start_date.date()).days + 1
    
    db.session.commit()
    
    # Recalculate critical path
    tasks = Task.query.filter_by(project_id=task.project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == task.project_id).all()
    critical_path = calculate_critical_path(tasks, dependencies)
    
    return jsonify({
        'success': True,
        'critical_path': critical_path,
        'updated_task': {
            'id': task.id,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration
        }
    })

@scheduling_api_bp.route('/create-dependency', methods=['POST'])
@login_required
def create_dependency():
    """Create task dependency"""
    data = request.get_json()
    predecessor_id = data.get('predecessor_id')
    successor_id = data.get('successor_id')
    dependency_type = data.get('type', 'FS')
    lag_days = data.get('lag_days', 0)
    
    # Verify both tasks belong to user's company
    predecessor = Task.query.get_or_404(predecessor_id)
    successor = Task.query.get_or_404(successor_id)
    
    if (predecessor.project.company_id != current_user.company_id or 
        successor.project.company_id != current_user.company_id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Check for circular dependencies
    if would_create_cycle(predecessor_id, successor_id):
        return jsonify({'error': 'Would create circular dependency'}), 400
    
    dependency = TaskDependency()
    dependency.predecessor_id = predecessor_id
    dependency.successor_id = successor_id
    dependency.dependency_type = dependency_type
    dependency.lag = lag_days
    
    db.session.add(dependency)
    db.session.commit()
    
    return jsonify({'success': True, 'dependency_id': dependency.id})

@scheduling_api_bp.route('/remove-dependency/<int:dependency_id>', methods=['DELETE'])
@login_required
def remove_dependency(dependency_id):
    """Remove task dependency"""
    dependency = TaskDependency.query.get_or_404(dependency_id)
    
    # Verify access
    if dependency.predecessor_task.project.company_id != current_user.company_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    db.session.delete(dependency)
    db.session.commit()
    
    return jsonify({'success': True})

@scheduling_api_bp.route('/optimize-schedule/<int:project_id>', methods=['POST'])
@login_required
def optimize_project_schedule(project_id):
    """Optimize project schedule using resource leveling"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    optimization_results = optimize_schedule(tasks, resources)
    
    return jsonify({
        'success': True,
        'optimization_results': optimization_results
    })

@scheduling_api_bp.route('/analyze-conflicts/<int:project_id>')
@login_required
def analyze_project_conflicts(project_id):
    """Analyze schedule for conflicts and constraint violations"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project_id).all()
    
    conflicts = analyze_schedule_conflicts(tasks, dependencies)
    
    return jsonify({
        'success': True,
        'conflicts': conflicts
    })

@scheduling_api_bp.route('/project-metrics/<int:project_id>')
@login_required
def project_metrics(project_id):
    """Get comprehensive project metrics"""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project_id).all()
    
    metrics = calculate_project_metrics(tasks, dependencies)
    
    return jsonify({
        'success': True,
        'metrics': metrics
    })

@scheduling_api_bp.route('/create-snapshot', methods=['POST'])
@login_required
def create_snapshot():
    """Create schedule snapshot"""
    data = request.get_json()
    project_id = data.get('project_id')
    name = data.get('name')
    description = data.get('description', '')
    is_baseline = data.get('is_baseline', False)
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get current schedule state
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project_id).all()
    
    schedule_data = {
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration,
            'progress': task.progress,
            'status': task.status,
            'phase_id': task.phase_id,
            'priority': task.priority,
            'budgeted_cost': float(task.budgeted_cost) if task.budgeted_cost else 0,
            'actual_cost': float(task.actual_cost) if task.actual_cost else 0
        } for task in tasks],
        'dependencies': [{
            'id': dep.id,
            'predecessor_id': dep.predecessor_id,
            'successor_id': dep.successor_id,
            'dependency_type': dep.dependency_type,
            'lag': dep.lag
        } for dep in dependencies],
        'snapshot_metadata': {
            'total_tasks': len(tasks),
            'critical_path': calculate_critical_path(tasks, dependencies),
            'created_at': datetime.utcnow().isoformat()
        }
    }
    
    # If this is a baseline, unset other baselines
    if is_baseline:
        ScheduleSnapshot.query.filter_by(project_id=project_id, is_baseline=True).update({'is_baseline': False})
    
    snapshot = ScheduleSnapshot()
    snapshot.project_id = project_id
    snapshot.name = name
    snapshot.description = description
    snapshot.snapshot_data = json.dumps(schedule_data)
    snapshot.created_by_id = current_user.id
    snapshot.is_baseline = is_baseline
    
    db.session.add(snapshot)
    db.session.commit()
    
    return jsonify({'success': True, 'snapshot_id': snapshot.id})

@scheduling_api_bp.route('/restore-snapshot/<int:snapshot_id>', methods=['POST'])
@login_required
def restore_snapshot(snapshot_id):
    """Restore schedule from snapshot"""
    snapshot = ScheduleSnapshot.query.get_or_404(snapshot_id)
    
    # Verify access
    if snapshot.project.company_id != current_user.company_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    schedule_data = json.loads(snapshot.snapshot_data)
    
    # Create a new snapshot of current state before restoring
    current_tasks = Task.query.filter_by(project_id=snapshot.project_id).all()
    current_deps = TaskDependency.query.join(Task).filter(Task.project_id == snapshot.project_id).all()
    
    current_data = {
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration,
            'progress': task.progress,
            'status': task.status,
            'phase_id': task.phase_id
        } for task in current_tasks]
    }
    
    backup_snapshot = ScheduleSnapshot()
    backup_snapshot.project_id = snapshot.project_id
    backup_snapshot.name = f"Auto-backup before restore {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    backup_snapshot.description = "Automatic backup created before schedule restore"
    backup_snapshot.snapshot_data = json.dumps(current_data)
    backup_snapshot.created_by_id = current_user.id
    db.session.add(backup_snapshot)
    
    # Restore task data
    for task_data in schedule_data['tasks']:
        task = Task.query.get(task_data['id'])
        if task:
            task.start_date = datetime.fromisoformat(task_data['start_date']).date() if task_data['start_date'] else None
            task.end_date = datetime.fromisoformat(task_data['end_date']).date() if task_data['end_date'] else None
            task.duration = task_data['duration']
            task.progress = task_data['progress']
            task.status = task_data['status']
            task.phase_id = task_data.get('phase_id')
    
    db.session.commit()
    
    return jsonify({'success': True, 'backup_snapshot_id': backup_snapshot.id})

@scheduling_api_bp.route('/update-pull-planning', methods=['POST'])
@login_required
def update_pull_planning():
    """Update pull planning status for tasks"""
    data = request.get_json()
    task_id = data.get('task_id')
    can_do = data.get('can_do')
    will_do = data.get('will_do') 
    did_do = data.get('did_do')
    constraints = data.get('constraints', [])
    
    task = Task.query.get_or_404(task_id)
    
    # Verify access
    if task.project.company_id != current_user.company_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Update pull planning fields
    if can_do is not None:
        task.can_do = can_do
    if will_do is not None:
        task.will_do = will_do
    if did_do is not None:
        task.did_do = did_do
    
    task.set_constraints_list(constraints)
    
    db.session.commit()
    
    return jsonify({'success': True})

def would_create_cycle(predecessor_id, successor_id):
    """Check if adding dependency would create circular dependency"""
    visited = set()
    rec_stack = set()
    
    def has_cycle(task_id):
        if task_id in rec_stack:
            return True
        if task_id in visited:
            return False
        
        visited.add(task_id)
        rec_stack.add(task_id)
        
        # Check all successors of current task
        successors = TaskDependency.query.filter_by(predecessor_id=task_id).all()
        for dep in successors:
            if has_cycle(dep.successor_id):
                return True
        
        rec_stack.remove(task_id)
        return False
    
    # Temporarily add the new dependency and check for cycles
    temp_dep = TaskDependency()
    temp_dep.predecessor_id = predecessor_id
    temp_dep.successor_id = successor_id
    
    # Check if adding this dependency creates a cycle
    return has_cycle(predecessor_id)