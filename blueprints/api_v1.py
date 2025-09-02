"""
RESTful API v1 for external system integration and mobile app support.
"""

from flask import Blueprint, request, jsonify, g
from flask_login import current_user
from functools import wraps
from datetime import datetime
import json

from app import db
from models import *

api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

def api_key_required(f):
    """Decorator to require API key authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        
        if not api_key:
            return jsonify({'error': 'API key required'}), 401
        
        # In a real implementation, validate API key against database
        # For now, accept any key that starts with 'bb_'
        if not api_key.startswith('bb_'):
            return jsonify({'error': 'Invalid API key'}), 401
        
        # Set user context (would be based on API key in real implementation)
        g.api_user = {'id': 1, 'company_id': 1, 'role': 'api'}
        
        return f(*args, **kwargs)
    return decorated_function

# Projects API

@api_v1.route('/projects', methods=['GET'])
@api_key_required
def get_projects():
    """Get all projects for the authenticated company."""
    company_id = g.api_user['company_id']
    projects = Project.query.filter_by(company_id=company_id).all()
    
    return jsonify({
        'projects': [{
            'id': p.id,
            'name': p.name,
            'description': p.description,
            'status': p.status,
            'start_date': p.start_date.isoformat() if p.start_date else None,
            'end_date': p.end_date.isoformat() if p.end_date else None,
            'progress': p.progress,
            'budget': p.budget,
            'created_at': p.created_at.isoformat()
        } for p in projects]
    })

@api_v1.route('/projects/<int:project_id>', methods=['GET'])
@api_key_required
def get_project(project_id):
    """Get a specific project with detailed information."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    # Get phases and tasks
    phases = Phase.query.filter_by(project_id=project_id).all()
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    return jsonify({
        'project': {
            'id': project.id,
            'name': project.name,
            'description': project.description,
            'status': project.status,
            'start_date': project.start_date.isoformat() if project.start_date else None,
            'end_date': project.end_date.isoformat() if project.end_date else None,
            'progress': project.progress,
            'budget': project.budget,
            'phases': [{
                'id': phase.id,
                'name': phase.name,
                'description': phase.description,
                'start_date': phase.start_date.isoformat() if phase.start_date else None,
                'end_date': phase.end_date.isoformat() if phase.end_date else None,
                'progress': phase.progress
            } for phase in phases],
            'tasks': [{
                'id': task.id,
                'name': task.name,
                'description': task.description,
                'phase_id': task.phase_id,
                'start_date': task.start_date.isoformat() if task.start_date else None,
                'end_date': task.end_date.isoformat() if task.end_date else None,
                'duration': task.duration,
                'progress': task.progress,
                'status': task.status,
                'priority': task.priority,
                'assignee': task.assignee,
                'estimated_cost': task.estimated_cost,
                'actual_cost': task.actual_cost
            } for task in tasks],
            'created_at': project.created_at.isoformat()
        }
    })

@api_v1.route('/projects', methods=['POST'])
@api_key_required
def create_project():
    """Create a new project."""
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Project name is required'}), 400
    
    project = Project()
    project.name = data['name']
    project.description = data.get('description', '')
    project.company_id = g.api_user['company_id']
    project.status = data.get('status', 'planning')
    project.budget = data.get('budget', 0.0)
    
    if 'start_date' in data:
        try:
            project.start_date = datetime.fromisoformat(data['start_date'])
        except ValueError:
            return jsonify({'error': 'Invalid start_date format. Use ISO 8601.'}), 400
    
    if 'end_date' in data:
        try:
            project.end_date = datetime.fromisoformat(data['end_date'])
        except ValueError:
            return jsonify({'error': 'Invalid end_date format. Use ISO 8601.'}), 400
    
    db.session.add(project)
    db.session.commit()
    
    return jsonify({
        'project': {
            'id': project.id,
            'name': project.name,
            'description': project.description,
            'status': project.status,
            'created_at': project.created_at.isoformat()
        }
    }), 201

