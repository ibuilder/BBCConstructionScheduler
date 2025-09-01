"""
Performance optimization utilities for production deployment.
"""

import time
from functools import wraps
from collections import defaultdict

from flask import request, g, current_app
from sqlalchemy import text
from sqlalchemy.orm import joinedload, selectinload

from app import db


class QueryProfiler:
    """Profile and monitor database queries for optimization."""
    
    def __init__(self):
        self.queries = []
        self.slow_query_threshold = 0.1  # 100ms
    
    def start_profiling(self):
        """Start query profiling for current request."""
        g.query_profiler = self
        g.query_start_time = time.time()
    
    def log_query(self, query, params, duration):
        """Log a database query with timing information."""
        query_info = {
            'query': str(query),
            'params': params,
            'duration': duration,
            'timestamp': time.time()
        }
        
        self.queries.append(query_info)
        
        # Log slow queries
        if duration > self.slow_query_threshold:
            current_app.logger.warning(
                f"Slow query detected ({duration:.3f}s): {str(query)[:200]}"
            )
    
    def get_stats(self):
        """Get query statistics for current request."""
        if not self.queries:
            return {'total_queries': 0, 'total_time': 0, 'slow_queries': 0}
        
        total_time = sum(q['duration'] for q in self.queries)
        slow_queries = len([q for q in self.queries if q['duration'] > self.slow_query_threshold])
        
        return {
            'total_queries': len(self.queries),
            'total_time': total_time,
            'slow_queries': slow_queries,
            'queries': self.queries
        }


def setup_query_profiling(app):
    """Setup query profiling for the application."""
    
    @app.before_request
    def before_request():
        if app.debug:
            profiler = QueryProfiler()
            profiler.start_profiling()
    
    @app.after_request
    def after_request(response):
        if app.debug and hasattr(g, 'query_profiler'):
            stats = g.query_profiler.get_stats()
            if stats['total_queries'] > 0:
                response.headers['X-Query-Count'] = str(stats['total_queries'])
                response.headers['X-Query-Time'] = f"{stats['total_time']:.3f}"
                
                if stats['slow_queries'] > 0:
                    current_app.logger.warning(
                        f"Request had {stats['slow_queries']} slow queries"
                    )
        
        return response


class DatabaseOptimizer:
    """Database query optimization utilities."""
    
    @staticmethod
    def optimize_project_queries():
        """Get optimized project queries with eager loading."""
        
        # Optimized query for project dashboard
        def get_projects_with_stats(company_id, limit=20, offset=0):
            """Get projects with task counts and progress in single query."""
            
            # Use raw SQL for complex aggregations
            query = text("""
                SELECT 
                    p.id, p.name, p.project_number, p.start_date, p.end_date,
                    p.budget, p.status, p.location, p.client_name,
                    COUNT(DISTINCT t.id) as task_count,
                    COUNT(DISTINCT CASE WHEN t.status = 'completed' THEN t.id END) as completed_tasks,
                    COALESCE(AVG(t.progress), 0) as avg_progress,
                    SUM(COALESCE(t.budgeted_cost, 0)) as total_budgeted_cost,
                    SUM(COALESCE(t.actual_cost, 0)) as total_actual_cost
                FROM projects p
                LEFT JOIN phases ph ON ph.project_id = p.id
                LEFT JOIN tasks t ON t.phase_id = ph.id
                WHERE p.company_id = :company_id
                GROUP BY p.id, p.name, p.project_number, p.start_date, p.end_date,
                         p.budget, p.status, p.location, p.client_name
                ORDER BY p.created_at DESC
                LIMIT :limit OFFSET :offset
            """)
            
            result = db.session.execute(query, {
                'company_id': company_id,
                'limit': limit,
                'offset': offset
            })
            
            return result.fetchall()
        
        return get_projects_with_stats
    
    @staticmethod
    def optimize_task_queries():
        """Get optimized task queries with proper joins."""
        
        def get_tasks_with_resources(project_id, limit=50, offset=0):
            """Get tasks with resource assignments in optimized query."""
            from models import Task, Phase
            
            return db.session.query(Task)\
                .join(Phase)\
                .filter(Phase.project_id == project_id)\
                .order_by(Task.start_date)\
                .limit(limit)\
                .offset(offset)\
                .all()
        
        return get_tasks_with_resources
    
    @staticmethod
    def get_user_dashboard_data(user_id, company_id):
        """Get optimized dashboard data for user."""
        
        # Single query for user's assigned tasks
        user_tasks_query = text("""
            SELECT 
                t.id, t.name, t.status, t.progress, t.start_date, t.end_date,
                p.name as project_name, p.id as project_id,
                ph.name as phase_name
            FROM tasks t
            JOIN phases ph ON t.phase_id = ph.id
            JOIN projects p ON ph.project_id = p.id
            WHERE t.assigned_to_id = :user_id 
                AND p.company_id = :company_id
                AND t.status NOT IN ('completed', 'cancelled')
            ORDER BY t.start_date
            LIMIT 10
        """)
        
        # Single query for recent project activity
        recent_activity_query = text("""
            SELECT 
                p.id, p.name, p.status, p.start_date,
                COUNT(t.id) as task_count,
                AVG(t.progress) as avg_progress
            FROM projects p
            LEFT JOIN phases ph ON ph.project_id = p.id
            LEFT JOIN tasks t ON t.phase_id = ph.id
            WHERE p.company_id = :company_id
                AND p.status = 'active'
            GROUP BY p.id, p.name, p.status, p.start_date
            ORDER BY p.created_at DESC
            LIMIT 5
        """)
        
        user_tasks = db.session.execute(user_tasks_query, {
            'user_id': user_id,
            'company_id': company_id
        }).fetchall()
        
        recent_projects = db.session.execute(recent_activity_query, {
            'company_id': company_id
        }).fetchall()
        
        return {
            'user_tasks': user_tasks,
            'recent_projects': recent_projects
        }


