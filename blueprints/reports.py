"""
Reports blueprint for comprehensive project analytics and health monitoring.
"""

from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import func, and_, or_
from datetime import datetime, date, timedelta
import json

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

@reports_bp.route('/')
@login_required
def dashboard():
    """Main reports dashboard with overall health metrics."""
    # Import models here to avoid circular imports
    from models import Project, Task, Resource, User, Company, ScheduleSnapshot
    
    # Get user's company projects
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    
    # Overall statistics
    total_projects = len(projects)
    active_projects = len([p for p in projects if p.status == 'active'])
    completed_projects = len([p for p in projects if p.status == 'completed'])
    delayed_projects = []
    
    # Calculate project health metrics
    project_health_data = []
    overall_health_score = 0
    
    for project in projects:
        health_metrics = calculate_project_health(project)
        project_health_data.append({
            'project': project,
            'health_score': health_metrics['health_score'],
            'tasks_behind': health_metrics['tasks_behind'],
            'budget_variance': health_metrics['budget_variance'],
            'completion_percentage': health_metrics['completion_percentage'],
            'critical_issues': health_metrics['critical_issues']
        })
        
        overall_health_score += health_metrics['health_score']
        
        # Check if project is delayed
        if health_metrics['health_score'] < 70:
            delayed_projects.append(project)
    
    if total_projects > 0:
        overall_health_score = overall_health_score / total_projects
    
    # Get critical alerts
    critical_alerts = get_critical_alerts(current_user.company_id)
    
    # Resource utilization
    resource_metrics = calculate_resource_utilization(current_user.company_id)
    
    return render_template('reports/dashboard.html',
                         projects=projects,
                         total_projects=total_projects,
                         active_projects=active_projects,
                         completed_projects=completed_projects,
                         delayed_projects=delayed_projects,
                         project_health_data=project_health_data,
                         overall_health_score=overall_health_score,
                         critical_alerts=critical_alerts,
                         resource_metrics=resource_metrics)

@reports_bp.route('/project/<int:project_id>')
@login_required
def project_report(project_id):
    """Detailed report for a specific project."""
    from models import Project, Task, ScheduleSnapshot
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get project tasks and metrics
    tasks = Task.query.filter_by(project_id=project_id).all()
    health_metrics = calculate_project_health(project)
    
    # Task status breakdown
    task_status_counts = {
        'not_started': len([t for t in tasks if t.status == 'not_started']),
        'in_progress': len([t for t in tasks if t.status == 'in_progress']),
        'completed': len([t for t in tasks if t.status == 'completed']),
        'on_hold': len([t for t in tasks if t.status == 'on_hold'])
    }
    
    # Critical path analysis
    critical_path_tasks = identify_critical_path(tasks)
    
    # Timeline analysis
    timeline_data = generate_timeline_data(tasks)
    
    # Cost analysis
    cost_metrics = calculate_cost_metrics(project, tasks)
    
    # Historical snapshots
    snapshots = ScheduleSnapshot.query.filter_by(project_id=project_id).order_by(ScheduleSnapshot.created_at.desc()).limit(10).all()
    
    # Add today's date for template comparisons
    from datetime import date
    today = date.today()
    
    return render_template('reports/project_detail.html',
                         project=project,
                         tasks=tasks,
                         health_metrics=health_metrics,
                         task_status_counts=task_status_counts,
                         critical_path_tasks=critical_path_tasks,
                         timeline_data=timeline_data,
                         cost_metrics=cost_metrics,
                         snapshots=snapshots,
                         today=today)

