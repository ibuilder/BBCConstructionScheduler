"""
Advanced scheduling algorithms for construction project management
"""
import json
from datetime import datetime, timedelta
from collections import defaultdict, deque
import numpy as np
from typing import List, Dict, Tuple, Set


def calculate_critical_path(tasks, dependencies):
    """
    Calculate the critical path using CPM (Critical Path Method)
    Returns list of task IDs on the critical path
    """
    if not tasks:
        return []
    
    # Build task lookup and dependency graph
    task_lookup = {task.id: task for task in tasks}
    predecessors = defaultdict(list)
    successors = defaultdict(list)
    
    for dep in dependencies:
        predecessors[dep.successor_id].append(dep.predecessor_id)
        successors[dep.predecessor_id].append(dep.successor_id)
    
    # Initialize early start/finish times
    early_start = {}
    early_finish = {}
    late_start = {}
    late_finish = {}
    
    # Forward pass - calculate early start and finish times
    processed = set()
    queue = deque()
    
    # Find starting tasks (no predecessors)
    for task in tasks:
        if task.id not in predecessors or not predecessors[task.id]:
            queue.append(task.id)
            early_start[task.id] = 0
            early_finish[task.id] = task.duration or 1
    
    while queue:
        current_id = queue.popleft()
        if current_id in processed:
            continue
        processed.add(current_id)
        
        # Process successors
        for successor_id in successors[current_id]:
            if successor_id not in early_start:
                early_start[successor_id] = 0
                early_finish[successor_id] = 0
            
            # Calculate maximum early start based on all predecessors
            max_early_finish = 0
            all_preds_processed = True
            
            for pred_id in predecessors[successor_id]:
                if pred_id not in processed:
                    all_preds_processed = False
                    break
                max_early_finish = max(max_early_finish, early_finish[pred_id])
            
            if all_preds_processed:
                successor_task = task_lookup[successor_id]
                early_start[successor_id] = max_early_finish
                early_finish[successor_id] = max_early_finish + (successor_task.duration or 1)
                queue.append(successor_id)
    
    # Find project end time
    project_end = max(early_finish.values()) if early_finish else 0
    
    # Backward pass - calculate late start and finish times
    processed = set()
    queue = deque()
    
    # Find ending tasks (no successors)
    for task in tasks:
        if task.id not in successors or not successors[task.id]:
            queue.append(task.id)
            late_finish[task.id] = early_finish[task.id]
            late_start[task.id] = late_finish[task.id] - (task.duration or 1)
    
    while queue:
        current_id = queue.popleft()
        if current_id in processed:
            continue
        processed.add(current_id)
        
        # Process predecessors
        for predecessor_id in predecessors[current_id]:
            if predecessor_id not in late_finish:
                late_finish[predecessor_id] = float('inf')
                late_start[predecessor_id] = float('inf')
            
            # Calculate minimum late finish based on all successors
            min_late_start = float('inf')
            all_succs_processed = True
            
            for succ_id in successors[predecessor_id]:
                if succ_id not in processed:
                    all_succs_processed = False
                    break
                min_late_start = min(min_late_start, late_start[succ_id])
            
            if all_succs_processed:
                predecessor_task = task_lookup[predecessor_id]
                late_finish[predecessor_id] = min(late_finish[predecessor_id], min_late_start)
                late_start[predecessor_id] = late_finish[predecessor_id] - (predecessor_task.duration or 1)
                queue.append(predecessor_id)
    
    # Find critical path (tasks with zero slack)
    critical_path = []
    for task in tasks:
        task_id = task.id
        if (task_id in early_start and task_id in late_start and 
            abs(early_start[task_id] - late_start[task_id]) < 0.001):
            critical_path.append(task_id)
    
    return critical_path


