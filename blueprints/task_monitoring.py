"""
Task monitoring blueprint for Celery background tasks.
"""
from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
import json
from datetime import datetime

task_monitoring_bp = Blueprint('task_monitoring', __name__, url_prefix='/tasks')

@task_monitoring_bp.route('/')
@login_required  
def dashboard():
    """Task monitoring dashboard."""
    return render_template('task_monitoring/dashboard.html')

@task_monitoring_bp.route('/status/<task_id>')
@login_required
def task_status(task_id):
    """Get status of a specific task."""
    try:
        from celery_app import celery
        
        # Get task result
        result = celery.AsyncResult(task_id)
        
        response = {
            'task_id': task_id,
            'status': result.status,
            'ready': result.ready(),
            'successful': result.successful() if result.ready() else None,
            'failed': result.failed() if result.ready() else None
        }
        
        if result.ready():
            if result.successful():
                response['result'] = result.result
            elif result.failed():
                response['error'] = str(result.info)
        else:
            # Task is still running, get progress info
            if hasattr(result.info, 'get') and result.info.get('stage'):
                response['progress'] = {
                    'stage': result.info.get('stage', 'Processing'),
                    'progress': result.info.get('progress', 0)
                }
        
        return jsonify(response)
        
    except Exception as e:
        return jsonify({
            'task_id': task_id,
            'status': 'UNKNOWN',
            'error': str(e)
        }), 500

@task_monitoring_bp.route('/cancel/<task_id>', methods=['POST'])
@login_required
def cancel_task(task_id):
    """Cancel a running task."""
    try:
        from celery_app import celery
        
        # Revoke the task
        celery.control.revoke(task_id, terminate=True)
        
        return jsonify({
            'status': 'success',
            'message': f'Task {task_id} cancelled successfully'
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@task_monitoring_bp.route('/active')
@login_required
def active_tasks():
    """Get list of active tasks."""
    try:
        from celery_app import celery
        
        # Get active tasks from all workers
        inspect = celery.control.inspect()
        active_tasks = inspect.active()
        
        if not active_tasks:
            return jsonify({'active_tasks': []})
        
        # Format active tasks
        formatted_tasks = []
        for worker, tasks in active_tasks.items():
            for task in tasks:
                formatted_tasks.append({
                    'task_id': task['id'],
                    'task_name': task['name'],
                    'worker': worker,
                    'args': task.get('args', []),
                    'kwargs': task.get('kwargs', {}),
                    'time_start': task.get('time_start')
                })
        
        return jsonify({'active_tasks': formatted_tasks})
        
    except Exception as e:
        return jsonify({
            'active_tasks': [],
            'error': str(e)
        })

@task_monitoring_bp.route('/stats')
@login_required
def task_stats():
    """Get Celery worker statistics."""
    try:
        from celery_app import celery
        
        inspect = celery.control.inspect()
        
        # Get worker stats
        stats = inspect.stats()
        active = inspect.active()
        scheduled = inspect.scheduled()
        
        formatted_stats = {
            'workers': [],
            'total_active_tasks': 0,
            'total_scheduled_tasks': 0
        }
        
        if stats:
            for worker, worker_stats in stats.items():
                worker_info = {
                    'worker': worker,
                    'status': 'online',
                    'processed_tasks': worker_stats.get('total', {}),
                    'load': worker_stats.get('rusage', {})
                }
                formatted_stats['workers'].append(worker_info)
        
        if active:
            formatted_stats['total_active_tasks'] = sum(len(tasks) for tasks in active.values())
        
        if scheduled:
            formatted_stats['total_scheduled_tasks'] = sum(len(tasks) for tasks in scheduled.values())
        
        return jsonify(formatted_stats)
        
    except Exception as e:
        return jsonify({
            'workers': [],
            'total_active_tasks': 0,
            'total_scheduled_tasks': 0,
            'error': str(e)
        })

@task_monitoring_bp.route('/history')
@login_required
def task_history():
    """Get task execution history (if using result backend)."""
    # Note: This would require storing task history in database
    # For now, return placeholder data
    return jsonify({
        'recent_tasks': [
            {
                'task_id': 'sample-task-1',
                'task_name': 'tasks.file_processing.process_bim_upload',
                'status': 'SUCCESS',
                'completed_at': datetime.now().isoformat(),
                'duration': 45.2
            }
        ]
    })

@task_monitoring_bp.route('/queue-info')
@login_required
def queue_info():
    """Get information about task queues."""
    try:
        from celery_app import celery
        
        inspect = celery.control.inspect()
        
        # Get reserved (queued) tasks
        reserved = inspect.reserved()
        
        queue_info = {
            'queues': {
                'file_processing': 0,
                'ai_analysis': 0,
                'reports': 0,
                'sync': 0,
                'notifications': 0,
                'default': 0
            }
        }
        
        if reserved:
            for worker, tasks in reserved.items():
                for task in tasks:
                    task_name = task.get('name', '')
                    if 'file_processing' in task_name:
                        queue_info['queues']['file_processing'] += 1
                    elif 'ai_analysis' in task_name:
                        queue_info['queues']['ai_analysis'] += 1
                    elif 'reports' in task_name:
                        queue_info['queues']['reports'] += 1
                    elif 'sync' in task_name:
                        queue_info['queues']['sync'] += 1
                    elif 'notifications' in task_name:
                        queue_info['queues']['notifications'] += 1
                    else:
                        queue_info['queues']['default'] += 1
        
        return jsonify(queue_info)
        
    except Exception as e:
        return jsonify({
            'queues': {
                'file_processing': 0,
                'ai_analysis': 0,
                'reports': 0,
                'sync': 0,
                'notifications': 0,
                'default': 0
            },
            'error': str(e)
        })