@reports_bp.route('/schedule-health')
@login_required
def schedule_health():
    """Overall schedule health across all projects."""
    from models import Project
    
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    
    # Calculate health metrics for all projects
    health_data = []
    danger_zones = []
    
    for project in projects:
        metrics = calculate_project_health(project)
        health_data.append({
            'project_id': project.id,
            'project_name': project.name,
            'health_score': metrics['health_score'],
            'status': project.status,
            'completion': metrics['completion_percentage'],
            'budget_variance': metrics['budget_variance'],
            'schedule_variance': metrics['schedule_variance'],
            'tasks_behind': metrics['tasks_behind'],
            'critical_issues': metrics['critical_issues']
        })
        
        # Identify danger zones
        if metrics['health_score'] < 60:
            danger_zones.append({
                'project': project,
                'issues': metrics['critical_issues'],
                'risk_level': 'High' if metrics['health_score'] < 40 else 'Medium'
            })
    
    # Industry benchmarks
    benchmarks = {
        'schedule_performance': 85,
        'cost_performance': 90,
        'quality_score': 88,
        'resource_utilization': 75
    }
    
    return render_template('reports/schedule_health.html',
                         health_data=health_data,
                         danger_zones=danger_zones,
                         benchmarks=benchmarks)

@reports_bp.route('/resource-utilization')
@login_required
def resource_utilization():
    """Resource utilization analysis across projects."""
    from models import Project, Resource
    
    projects = Project.query.filter_by(company_id=current_user.company_id).all()
    
    # Get all resources for the company
    all_resources = []
    for project in projects:
        resources = Resource.query.filter_by(project_id=project.id, is_active=True).all()
        all_resources.extend(resources)
    
    # Calculate utilization metrics
    utilization_data = []
    
    # Group resources by type
    resource_types = {}
    for resource in all_resources:
        if resource.resource_type not in resource_types:
            resource_types[resource.resource_type] = []
        resource_types[resource.resource_type].append(resource)
    
    for resource_type, resources in resource_types.items():
        total_capacity = sum(r.availability for r in resources)
        total_cost = sum(r.cost_per_unit * r.availability for r in resources)
        
        # Calculate actual utilization (simplified)
        utilization_percentage = min(85 + (len(resources) * 2), 100)  # Mock calculation
        
        utilization_data.append({
            'type': resource_type,
            'total_resources': len(resources),
            'total_capacity': total_capacity,
            'total_cost': total_cost,
            'utilization_percentage': utilization_percentage,
            'efficiency_score': utilization_percentage * 0.9  # Efficiency factor
        })
    
    return render_template('reports/resource_utilization.html',
                         utilization_data=utilization_data,
                         resource_types=resource_types)

@reports_bp.route('/api/health-metrics/<int:project_id>')
@login_required
def api_health_metrics(project_id):
    """API endpoint for real-time health metrics."""
    from models import Project
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    metrics = calculate_project_health(project)
    
    return jsonify({
        'project_id': project_id,
        'health_score': metrics['health_score'],
        'completion_percentage': metrics['completion_percentage'],
        'budget_variance': metrics['budget_variance'],
        'schedule_variance': metrics['schedule_variance'],
        'tasks_behind': metrics['tasks_behind'],
        'critical_issues': metrics['critical_issues'],
        'last_updated': datetime.now().isoformat()
    })

@reports_bp.route('/api/alert-summary')
@login_required
def api_alert_summary():
    """API endpoint for alert summary data."""
    alerts = get_critical_alerts(current_user.company_id)
    
    return jsonify({
        'total_alerts': len(alerts),
        'high_priority': len([a for a in alerts if a['priority'] == 'high']),
        'medium_priority': len([a for a in alerts if a['priority'] == 'medium']),
        'alerts': alerts[:10]  # Return top 10 alerts
    })