def optimize_schedule(tasks, resources, constraints=None):
    """
    Optimize schedule using resource leveling and constraint satisfaction
    """
    optimization_results = {
        'optimized_tasks': [],
        'resource_utilization': {},
        'improvements': []
    }
    
    # Resource leveling algorithm
    resource_usage = defaultdict(lambda: defaultdict(float))
    
    for task in tasks:
        if not task.start_date or not task.end_date:
            continue
            
        current_date = task.start_date
        duration = (task.end_date - task.start_date).days + 1
        
        # Calculate daily resource requirements
        for assignment in task.resource_assignments:
            daily_usage = assignment.quantity / duration
            
            for day in range(duration):
                date_key = (current_date + timedelta(days=day)).isoformat()
                resource_usage[assignment.resource_id][date_key] += daily_usage
    
    # Identify resource conflicts and suggest optimizations
    for resource_id, daily_usage in resource_usage.items():
        max_usage = max(daily_usage.values()) if daily_usage else 0
        avg_usage = sum(daily_usage.values()) / len(daily_usage) if daily_usage else 0
        
        optimization_results['resource_utilization'][resource_id] = {
            'max_usage': max_usage,
            'avg_usage': avg_usage,
            'utilization_variance': max_usage - avg_usage
        }
        
        if max_usage > avg_usage * 1.5:  # High variance indicates leveling opportunity
            optimization_results['improvements'].append({
                'type': 'resource_leveling',
                'resource_id': resource_id,
                'suggestion': 'Consider redistributing workload to smooth resource usage'
            })
    
    return optimization_results


def generate_linear_schedule(repetitive_tasks):
    """
    Generate linear schedule data for repetitive construction activities
    """
    linear_data = {
        'activities': [],
        'locations': [],
        'timeline': [],
        'production_rates': {}
    }
    
    # Group tasks by activity type and location
    activity_groups = defaultdict(list)
    locations = set()
    
    for task in repetitive_tasks:
        activity_type = task.name.split(' - ')[0] if ' - ' in task.name else task.name
        activity_groups[activity_type].append(task)
        
        if hasattr(task, 'start_location') and hasattr(task, 'end_location'):
            locations.add(task.start_location)
            locations.add(task.end_location)
    
    sorted_locations = sorted(locations)
    linear_data['locations'] = sorted_locations
    
    # Generate time-location data for each activity
    for activity_name, tasks in activity_groups.items():
        activity_data = {
            'name': activity_name,
            'tasks': [],
            'production_line': []
        }
        
        for task in sorted(tasks, key=lambda t: t.start_location if hasattr(t, 'start_location') else 0):
            if not task.start_date or not task.end_date:
                continue
                
            start_loc = getattr(task, 'start_location', 0)
            end_loc = getattr(task, 'end_location', start_loc + 1)
            production_rate = getattr(task, 'production_rate', 1.0)
            
            # Calculate production line slope
            duration = (task.end_date - task.start_date).days + 1
            distance = abs(end_loc - start_loc)
            rate = distance / duration if duration > 0 else 0
            
            activity_data['tasks'].append({
                'id': task.id,
                'name': task.name,
                'start_date': task.start_date.isoformat(),
                'end_date': task.end_date.isoformat(),
                'start_location': start_loc,
                'end_location': end_loc,
                'production_rate': rate
            })
            
            # Generate production line points
            for day in range(duration):
                date = task.start_date + timedelta(days=day)
                location = start_loc + (rate * day)
                
                activity_data['production_line'].append({
                    'date': date.isoformat(),
                    'location': location,
                    'progress': (day / duration) * 100
                })
        
        linear_data['activities'].append(activity_data)
        linear_data['production_rates'][activity_name] = sum(task.production_rate for task in tasks if hasattr(task, 'production_rate')) / len(tasks)
    
    return linear_data


