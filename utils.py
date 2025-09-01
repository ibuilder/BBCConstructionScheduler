import json
from datetime import datetime
from models import Task, Resource, ResourceAssignment, Phase

def calculate_task_costs(task):
    """Calculate total cost for a task based on resource assignments"""
    total_cost = 0.0
    
    for assignment in task.resource_assignments:
        resource = assignment.resource
        quantity = assignment.quantity
        
        if resource.resource_type == 'crew' and resource.hourly_rate:
            # For crews, calculate based on hourly rate and duration
            hours = task.duration * 8  # Assume 8 hours per day
            cost = float(resource.hourly_rate) * hours * quantity
        else:
            # For materials and equipment, use cost per unit
            cost = float(resource.cost_per_unit) * quantity
        
        assignment.cost = cost
        total_cost += cost
    
    task.actual_cost = total_cost
    return total_cost

def create_schedule_snapshot(project_id):
    """Create a snapshot of the current project schedule"""
    tasks = Task.query.filter_by(project_id=project_id).all()
    phases = Phase.query.filter_by(project_id=project_id).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    snapshot_data = {
        'timestamp': datetime.utcnow().isoformat(),
        'tasks': [],
        'phases': [],
        'resources': []
    }
    
    # Capture task data
    for task in tasks:
        task_data = {
            'id': task.id,
            'name': task.name,
            'start_date': task.start_date.isoformat(),
            'end_date': task.end_date.isoformat(),
            'duration': task.duration,
            'progress': float(task.progress),
            'status': task.status,
            'priority': task.priority,
            'budgeted_cost': float(task.budgeted_cost),
            'actual_cost': float(task.actual_cost),
            'can_do': task.can_do,
            'will_do': task.will_do,
            'did_do': task.did_do,
            'constraints': task.constraints
        }
        snapshot_data['tasks'].append(task_data)
    
    # Capture phase data
    for phase in phases:
        phase_data = {
            'id': phase.id,
            'name': phase.name,
            'start_date': phase.start_date.isoformat(),
            'end_date': phase.end_date.isoformat(),
            'start_location': float(phase.start_location),
            'end_location': float(phase.end_location)
        }
        snapshot_data['phases'].append(phase_data)
    
    # Capture resource data
    for resource in resources:
        resource_data = {
            'id': resource.id,
            'name': resource.name,
            'resource_type': resource.resource_type,
            'cost_per_unit': float(resource.cost_per_unit),
            'availability': resource.availability
        }
        snapshot_data['resources'].append(resource_data)
    
    return snapshot_data

def restore_schedule_snapshot(project_id, snapshot_data):
    """Restore a project schedule from a snapshot"""
    # This is a simplified version - in production, you'd want more sophisticated handling
    # of which fields to restore and conflict resolution
    
    data = json.loads(snapshot_data) if isinstance(snapshot_data, str) else snapshot_data
    
    # Update tasks
    for task_data in data.get('tasks', []):
        task = Task.query.get(task_data['id'])
        if task and task.project_id == project_id:
            task.progress = task_data.get('progress', task.progress)
            task.status = task_data.get('status', task.status)
            task.actual_cost = task_data.get('actual_cost', task.actual_cost)
            task.can_do = task_data.get('can_do', task.can_do)
            task.will_do = task_data.get('will_do', task.will_do)
            task.did_do = task_data.get('did_do', task.did_do)
    
    return True

def get_critical_path(project_id):
    """Calculate critical path for a project (simplified algorithm)"""
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date.asc()).all()
    
    # This is a simplified critical path calculation
    # In production, you'd implement a proper CPM algorithm
    critical_tasks = []
    
    for task in tasks:
        # A task is critical if it has no slack time
        # For now, we'll mark tasks that are on the longest path
        if task.status in ['not_started', 'in_progress']:
            critical_tasks.append(task.id)
    
    return critical_tasks

def calculate_project_health_score(project):
    """Calculate a health score for the project based on various metrics"""
    tasks = Task.query.filter_by(project_id=project.id).all()
    
    if not tasks:
        return 100
    
    score = 100
    total_tasks = len(tasks)
    
    # Deduct points for overdue tasks
    overdue_tasks = [t for t in tasks if t.end_date < datetime.now().date() and t.status != 'completed']
    if overdue_tasks:
        score -= (len(overdue_tasks) / total_tasks) * 30
    
    # Deduct points for tasks with constraints
    constraint_tasks = [t for t in tasks if not t.can_do]
    if constraint_tasks:
        score -= (len(constraint_tasks) / total_tasks) * 20
    
    # Add points for good progress
    completed_tasks = [t for t in tasks if t.status == 'completed']
    if completed_tasks:
        score += (len(completed_tasks) / total_tasks) * 10
    
    return max(0, min(100, score))
