"""
Report service for optimized project health analytics and dashboard generation.
"""

from datetime import datetime, date, timedelta
from sqlalchemy import func, and_, or_
from typing import List, Dict, Any, Optional
import json

from app import db
from models import Project, Task, Resource, User, Company, ScheduleSnapshot


class ReportService:
    """Service class for optimized reporting and analytics operations."""
    
    def __init__(self, company_id: int):
        self.company_id = company_id
        self._project_cache = {}
        self._health_cache = {}
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get optimized dashboard data with minimal database queries."""
        # Single query to get all projects with task counts
        projects_data = self._get_projects_with_statistics()
        
        # Calculate metrics from single query result
        dashboard_data = {
            'total_projects': len(projects_data),
            'active_projects': sum(1 for p in projects_data if p['status'] == 'active'),
            'completed_projects': sum(1 for p in projects_data if p['status'] == 'completed'),
            'projects': projects_data,
            'overall_health_score': self._calculate_overall_health(projects_data),
            'critical_alerts': self._get_critical_alerts(),
            'resource_metrics': self._get_resource_utilization()
        }
        
        return dashboard_data
    
    def _get_projects_with_statistics(self) -> List[Dict[str, Any]]:
        """Get projects with task statistics in single optimized query."""
        from sqlalchemy import text
        
        query = text("""
            SELECT 
                p.id, p.name, p.project_number, p.start_date, p.end_date,
                p.budget, p.status, p.location, p.client_name,
                COUNT(DISTINCT t.id) as task_count,
                COUNT(DISTINCT CASE WHEN t.status = 'completed' THEN t.id END) as completed_tasks,
                COUNT(DISTINCT CASE WHEN t.status = 'in_progress' THEN t.id END) as in_progress_tasks,
                COUNT(DISTINCT CASE WHEN t.status = 'not_started' THEN t.id END) as not_started_tasks,
                COUNT(DISTINCT CASE WHEN t.status = 'on_hold' THEN t.id END) as on_hold_tasks,
                COALESCE(AVG(t.progress), 0) as avg_progress,
                SUM(COALESCE(t.budgeted_cost, 0)) as total_budgeted_cost,
                SUM(COALESCE(t.actual_cost, 0)) as total_actual_cost,
                COUNT(DISTINCT CASE WHEN t.end_date < CURRENT_DATE AND t.status != 'completed' THEN t.id END) as overdue_tasks
            FROM projects p
            LEFT JOIN phases ph ON ph.project_id = p.id
            LEFT JOIN tasks t ON t.phase_id = ph.id
            WHERE p.company_id = :company_id
            GROUP BY p.id, p.name, p.project_number, p.start_date, p.end_date,
                     p.budget, p.status, p.location, p.client_name
            ORDER BY p.created_at DESC
        """)
        
        result = db.session.execute(query, {'company_id': self.company_id})
        return [dict(row._mapping) for row in result]
    
    def calculate_project_health_optimized(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate project health metrics from pre-loaded data."""
        task_count = project_data.get('task_count', 0)
        completed_tasks = project_data.get('completed_tasks', 0)
        overdue_tasks = project_data.get('overdue_tasks', 0)
        total_budgeted = float(project_data.get('total_budgeted_cost', 0))
        total_actual = float(project_data.get('total_actual_cost', 0))
        
        # Calculate completion percentage
        completion_percentage = (completed_tasks / task_count * 100) if task_count > 0 else 0
        
        # Calculate budget variance
        budget_variance = ((total_actual - total_budgeted) / total_budgeted * 100) if total_budgeted > 0 else 0
        
        # Calculate schedule variance based on project timeline
        schedule_variance = self._calculate_schedule_variance(project_data)
        
        # Generate critical issues
        critical_issues = []
        if overdue_tasks > 0:
            critical_issues.append(f"{overdue_tasks} tasks behind schedule")
        if budget_variance > 20:
            critical_issues.append(f"Budget overrun: {budget_variance:.1f}%")
        if schedule_variance < -20:
            critical_issues.append(f"Schedule delay: {abs(schedule_variance):.1f}%")
        
        # Calculate health score
        health_score = 100
        health_score -= overdue_tasks * 5  # -5 per overdue task
        health_score -= max(0, budget_variance) * 0.5  # Budget impact
        health_score -= max(0, abs(schedule_variance)) * 0.3  # Schedule impact
        health_score = max(0, min(100, health_score))
        
        return {
            'health_score': round(health_score, 1),
            'completion_percentage': round(completion_percentage, 1),
            'budget_variance': round(budget_variance, 1),
            'schedule_variance': round(schedule_variance, 1),
            'tasks_behind': overdue_tasks,
            'critical_issues': critical_issues
        }
    
    def _calculate_schedule_variance(self, project_data: Dict[str, Any]) -> float:
        """Calculate schedule variance based on project timeline."""
        start_date = project_data.get('start_date')
        end_date = project_data.get('end_date')
        completion_pct = project_data.get('avg_progress', 0)
        
        if not start_date or not end_date:
            return 0
        
        today = date.today()
        total_duration = (end_date - start_date).days
        elapsed_days = (today - start_date).days
        
        if total_duration <= 0:
            return 0
            
        expected_progress = (elapsed_days / total_duration) * 100
        actual_progress = float(completion_pct)
        
        return actual_progress - expected_progress
    
    def _calculate_overall_health(self, projects_data: List[Dict[str, Any]]) -> float:
        """Calculate overall health score from project data."""
        if not projects_data:
            return 0
        
        total_score = 0
        for project in projects_data:
            health_metrics = self.calculate_project_health_optimized(project)
            total_score += health_metrics['health_score']
        
        return round(total_score / len(projects_data), 1)
    
    def _get_critical_alerts(self) -> List[Dict[str, Any]]:
        """Get critical alerts with single optimized query."""
        from sqlalchemy import text
        
        query = text("""
            SELECT 
                p.id as project_id, p.name as project_name,
                t.id as task_id, t.name as task_name, t.priority,
                t.end_date, t.status,
                (CURRENT_DATE - t.end_date) as days_overdue
            FROM projects p
            JOIN phases ph ON ph.project_id = p.id
            JOIN tasks t ON t.phase_id = ph.id
            WHERE p.company_id = :company_id
                AND t.end_date < CURRENT_DATE 
                AND t.status != 'completed'
                AND t.priority = 'high'
            ORDER BY days_overdue DESC
            LIMIT 20
        """)
        
        result = db.session.execute(query, {'company_id': self.company_id})
        alerts = []
        
        for row in result:
            alerts.append({
                'type': 'overdue_task',
                'priority': 'high',
                'message': f"High-priority task '{row.task_name}' is {row.days_overdue} days overdue",
                'project': row.project_name,
                'project_id': row.project_id,
                'task_id': row.task_id,
                'days_overdue': row.days_overdue
            })
        
        return alerts
    
    def _get_resource_utilization(self) -> Dict[str, Any]:
        """Get resource utilization metrics with optimized query."""
        from sqlalchemy import text
        
        query = text("""
            SELECT 
                r.resource_type,
                COUNT(DISTINCT r.id) as total_resources,
                COUNT(DISTINCT CASE WHEN ra.task_id IS NOT NULL THEN r.id END) as assigned_resources,
                AVG(COALESCE(ra.utilization_percentage, 0)) as avg_utilization
            FROM resources r
            LEFT JOIN resource_assignments ra ON ra.resource_id = r.id
            LEFT JOIN tasks t ON t.id = ra.task_id AND t.status IN ('in_progress', 'not_started')
            WHERE r.company_id = :company_id
            GROUP BY r.resource_type
        """)
        
        result = db.session.execute(query, {'company_id': self.company_id})
        
        utilization_data = {}
        total_resources = 0
        total_assigned = 0
        
        for row in result:
            utilization_data[row.resource_type] = {
                'total': row.total_resources,
                'assigned': row.assigned_resources,
                'utilization': round(row.avg_utilization or 0, 1)
            }
            total_resources += row.total_resources
            total_assigned += row.assigned_resources
        
        overall_utilization = (total_assigned / total_resources * 100) if total_resources > 0 else 0
        
        return {
            'by_type': utilization_data,
            'overall_utilization': round(overall_utilization, 1),
            'total_resources': total_resources
        }