def analyze_schedule_conflicts(tasks, dependencies):
    """
    Analyze schedule for conflicts and constraint violations
    """
    conflicts = []
    
    # Check for dependency violations
    for dep in dependencies:
        predecessor = next((t for t in tasks if t.id == dep.predecessor_id), None)
        successor = next((t for t in tasks if t.id == dep.successor_id), None)
        
        if not predecessor or not successor:
            continue
            
        if not predecessor.end_date or not successor.start_date:
            continue
        
        # Check if successor starts before predecessor finishes
        lag_days = getattr(dep, 'lag', 0)
        required_start = predecessor.end_date + timedelta(days=lag_days + 1)
        
        if successor.start_date < required_start:
            conflicts.append({
                'type': 'dependency_violation',
                'predecessor_task': predecessor.name,
                'successor_task': successor.name,
                'violation_days': (required_start - successor.start_date).days,
                'severity': 'high'
            })
    
    # Check for resource over-allocation
    resource_conflicts = analyze_resource_conflicts(tasks)
    conflicts.extend(resource_conflicts)
    
    return conflicts


def analyze_resource_conflicts(tasks):
    """
    Analyze resource over-allocation conflicts
    """
    conflicts = []
    resource_schedule = defaultdict(lambda: defaultdict(float))
    
    # Build resource usage schedule
    for task in tasks:
        if not task.start_date or not task.end_date:
            continue
            
        duration = (task.end_date - task.start_date).days + 1
        
        for assignment in task.resource_assignments:
            resource_id = assignment.resource_id
            daily_usage = assignment.quantity / duration
            
            current_date = task.start_date
            for day in range(duration):
                date_key = (current_date + timedelta(days=day)).isoformat()
                resource_schedule[resource_id][date_key] += daily_usage
                current_date += timedelta(days=1)
    
    # Check for over-allocation
    for resource_id, schedule in resource_schedule.items():
        # Assume resource availability is stored in Resource.availability
        # For now, use a default availability of 1.0
        max_availability = 1.0
        
        for date, usage in schedule.items():
            if usage > max_availability:
                conflicts.append({
                    'type': 'resource_over_allocation',
                    'resource_id': resource_id,
                    'date': date,
                    'required': usage,
                    'available': max_availability,
                    'severity': 'medium' if usage < max_availability * 1.5 else 'high'
                })
    
    return conflicts


def calculate_project_metrics(tasks, dependencies):
    """
    Calculate comprehensive project metrics
    """
    if not tasks:
        return {}
    
    # Basic metrics
    total_tasks = len(tasks)
    completed_tasks = sum(1 for task in tasks if task.status == 'completed')
    in_progress_tasks = sum(1 for task in tasks if task.status == 'in_progress')
    
    # Date metrics
    project_start = min(task.start_date for task in tasks if task.start_date)
    project_end = max(task.end_date for task in tasks if task.end_date)
    project_duration = (project_end - project_start).days + 1 if project_start and project_end else 0
    
    # Progress metrics
    total_progress = sum(task.progress for task in tasks)
    avg_progress = total_progress / total_tasks if total_tasks > 0 else 0
    
    # Critical path metrics
    critical_path = calculate_critical_path(tasks, dependencies)
    critical_tasks_count = len(critical_path)
    
    # Cost metrics
    total_budgeted = sum(task.budgeted_cost for task in tasks if task.budgeted_cost)
    total_actual = sum(task.actual_cost for task in tasks if task.actual_cost)
    cost_variance = total_actual - total_budgeted
    
    return {
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'in_progress_tasks': in_progress_tasks,
        'completion_percentage': (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0,
        'project_duration': project_duration,
        'average_progress': avg_progress,
        'critical_path_length': critical_tasks_count,
        'total_budgeted_cost': float(total_budgeted),
        'total_actual_cost': float(total_actual),
        'cost_variance': float(cost_variance),
        'cost_performance_index': float(total_budgeted / total_actual) if total_actual > 0 else 1.0,
        'schedule_performance_index': avg_progress / 100.0 if avg_progress > 0 else 0.0
    }