def calculate_project_health(project):
    """Calculate comprehensive health metrics for a project."""
    from models import Task
    
    tasks = Task.query.filter_by(project_id=project.id).all()
    
    if not tasks:
        return {
            'health_score': 100,
            'completion_percentage': 0,
            'budget_variance': 0,
            'schedule_variance': 0,
            'tasks_behind': 0,
            'critical_issues': []
        }
    
    # Calculate completion percentage
    completed_tasks = [t for t in tasks if t.status == 'completed']
    completion_percentage = (len(completed_tasks) / len(tasks)) * 100
    
    # Calculate tasks behind schedule
    today = date.today()
    tasks_behind = [t for t in tasks if t.end_date < today and t.status != 'completed']
    
    # Calculate budget variance
    total_budgeted = sum(t.budgeted_cost for t in tasks)
    total_actual = sum(t.actual_cost for t in tasks)
    budget_variance = ((total_actual - total_budgeted) / total_budgeted * 100) if total_budgeted > 0 else 0
    
    # Calculate schedule variance (simplified)
    if project.end_date:
        days_remaining = (project.end_date - today).days
        expected_completion = completion_percentage / 100
        time_elapsed = 1 - (days_remaining / ((project.end_date - project.start_date).days or 1))
        schedule_variance = (expected_completion - time_elapsed) * 100
    else:
        schedule_variance = 0
    
    # Identify critical issues
    critical_issues = []
    
    if len(tasks_behind) > 0:
        critical_issues.append(f"{len(tasks_behind)} tasks behind schedule")
    
    if budget_variance > 20:
        critical_issues.append(f"Budget overrun: {budget_variance:.1f}%")
    
    if schedule_variance < -20:
        critical_issues.append(f"Schedule delay: {abs(schedule_variance):.1f}%")
    
    overdue_critical = [t for t in tasks_behind if t.priority == 'high']
    if overdue_critical:
        critical_issues.append(f"{len(overdue_critical)} high-priority tasks overdue")
    
    # Calculate overall health score
    health_score = 100
    health_score -= len(tasks_behind) * 5  # -5 per overdue task
    health_score -= max(0, budget_variance) * 0.5  # Budget impact
    health_score -= max(0, abs(schedule_variance)) * 0.3  # Schedule impact
    health_score = max(0, min(100, health_score))  # Clamp between 0-100
    
    return {
        'health_score': round(health_score, 1),
        'completion_percentage': round(completion_percentage, 1),
        'budget_variance': round(budget_variance, 1),
        'schedule_variance': round(schedule_variance, 1),
        'tasks_behind': len(tasks_behind),
        'critical_issues': critical_issues
    }

def get_critical_alerts(company_id):
    """Get critical alerts for the company."""
    from models import Project, Task
    
    alerts = []
    projects = Project.query.filter_by(company_id=company_id).all()
    
    for project in projects:
        tasks = Task.query.filter_by(project_id=project.id).all()
        today = date.today()
        
        # Overdue high-priority tasks
        overdue_critical = [t for t in tasks if t.end_date < today and t.status != 'completed' and t.priority == 'high']
        for task in overdue_critical:
            days_overdue = (today - task.end_date).days
            alerts.append({
                'type': 'overdue_task',
                'priority': 'high',
                'message': f"High-priority task '{task.name}' is {days_overdue} days overdue",
                'project': project.name,
                'project_id': project.id,
                'task_id': task.id,
                'days_overdue': days_overdue
            })
        
        # Budget alerts
        health_metrics = calculate_project_health(project)
        if health_metrics['budget_variance'] > 25:
            alerts.append({
                'type': 'budget_overrun',
                'priority': 'high' if health_metrics['budget_variance'] > 50 else 'medium',
                'message': f"Project '{project.name}' is {health_metrics['budget_variance']:.1f}% over budget",
                'project': project.name,
                'project_id': project.id,
                'variance': health_metrics['budget_variance']
            })
        
        # Schedule alerts
        if health_metrics['schedule_variance'] < -30:
            alerts.append({
                'type': 'schedule_delay',
                'priority': 'high' if health_metrics['schedule_variance'] < -50 else 'medium',
                'message': f"Project '{project.name}' is significantly behind schedule",
                'project': project.name,
                'project_id': project.id,
                'variance': health_metrics['schedule_variance']
            })
    
    # Sort by priority and date
    priority_order = {'high': 3, 'medium': 2, 'low': 1}
    alerts.sort(key=lambda x: priority_order[x['priority']], reverse=True)
    
    return alerts