class ProjectHealthCalculator:
    """Optimized project health calculation service."""
    
    @staticmethod
    def calculate_critical_path_optimized(project_id: int) -> List[Dict[str, Any]]:
        """Calculate critical path with optimized algorithm."""
        from sqlalchemy import text
        
        # Get tasks with dependencies in single query
        query = text("""
            SELECT 
                t.id, t.name, t.start_date, t.end_date, t.duration,
                t.status, t.progress, t.priority,
                ARRAY_AGG(td.depends_on_id) FILTER (WHERE td.depends_on_id IS NOT NULL) as dependencies
            FROM tasks t
            LEFT JOIN phases p ON p.id = t.phase_id
            LEFT JOIN task_dependencies td ON td.task_id = t.id
            WHERE p.project_id = :project_id
            GROUP BY t.id, t.name, t.start_date, t.end_date, t.duration, t.status, t.progress, t.priority
            ORDER BY t.start_date
        """)
        
        result = db.session.execute(query, {'project_id': project_id})
        tasks = [dict(row._mapping) for row in result]
        
        # Calculate critical path using forward/backward pass
        critical_tasks = []
        for task in tasks:
            # Simplified critical path logic - can be enhanced with proper CPM
            is_critical = (
                task['priority'] == 'high' or 
                task['status'] != 'completed' and task['end_date'] <= date.today() or
                len(task.get('dependencies', [])) > 2  # Tasks with many dependencies
            )
            
            if is_critical:
                critical_tasks.append(task)
        
        return critical_tasks


class CacheHelper:
    """Cache helper for expensive operations."""
    
    @staticmethod
    def cache_key(prefix: str, *args) -> str:
        """Generate cache key from arguments."""
        return f"{prefix}::{':'.join(map(str, args))}"
    
    @staticmethod 
    def get_or_set(cache_key: str, callable_func, timeout: int = 300):
        """Get from cache or set using callable function."""
        # This would integrate with Redis or similar cache
        # For now, simple in-memory cache
        if not hasattr(CacheHelper, '_cache'):
            CacheHelper._cache = {}
        
        if cache_key in CacheHelper._cache:
            return CacheHelper._cache[cache_key]
        
        result = callable_func()
        CacheHelper._cache[cache_key] = result
        return result