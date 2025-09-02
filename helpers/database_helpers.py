"""
Database helper functions for optimized queries and caching.
"""

from functools import wraps
from typing import Dict, Any, List, Optional
from sqlalchemy import text
from app import db
import hashlib
import json
import time


# In-memory cache for demonstration (use Redis in production)
_cache = {}
_cache_timestamps = {}

def cache_result(timeout: int = 300):
    """Decorator for caching function results."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create cache key from function name and arguments
            cache_key = f"{func.__name__}:{hashlib.md5(str(args + tuple(kwargs.items())).encode()).hexdigest()}"
            
            # Check if cached result exists and is not expired
            if cache_key in _cache:
                cached_time = _cache_timestamps.get(cache_key, 0)
                if time.time() - cached_time < timeout:
                    return _cache[cache_key]
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            _cache[cache_key] = result
            _cache_timestamps[cache_key] = time.time()
            return result
        return wrapper
    return decorator


def clear_cache(pattern: str = None):
    """Clear cache entries matching pattern."""
    if pattern:
        keys_to_remove = [key for key in _cache.keys() if pattern in key]
        for key in keys_to_remove:
            _cache.pop(key, None)
            _cache_timestamps.pop(key, None)
    else:
        _cache.clear()
        _cache_timestamps.clear()


def get_paginated_query(query, page: int = 1, per_page: int = 20):
    """Helper for consistent pagination."""
    offset = (page - 1) * per_page
    items = query.offset(offset).limit(per_page).all()
    total = query.count()
    
    return {
        'items': items,
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': (total + per_page - 1) // per_page,
        'has_prev': page > 1,
        'has_next': page * per_page < total
    }


def execute_raw_query(query_text: str, params: Dict[str, Any] = None) -> List[Dict[str, Any]]:
    """Execute raw SQL query and return results as dictionaries."""
    try:
        result = db.session.execute(text(query_text), params or {})
        return [dict(row._mapping) for row in result]
    except Exception as e:
        db.session.rollback()
        raise Exception(f"Query execution failed: {str(e)}")


@cache_result(timeout=600)
def get_company_dashboard_stats(company_id: int) -> Dict[str, Any]:
    """Get cached company dashboard statistics."""
    query = """
        SELECT 
            COUNT(*) as total_projects,
            COUNT(CASE WHEN status = 'active' THEN 1 END) as active_projects,
            COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_projects,
            COUNT(CASE WHEN status = 'on_hold' THEN 1 END) as on_hold_projects,
            SUM(COALESCE(budget, 0)) as total_budget,
            AVG(
                CASE 
                    WHEN start_date IS NOT NULL AND end_date IS NOT NULL 
                    THEN EXTRACT(DAY FROM (end_date - start_date))
                    ELSE NULL 
                END
            ) as avg_project_duration
        FROM projects 
        WHERE company_id = :company_id
    """
    
    results = execute_raw_query(query, {'company_id': company_id})
    return results[0] if results else {}


@cache_result(timeout=300)
def get_user_task_summary(user_id: int) -> Dict[str, Any]:
    """Get cached user task summary."""
    query = """
        SELECT 
            COUNT(*) as total_tasks,
            COUNT(CASE WHEN status = 'in_progress' THEN 1 END) as active_tasks,
            COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_tasks,
            COUNT(CASE WHEN status = 'not_started' THEN 1 END) as pending_tasks,
            COUNT(CASE WHEN end_date < CURRENT_DATE AND status != 'completed' THEN 1 END) as overdue_tasks,
            AVG(COALESCE(progress, 0)) as avg_progress
        FROM tasks 
        WHERE assigned_to_id = :user_id
    """
    
    results = execute_raw_query(query, {'user_id': user_id})
    return results[0] if results else {}


def optimize_project_queries():
    """Create indexes for better query performance."""
    try:
        # Index for project queries by company
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_projects_company_status ON projects (company_id, status)"
        ))
        
        # Index for task queries by project and status
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_tasks_project_status ON tasks (project_id, status)"
        ))
        
        # Index for task queries by assigned user
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_tasks_assigned_user ON tasks (assigned_to_id, status)"
        ))
        
        # Index for date-based queries
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_tasks_dates ON tasks (start_date, end_date)"
        ))
        
        # Index for resource assignments
        db.session.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_resource_assignments ON resource_assignments (task_id, resource_id)"
        ))
        
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        print(f"Index creation failed: {e}")
        return False


def bulk_update_tasks(task_updates: List[Dict[str, Any]]):
    """Optimized bulk task updates."""
    try:
        # Build bulk update query
        case_statements = []
        task_ids = []
        
        for update in task_updates:
            task_id = update['id']
            task_ids.append(task_id)
            
            if 'progress' in update:
                case_statements.append(f"WHEN {task_id} THEN {update['progress']}")
        
        if case_statements:
            query = f"""
                UPDATE tasks 
                SET progress = CASE id {' '.join(case_statements)} END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id IN ({','.join(map(str, task_ids))})
            """
            db.session.execute(text(query))
            db.session.commit()
            return True
    except Exception as e:
        db.session.rollback()
        raise Exception(f"Bulk update failed: {str(e)}")


class QueryBuilder:
    """Helper class for building complex queries."""
    
    def __init__(self, base_table: str):
        self.base_table = base_table
        self.select_fields = ['*']
        self.joins = []
        self.where_conditions = []
        self.order_by = []
        self.group_by = []
        self.limit_count = None
        self.params = {}
    
    def select(self, *fields):
        """Add select fields."""
        self.select_fields = list(fields)
        return self
    
    def join(self, table: str, condition: str):
        """Add join clause."""
        self.joins.append(f"LEFT JOIN {table} ON {condition}")
        return self
    
    def where(self, condition: str, **params):
        """Add where condition with parameters."""
        self.where_conditions.append(condition)
        self.params.update(params)
        return self
    
    def order(self, field: str, direction: str = 'ASC'):
        """Add order by clause."""
        self.order_by.append(f"{field} {direction}")
        return self
    
    def group(self, *fields):
        """Add group by clause."""
        self.group_by.extend(fields)
        return self
    
    def limit(self, count: int):
        """Add limit clause."""
        self.limit_count = count
        return self
    
    def build(self) -> str:
        """Build the SQL query."""
        query_parts = [
            f"SELECT {', '.join(self.select_fields)}",
            f"FROM {self.base_table}"
        ]
        
        if self.joins:
            query_parts.extend(self.joins)
        
        if self.where_conditions:
            query_parts.append(f"WHERE {' AND '.join(self.where_conditions)}")
        
        if self.group_by:
            query_parts.append(f"GROUP BY {', '.join(self.group_by)}")
        
        if self.order_by:
            query_parts.append(f"ORDER BY {', '.join(self.order_by)}")
        
        if self.limit_count:
            query_parts.append(f"LIMIT {self.limit_count}")
        
        return ' '.join(query_parts)
    
    def execute(self) -> List[Dict[str, Any]]:
        """Execute the built query."""
        query_text = self.build()
        return execute_raw_query(query_text, self.params)