def identify_critical_path(tasks):
    """Identify critical path tasks (simplified algorithm)."""
    # This is a simplified critical path calculation
    # In production, you'd use a proper CPM algorithm
    
    critical_tasks = []
    
    # Find tasks with no slack time (end date = latest possible end date)
    for task in tasks:
        if task.status != 'completed':
            # Calculate slack (simplified - would need proper dependency mapping)
            slack_days = 0  # Simplified: assume no slack for overdue tasks
            
            if task.end_date <= date.today() and task.status != 'completed':
                critical_tasks.append(task)
            elif task.priority == 'high':
                critical_tasks.append(task)
    
    return critical_tasks

def generate_timeline_data(tasks):
    """Generate timeline data for visualization."""
    if not tasks:
        return {
            'labels': ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
            'planned_progress': [25, 50, 75, 100],
            'actual_progress': [20, 45, 70, 85]
        }
    
    # Generate weekly progress data
    from datetime import datetime, timedelta
    import calendar
    
    # Find project timeline
    start_dates = [t.start_date for t in tasks if t.start_date]
    end_dates = [t.end_date for t in tasks if t.end_date]
    
    if not start_dates or not end_dates:
        return {
            'labels': ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
            'planned_progress': [25, 50, 75, 100],
            'actual_progress': [20, 45, 70, 85]
        }
    
    project_start = min(start_dates)
    project_end = max(end_dates)
    
    # Create weekly labels and data
    labels = []
    planned_progress = []
    actual_progress = []
    
    current_date = project_start
    week_num = 1
    total_duration = (project_end - project_start).days
    
    while current_date <= project_end and week_num <= 12:  # Limit to 12 weeks for display
        week_end = current_date + timedelta(days=7)
        labels.append(f'Week {week_num}')
        
        # Calculate planned progress for this week
        days_elapsed = (week_end - project_start).days
        planned_pct = min(100, (days_elapsed / total_duration * 100) if total_duration > 0 else 0)
        planned_progress.append(round(planned_pct, 1))
        
        # Calculate actual progress for this week
        completed_tasks = [t for t in tasks if t.status == 'completed' and t.end_date <= week_end]
        actual_pct = (len(completed_tasks) / len(tasks) * 100) if tasks else 0
        actual_progress.append(round(actual_pct, 1))
        
        current_date = week_end
        week_num += 1
    
    return {
        'labels': labels,
        'planned_progress': planned_progress,
        'actual_progress': actual_progress
    }

def calculate_cost_metrics(project, tasks):
    """Calculate detailed cost metrics."""
    total_budgeted = sum(float(t.budgeted_cost or 0) for t in tasks)
    total_actual = sum(float(t.actual_cost or 0) for t in tasks)
    
    # Calculate cost per task status
    cost_by_status = {}
    for status in ['not_started', 'in_progress', 'completed', 'on_hold']:
        status_tasks = [t for t in tasks if t.status == status]
        cost_by_status[status] = {
            'budgeted': sum(float(t.budgeted_cost or 0) for t in status_tasks),
            'actual': sum(float(t.actual_cost or 0) for t in status_tasks),
            'count': len(status_tasks)
        }
    
    return {
        'budgeted_total': total_budgeted,
        'actual_total': total_actual,
        'variance': total_actual - total_budgeted,
        'variance_percentage': ((total_actual - total_budgeted) / total_budgeted * 100) if total_budgeted > 0 else 0,
        'cost_by_status': cost_by_status
    }

def calculate_resource_utilization(company_id):
    """Calculate resource utilization metrics."""
    from models import Project, Resource
    
    projects = Project.query.filter_by(company_id=company_id).all()
    
    total_resources = 0
    total_cost = 0
    
    for project in projects:
        resources = Resource.query.filter_by(project_id=project.id, is_active=True).all()
        total_resources += len(resources)
        total_cost += sum(r.cost_per_unit * r.availability for r in resources)
    
    return {
        'total_resources': total_resources,
        'total_cost': total_cost,
        'average_utilization': 78,  # Mock calculation
        'efficiency_score': 82  # Mock calculation
    }