# Tasks API

@api_v1.route('/projects/<int:project_id>/tasks', methods=['GET'])
@api_key_required
def get_tasks(project_id):
    """Get all tasks for a project."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    return jsonify({
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'description': task.description,
            'phase_id': task.phase_id,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration,
            'progress': task.progress,
            'status': task.status,
            'priority': task.priority,
            'assignee': task.assignee,
            'estimated_cost': task.estimated_cost,
            'actual_cost': task.actual_cost
        } for task in tasks]
    })

@api_v1.route('/projects/<int:project_id>/tasks', methods=['POST'])
@api_key_required
def create_task(project_id):
    """Create a new task."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Task name is required'}), 400
    
    task = Task()
    task.name = data['name']
    task.description = data.get('description', '')
    task.project_id = project_id
    task.phase_id = data.get('phase_id')
    task.duration = data.get('duration', 1)
    task.progress = data.get('progress', 0.0)
    task.status = data.get('status', 'not_started')
    task.priority = data.get('priority', 'medium')
    task.assignee = data.get('assignee', '')
    task.estimated_cost = data.get('estimated_cost', 0.0)
    
    if 'start_date' in data:
        try:
            task.start_date = datetime.fromisoformat(data['start_date'])
        except ValueError:
            return jsonify({'error': 'Invalid start_date format. Use ISO 8601.'}), 400
    
    if 'end_date' in data:
        try:
            task.end_date = datetime.fromisoformat(data['end_date'])
        except ValueError:
            return jsonify({'error': 'Invalid end_date format. Use ISO 8601.'}), 400
    
    db.session.add(task)
    db.session.commit()
    
    return jsonify({
        'task': {
            'id': task.id,
            'name': task.name,
            'description': task.description,
            'project_id': task.project_id,
            'phase_id': task.phase_id,
            'status': task.status,
            'created_at': task.created_at.isoformat() if hasattr(task, 'created_at') else None
        }
    }), 201

@api_v1.route('/tasks/<int:task_id>', methods=['PUT'])
@api_key_required
def update_task(task_id):
    """Update a task."""
    # Get task and verify access
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == g.api_user['company_id']
    ).first()
    
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    
    data = request.get_json()
    
    # Update fields
    if 'name' in data:
        task.name = data['name']
    if 'description' in data:
        task.description = data['description']
    if 'duration' in data:
        task.duration = data['duration']
    if 'progress' in data:
        task.progress = data['progress']
    if 'status' in data:
        task.status = data['status']
    if 'priority' in data:
        task.priority = data['priority']
    if 'assignee' in data:
        task.assignee = data['assignee']
    if 'actual_cost' in data:
        task.actual_cost = data['actual_cost']
    
    if 'start_date' in data:
        try:
            task.start_date = datetime.fromisoformat(data['start_date']) if data['start_date'] else None
        except ValueError:
            return jsonify({'error': 'Invalid start_date format. Use ISO 8601.'}), 400
    
    if 'end_date' in data:
        try:
            task.end_date = datetime.fromisoformat(data['end_date']) if data['end_date'] else None
        except ValueError:
            return jsonify({'error': 'Invalid end_date format. Use ISO 8601.'}), 400
    
    db.session.commit()
    
    return jsonify({
        'task': {
            'id': task.id,
            'name': task.name,
            'description': task.description,
            'progress': task.progress,
            'status': task.status,
            'updated_at': datetime.now().isoformat()
        }
    })

# Schedule Management API

