"""
Background tasks for report generation and analytics processing.
"""
import json
import os
import tempfile
from datetime import datetime, date, timedelta
import pandas as pd

from celery_app import celery
from app import db
from models import Project, Task, Resource, Company, User, ScheduleSnapshot
from sqlalchemy import func, and_, or_


@celery.task(bind=True, name='tasks.reports.generate_project_health_report')
def generate_project_health_report(self, company_id, user_id):
    """Generate comprehensive project health report."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Gathering project data', 'progress': 10})
        
        # Get company projects
        projects = Project.query.filter_by(company_id=company_id).all()
        
        health_data = []
        overall_metrics = {
            'total_projects': len(projects),
            'active_projects': 0,
            'completed_projects': 0,
            'delayed_projects': 0,
            'total_budget': 0,
            'total_spent': 0
        }
        
        self.update_state(state='PROGRESS', meta={'stage': 'Analyzing project health', 'progress': 30})
        
        for i, project in enumerate(projects):
            # Update progress
            progress = 30 + (i / len(projects) * 50)
            self.update_state(state='PROGRESS', meta={
                'stage': f'Analyzing project {i+1}/{len(projects)}', 
                'progress': progress
            })
            
            health_metrics = calculate_project_health_metrics(project)
            health_data.append({
                'project_id': project.id,
                'project_name': project.name,
                'health_score': health_metrics['health_score'],
                'completion_percentage': health_metrics['completion_percentage'],
                'budget_variance': health_metrics['budget_variance'],
                'schedule_variance': health_metrics['schedule_variance'],
                'critical_issues': health_metrics['critical_issues']
            })
            
            # Update overall metrics
            if project.status == 'active':
                overall_metrics['active_projects'] += 1
            elif project.status == 'completed':
                overall_metrics['completed_projects'] += 1
                
            if health_metrics['health_score'] < 70:
                overall_metrics['delayed_projects'] += 1
                
            if project.budget:
                overall_metrics['total_budget'] += float(project.budget)
            
            # Calculate actual spending
            tasks = Task.query.filter_by(project_id=project.id).all()
            actual_spending = sum(float(task.actual_cost or 0) for task in tasks)
            overall_metrics['total_spent'] += actual_spending
        
        self.update_state(state='PROGRESS', meta={'stage': 'Generating report', 'progress': 90})
        
        # Generate report
        report_data = {
            'generated_at': datetime.now().isoformat(),
            'company_id': company_id,
            'overall_metrics': overall_metrics,
            'project_health_data': health_data,
            'alerts': generate_health_alerts(health_data)
        }
        
        # Save report to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'project_health_report_{timestamp}.json'
        report_path = os.path.join(tempfile.gettempdir(), filename)
        
        with open(report_path, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        return {
            'status': 'success',
            'report_path': report_path,
            'filename': filename,
            'overall_health_score': calculate_overall_health_score(health_data),
            'critical_alerts': len([alert for alert in report_data['alerts'] if alert['severity'] == 'high']),
            'message': 'Project health report generated successfully'
        }
        
    except Exception as e:
        raise Exception(f'Health report generation failed: {str(e)}')


@celery.task(bind=True, name='tasks.reports.generate_resource_utilization_report')
def generate_resource_utilization_report(self, company_id, user_id, date_range_days=30):
    """Generate resource utilization analysis report."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Collecting resource data', 'progress': 15})
        
        # Get company projects and resources
        projects = Project.query.filter_by(company_id=company_id).all()
        
        utilization_data = []
        date_cutoff = datetime.now() - timedelta(days=date_range_days)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Analyzing resource utilization', 'progress': 40})
        
        for project in projects:
            resources = Resource.query.filter_by(project_id=project.id).all()
            
            for resource in resources:
                # Calculate utilization metrics
                utilization_metrics = calculate_resource_utilization_metrics(resource, date_cutoff)
                
                utilization_data.append({
                    'resource_id': resource.id,
                    'resource_name': resource.name,
                    'resource_type': resource.resource_type,
                    'project_name': project.name,
                    'utilization_percentage': utilization_metrics['utilization_percentage'],
                    'total_hours': utilization_metrics['total_hours'],
                    'available_hours': utilization_metrics['available_hours'],
                    'cost_efficiency': utilization_metrics['cost_efficiency'],
                    'recommendations': utilization_metrics['recommendations']
                })
        
        self.update_state(state='PROGRESS', meta={'stage': 'Generating utilization report', 'progress': 80})
        
        # Create comprehensive report
        report_data = {
            'generated_at': datetime.now().isoformat(),
            'company_id': company_id,
            'analysis_period_days': date_range_days,
            'resource_utilization': utilization_data,
            'summary_metrics': calculate_utilization_summary(utilization_data),
            'optimization_recommendations': generate_utilization_recommendations(utilization_data)
        }
        
        # Save to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'resource_utilization_report_{timestamp}.json'
        report_path = os.path.join(tempfile.gettempdir(), filename)
        
        with open(report_path, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        return {
            'status': 'success',
            'report_path': report_path,
            'filename': filename,
            'average_utilization': report_data['summary_metrics']['average_utilization'],
            'underutilized_resources': report_data['summary_metrics']['underutilized_count'],
            'message': 'Resource utilization report generated successfully'
        }
        
    except Exception as e:
        raise Exception(f'Resource utilization report failed: {str(e)}')


@celery.task(bind=True, name='tasks.reports.generate_schedule_analytics')
def generate_schedule_analytics(self, project_id, user_id):
    """Generate detailed schedule performance analytics."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Analyzing schedule data', 'progress': 20})
        
        project = Project.query.get(project_id)
        if not project:
            raise Exception('Project not found')
        
        tasks = Task.query.filter_by(project_id=project_id).all()
        
        # Calculate schedule metrics
        schedule_metrics = {
            'total_tasks': len(tasks),
            'completed_tasks': len([t for t in tasks if t.status == 'completed']),
            'overdue_tasks': 0,
            'on_track_tasks': 0,
            'critical_path_analysis': [],
            'milestone_performance': [],
            'schedule_variance_analysis': []
        }
        
        self.update_state(state='PROGRESS', meta={'stage': 'Calculating schedule performance', 'progress': 50})
        
        # Analyze each task
        for task in tasks:
            # Check if task is overdue
            if task.end_date and task.end_date < date.today() and task.status != 'completed':
                schedule_metrics['overdue_tasks'] += 1
            elif task.status in ['in_progress', 'not_started'] and task.end_date and task.end_date >= date.today():
                schedule_metrics['on_track_tasks'] += 1
            
            # Calculate schedule variance
            if task.end_date and task.start_date:
                planned_duration = (task.end_date - task.start_date).days
                actual_duration = task.duration
                variance = ((actual_duration - planned_duration) / planned_duration * 100) if planned_duration > 0 else 0
                
                schedule_metrics['schedule_variance_analysis'].append({
                    'task_name': task.name,
                    'planned_duration': planned_duration,
                    'actual_duration': actual_duration,
                    'variance_percentage': variance
                })
        
        self.update_state(state='PROGRESS', meta={'stage': 'Generating recommendations', 'progress': 80})
        
        # Generate recommendations
        recommendations = []
        if schedule_metrics['overdue_tasks'] > 0:
            recommendations.append(f"Address {schedule_metrics['overdue_tasks']} overdue tasks")
        
        completion_rate = (schedule_metrics['completed_tasks'] / schedule_metrics['total_tasks'] * 100) if schedule_metrics['total_tasks'] > 0 else 0
        if completion_rate < 50:
            recommendations.append("Project completion rate is below 50% - consider resource reallocation")
        
        # Create final report
        analytics_report = {
            'generated_at': datetime.now().isoformat(),
            'project_id': project_id,
            'project_name': project.name,
            'schedule_metrics': schedule_metrics,
            'completion_rate': completion_rate,
            'recommendations': recommendations,
            'performance_indicators': {
                'schedule_health_score': calculate_schedule_health_score(schedule_metrics),
                'projected_completion': calculate_projected_completion(tasks),
                'risk_factors': identify_schedule_risks(tasks)
            }
        }
        
        # Save report
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'schedule_analytics_{project_id}_{timestamp}.json'
        report_path = os.path.join(tempfile.gettempdir(), filename)
        
        with open(report_path, 'w') as f:
            json.dump(analytics_report, f, indent=2)
        
        return {
            'status': 'success',
            'report_path': report_path,
            'filename': filename,
            'completion_rate': completion_rate,
            'overdue_tasks': schedule_metrics['overdue_tasks'],
            'health_score': analytics_report['performance_indicators']['schedule_health_score'],
            'message': 'Schedule analytics report generated successfully'
        }
        
    except Exception as e:
        raise Exception(f'Schedule analytics generation failed: {str(e)}')


# Helper functions
def calculate_project_health_metrics(project):
    """Calculate comprehensive health metrics for a project."""
    tasks = Task.query.filter_by(project_id=project.id).all()
    
    if not tasks:
        return {
            'health_score': 50,
            'completion_percentage': 0,
            'budget_variance': 0,
            'schedule_variance': 0,
            'critical_issues': []
        }
    
    # Calculate completion percentage
    completed_tasks = [t for t in tasks if t.status == 'completed']
    completion_percentage = len(completed_tasks) / len(tasks) * 100
    
    # Calculate budget variance
    total_budgeted = sum(float(task.budgeted_cost or 0) for task in tasks)
    total_actual = sum(float(task.actual_cost or 0) for task in tasks)
    budget_variance = ((total_actual - total_budgeted) / total_budgeted * 100) if total_budgeted > 0 else 0
    
    # Calculate schedule variance (simplified)
    overdue_tasks = 0
    for task in tasks:
        if task.end_date and task.end_date < date.today() and task.status != 'completed':
            overdue_tasks += 1
    
    schedule_variance = (overdue_tasks / len(tasks) * 100) if tasks else 0
    
    # Calculate health score
    health_score = 100
    health_score -= budget_variance if budget_variance > 0 else 0  # Reduce for over budget
    health_score -= schedule_variance  # Reduce for schedule delays
    health_score = max(0, min(100, health_score))
    
    # Identify critical issues
    critical_issues = []
    if budget_variance > 20:
        critical_issues.append('Budget overrun exceeds 20%')
    if schedule_variance > 15:
        critical_issues.append('Schedule delays affect more than 15% of tasks')
    if completion_percentage < 25 and project.status == 'active':
        critical_issues.append('Low completion rate for active project')
    
    return {
        'health_score': health_score,
        'completion_percentage': completion_percentage,
        'budget_variance': budget_variance,
        'schedule_variance': schedule_variance,
        'critical_issues': critical_issues
    }


def calculate_resource_utilization_metrics(resource, date_cutoff):
    """Calculate utilization metrics for a resource."""
    # Simplified calculation - in real implementation, you'd track actual time logs
    utilization_percentage = 75  # Default assumption
    total_hours = 160  # Monthly hours
    available_hours = 200
    
    # Cost efficiency calculation
    assignments = getattr(resource, 'assignments', [])
    cost_efficiency = len(assignments) * 10 if assignments else 50
    
    recommendations = []
    if utilization_percentage > 90:
        recommendations.append('Consider redistributing workload')
    elif utilization_percentage < 50:
        recommendations.append('Resource appears underutilized')
    
    return {
        'utilization_percentage': utilization_percentage,
        'total_hours': total_hours,
        'available_hours': available_hours,
        'cost_efficiency': cost_efficiency,
        'recommendations': recommendations
    }


def calculate_utilization_summary(utilization_data):
    """Calculate summary metrics for resource utilization."""
    if not utilization_data:
        return {'average_utilization': 0, 'underutilized_count': 0, 'overutilized_count': 0}
    
    utilizations = [r['utilization_percentage'] for r in utilization_data]
    average_utilization = sum(utilizations) / len(utilizations)
    
    underutilized = len([r for r in utilization_data if r['utilization_percentage'] < 50])
    overutilized = len([r for r in utilization_data if r['utilization_percentage'] > 90])
    
    return {
        'average_utilization': average_utilization,
        'underutilized_count': underutilized,
        'overutilized_count': overutilized,
        'total_resources': len(utilization_data)
    }


def generate_health_alerts(health_data):
    """Generate alerts based on project health data."""
    alerts = []
    
    for project_health in health_data:
        if project_health['health_score'] < 50:
            alerts.append({
                'type': 'critical_health',
                'severity': 'high',
                'project_id': project_health['project_id'],
                'message': f"Project '{project_health['project_name']}' has critical health issues"
            })
        elif project_health['budget_variance'] > 20:
            alerts.append({
                'type': 'budget_overrun',
                'severity': 'medium',
                'project_id': project_health['project_id'],
                'message': f"Project '{project_health['project_name']}' is over budget by {project_health['budget_variance']:.1f}%"
            })
    
    return alerts


def calculate_overall_health_score(health_data):
    """Calculate overall health score across all projects."""
    if not health_data:
        return 0
    
    scores = [p['health_score'] for p in health_data]
    return sum(scores) / len(scores)


def calculate_schedule_health_score(schedule_metrics):
    """Calculate schedule health score based on metrics."""
    base_score = 100
    
    if schedule_metrics['total_tasks'] == 0:
        return 50
    
    # Reduce score for overdue tasks
    overdue_penalty = (schedule_metrics['overdue_tasks'] / schedule_metrics['total_tasks']) * 30
    base_score -= overdue_penalty
    
    # Boost score for high completion rate
    completion_rate = (schedule_metrics['completed_tasks'] / schedule_metrics['total_tasks']) * 100
    if completion_rate > 80:
        base_score += 10
    elif completion_rate < 25:
        base_score -= 20
    
    return max(0, min(100, base_score))


def calculate_projected_completion(tasks):
    """Calculate projected completion date based on current progress."""
    remaining_tasks = [t for t in tasks if t.status != 'completed']
    
    if not remaining_tasks:
        return datetime.now().isoformat()
    
    # Simple projection based on average task duration
    avg_duration = sum(t.duration for t in tasks) / len(tasks) if tasks else 5
    estimated_days = len(remaining_tasks) * avg_duration
    
    projected_date = datetime.now() + timedelta(days=estimated_days)
    return projected_date.isoformat()


def identify_schedule_risks(tasks):
    """Identify potential schedule risks."""
    risks = []
    
    overdue_count = 0
    for task in tasks:
        if task.end_date and task.end_date < date.today() and task.status != 'completed':
            overdue_count += 1
    
    if overdue_count > 0:
        risks.append(f'{overdue_count} tasks are overdue')
    
    # Check for tasks with no end date
    no_end_date = len([t for t in tasks if not t.end_date])
    if no_end_date > 0:
        risks.append(f'{no_end_date} tasks lack end dates')
    
    return risks


def generate_utilization_recommendations(utilization_data):
    """Generate recommendations based on utilization analysis."""
    recommendations = []
    
    underutilized = [r for r in utilization_data if r['utilization_percentage'] < 50]
    if underutilized:
        recommendations.append(f'Reallocate work from {len(underutilized)} underutilized resources')
    
    overutilized = [r for r in utilization_data if r['utilization_percentage'] > 90]
    if overutilized:
        recommendations.append(f'Reduce workload for {len(overutilized)} overutilized resources')
    
    return recommendations