class CacheManager:
    """Simple in-memory cache for frequently accessed data."""
    
    def __init__(self):
        self.cache = {}
        self.cache_stats = defaultdict(int)
        self.default_timeout = 300  # 5 minutes
    
    def get(self, key):
        """Get item from cache."""
        if key in self.cache:
            data, expires_at = self.cache[key]
            if time.time() < expires_at:
                self.cache_stats['hits'] += 1
                return data
            else:
                del self.cache[key]
                self.cache_stats['expired'] += 1
        
        self.cache_stats['misses'] += 1
        return None
    
    def set(self, key, value, timeout=None):
        """Set item in cache."""
        timeout = timeout or self.default_timeout
        expires_at = time.time() + timeout
        self.cache[key] = (value, expires_at)
        self.cache_stats['sets'] += 1
    
    def delete(self, key):
        """Delete item from cache."""
        if key in self.cache:
            del self.cache[key]
            self.cache_stats['deletes'] += 1
    
    def clear(self):
        """Clear all cache."""
        self.cache.clear()
        self.cache_stats['clears'] += 1
    
    def get_stats(self):
        """Get cache statistics."""
        total_requests = self.cache_stats['hits'] + self.cache_stats['misses']
        hit_rate = (self.cache_stats['hits'] / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'size': len(self.cache),
            'hit_rate': f"{hit_rate:.1f}%",
            'stats': dict(self.cache_stats)
        }


# Global cache instance
cache_manager = CacheManager()


def cached(timeout=300, key_func=None):
    """Decorator for caching function results."""
    
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                cache_key = f"{f.__name__}:{hash(str(args) + str(sorted(kwargs.items())))}"
            
            # Try to get from cache
            result = cache_manager.get(cache_key)
            if result is not None:
                return result
            
            # Execute function and cache result
            result = f(*args, **kwargs)
            cache_manager.set(cache_key, result, timeout)
            
            return result
        return decorated_function
    return decorator


class PaginationHelper:
    """Helper for implementing efficient pagination."""
    
    @staticmethod
    def paginate_query(query, page=1, per_page=20, max_per_page=100):
        """Paginate a SQLAlchemy query efficiently."""
        
        # Limit per_page to prevent abuse
        per_page = min(per_page, max_per_page)
        
        # Calculate offset
        offset = (page - 1) * per_page
        
        # Get total count efficiently
        total = query.count()
        
        # Get paginated results
        items = query.offset(offset).limit(per_page).all()
        
        # Calculate pagination info
        has_prev = page > 1
        has_next = offset + per_page < total
        total_pages = (total + per_page - 1) // per_page
        
        return {
            'items': items,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'has_prev': has_prev,
            'has_next': has_next,
            'prev_num': page - 1 if has_prev else None,
            'next_num': page + 1 if has_next else None
        }
    
    @staticmethod
    def get_pagination_params():
        """Extract pagination parameters from request."""
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        # Ensure reasonable limits
        page = max(page, 1)
        per_page = max(min(per_page, 100), 5)
        
        return page, per_page