@api_v1.route('/projects/<int:project_id>/schedule/critical-path', methods=['GET'])
@api_v1_required
def get_critical_path(project_id):
    """Get critical path analysis for a project."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    # This would implement the critical path calculation
    # For now, return a simplified response
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    # Simple critical path calculation (placeholder)
    critical_tasks = [task for task in tasks if task.duration and task.duration > 5]
    
    return jsonify({
        'critical_path': [{
            'id': task.id,
            'name': task.name,
            'duration': task.duration,
            'start_date': task.start_date.isoformat() if task.start_date else None,
            'end_date': task.end_date.isoformat() if task.end_date else None,
            'is_critical': True
        } for task in critical_tasks],
        'total_duration': sum(task.duration or 0 for task in critical_tasks)
    })

@api_v1.route('/projects/<int:project_id>/schedule/gantt-data', methods=['GET'])
@api_v1_required
def get_gantt_data(project_id):
    """Get Gantt chart data for a project."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project_id).all()
    
    return jsonify({
        'tasks': [{
            'id': task.id,
            'name': task.name,
            'start': task.start_date.isoformat() if task.start_date else None,
            'end': task.end_date.isoformat() if task.end_date else None,
            'duration': task.duration,
            'progress': task.progress,
            'status': task.status,
            'assignee': task.assignee
        } for task in tasks],
        'dependencies': [{
            'id': dep.id,
            'from': dep.predecessor_id,
            'to': dep.successor_id,
            'type': dep.dependency_type,
            'lag': dep.lag or 0
        } for dep in dependencies]
    })

# Resource Management API

@api_v1.route('/projects/<int:project_id>/resources', methods=['GET'])
@api_v1_required
def get_resources(project_id):
    """Get resource information for a project."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    # This would query actual resource tables
    # For now, return a sample response
    return jsonify({
        'resources': {
            'crews': [
                {
                    'id': 1,
                    'name': 'Construction Crew A',
                    'type': 'crew',
                    'capacity': 8,
                    'utilization': 85,
                    'cost_per_day': 2400
                }
            ],
            'equipment': [
                {
                    'id': 1,
                    'name': 'Excavator CAT 320',
                    'type': 'equipment',
                    'utilization': 70,
                    'rate_per_hour': 150
                }
            ],
            'materials': [
                {
                    'id': 1,
                    'name': 'Concrete',
                    'quantity': 500,
                    'unit': 'cubic yards',
                    'cost_per_unit': 120
                }
            ]
        }
    })

# Analytics API

@api_v1.route('/projects/<int:project_id>/analytics', methods=['GET'])
@api_v1_required
def get_analytics(project_id):
    """Get project analytics and metrics."""
    company_id = g.api_user['company_id']
    project = Project.query.filter_by(id=project_id, company_id=company_id).first()
    
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    # Calculate metrics
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t.status == 'completed'])
    in_progress_tasks = len([t for t in tasks if t.status == 'in_progress'])
    
    schedule_performance = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    
    total_estimated_cost = sum(task.estimated_cost or 0 for task in tasks)
    total_actual_cost = sum(task.actual_cost or 0 for task in tasks)
    budget_performance = ((total_estimated_cost - total_actual_cost) / total_estimated_cost * 100) if total_estimated_cost > 0 else 0
    
    return jsonify({
        'analytics': {
            'schedule_performance': round(schedule_performance, 1),
            'budget_performance': round(budget_performance, 1),
            'task_completion_rate': round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0,
            'total_tasks': total_tasks,
            'completed_tasks': completed_tasks,
            'in_progress_tasks': in_progress_tasks,
            'total_estimated_cost': total_estimated_cost,
            'total_actual_cost': total_actual_cost,
            'cost_variance': total_actual_cost - total_estimated_cost
        }
    })

# Health check endpoint

@api_v1.route('/health', methods=['GET'])
def health_check():
    """API health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'version': '1.0.0',
        'timestamp': datetime.now().isoformat()
    })

# Error handlers

@api_v1.errorhandler(404)
def not_found_error(error):
    return jsonify({'error': 'Resource not found'}), 404

@api_v1.errorhandler(400)
def bad_request_error(error):
    return jsonify({'error': 'Bad request'}), 400

@api_v1.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({'error': 'Internal server error'}), 500