class PerformanceMonitor:
    """Monitor application performance metrics."""
    
    def __init__(self):
        self.metrics = {
            'request_count': 0,
            'total_response_time': 0,
            'slow_requests': 0,
            'error_count': 0
        }
        self.slow_request_threshold = 1.0  # 1 second
    
    def start_request(self):
        """Start timing a request."""
        g.start_time = time.time()
    
    def end_request(self, response):
        """End timing a request and record metrics."""
        if not hasattr(g, 'start_time'):
            return response
        
        duration = time.time() - g.start_time
        
        self.metrics['request_count'] += 1
        self.metrics['total_response_time'] += duration
        
        if duration > self.slow_request_threshold:
            self.metrics['slow_requests'] += 1
            current_app.logger.warning(
                f"Slow request: {request.endpoint} took {duration:.3f}s"
            )
        
        if response.status_code >= 400:
            self.metrics['error_count'] += 1
        
        # Add performance headers
        response.headers['X-Response-Time'] = f"{duration:.3f}"
        
        return response
    
    def get_stats(self):
        """Get performance statistics."""
        avg_response_time = (
            self.metrics['total_response_time'] / self.metrics['request_count']
            if self.metrics['request_count'] > 0 else 0
        )
        
        return {
            'requests_total': self.metrics['request_count'],
            'avg_response_time': f"{avg_response_time:.3f}s",
            'slow_requests': self.metrics['slow_requests'],
            'error_rate': f"{self.metrics['error_count'] / max(self.metrics['request_count'], 1) * 100:.1f}%",
            'cache_stats': cache_manager.get_stats()
        }


# Global performance monitor
performance_monitor = PerformanceMonitor()


def setup_performance_monitoring(app):
    """Setup performance monitoring for the application."""
    
    @app.before_request
    def before_request():
        performance_monitor.start_request()
    
    @app.after_request
    def after_request(response):
        return performance_monitor.end_request(response)
    
    # Add performance endpoint for monitoring
    @app.route('/performance/stats')
    def performance_stats():
        from flask_login import login_required, current_user
        from flask import jsonify
        
        if not current_user.is_authenticated or current_user.role != 'admin':
            return jsonify({'error': 'Unauthorized'}), 403
        
        return jsonify(performance_monitor.get_stats())


def optimize_database_indexes():
    """Create database indexes for better query performance."""
    
    indexes = [
        # Common lookup indexes
        "CREATE INDEX IF NOT EXISTS idx_tasks_project_phase ON tasks(phase_id, start_date);",
        "CREATE INDEX IF NOT EXISTS idx_tasks_assigned_user ON tasks(assigned_to_id, status);",
        "CREATE INDEX IF NOT EXISTS idx_tasks_status_dates ON tasks(status, start_date, end_date);",
        
        # Resource assignment indexes
        "CREATE INDEX IF NOT EXISTS idx_resource_assignments_task ON resource_assignments(task_id);",
        "CREATE INDEX IF NOT EXISTS idx_resource_assignments_resource ON resource_assignments(resource_id);",
        
        # User activity indexes
        "CREATE INDEX IF NOT EXISTS idx_user_activities_user_type ON user_activities(user_id, activity_type, timestamp);",
        
        # Project lookup indexes
        "CREATE INDEX IF NOT EXISTS idx_projects_company_status ON projects(company_id, status);",
        "CREATE INDEX IF NOT EXISTS idx_phases_project_order ON phases(project_id, order_index);",
        
        # User invitation indexes
        "CREATE INDEX IF NOT EXISTS idx_user_invitations_token ON user_invitations(token);",
        "CREATE INDEX IF NOT EXISTS idx_user_invitations_email_company ON user_invitations(email, company_id, is_used);",
    ]
    
    try:
        for index_sql in indexes:
            db.session.execute(text(index_sql))
        db.session.commit()
        current_app.logger.info("Database indexes created successfully")
    except Exception as e:
        current_app.logger.error(f"Error creating indexes: {e}")
        db.session.rollback()


# Optimized query functions for common operations
@cached(timeout=600)  # Cache for 10 minutes
def get_company_project_summary(company_id):
    """Get cached project summary for company dashboard."""
    query = text("""
        SELECT 
            COUNT(*) as total_projects,
            COUNT(CASE WHEN status = 'active' THEN 1 END) as active_projects,
            COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_projects,
            SUM(budget) as total_budget
        FROM projects 
        WHERE company_id = :company_id
    """)
    
    result = db.session.execute(query, {'company_id': company_id}).fetchone()
    return dict(result) if result else {}


@cached(timeout=300)  # Cache for 5 minutes
def get_user_task_summary(user_id):
    """Get cached task summary for user dashboard."""
    query = text("""
        SELECT 
            COUNT(*) as total_tasks,
            COUNT(CASE WHEN status = 'in_progress' THEN 1 END) as active_tasks,
            COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_tasks,
            AVG(progress) as avg_progress
        FROM tasks 
        WHERE assigned_to_id = :user_id
    """)
    
    result = db.session.execute(query, {'user_id': user_id}).fetchone()
    return dict(result) if result else {}


def invalidate_cache_for_project(project_id):
    """Invalidate relevant caches when project data changes."""
    from models import Project
    
    project = Project.query.get(project_id)
    if project:
        # Clear company-level caches
        cache_manager.delete(f"get_company_project_summary:{project.company_id}")
        
        # Clear user caches for project members
        # This would need to be expanded based on actual user-project relationships