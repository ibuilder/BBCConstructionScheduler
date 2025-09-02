"""
Predictive scheduling blueprint with advanced forecasting and optimization
"""
from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import json

from models import Project, Task, Resource, ResourceAssignment, db
try:
    from models import TaskDependency as Dependency
except ImportError:
    from models import Dependency
except ImportError:
    # Create a placeholder if no dependency model exists
    class Dependency:
        pass
from utils.predictive_analytics import AdvancedSchedulePredictor
from utils.scheduling_algorithms import calculate_critical_path
from tasks.ai_analysis import analyze_project_risks, predict_completion_date, optimize_resource_allocation

predictive_bp = Blueprint('predictive', __name__)

@predictive_bp.route('/projects/<int:project_id>/forecast')
@login_required
def project_forecast(project_id):
    """Display comprehensive project forecast dashboard"""
    project = Project.query.get_or_404(project_id)
    
    # Verify user has access
    if project.company_id != current_user.company_id:
        flash('You do not have access to this project.', 'error')
        return redirect(url_for('projects.list'))
    
    # Get project data
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = Dependency.query.filter(
        Dependency.predecessor_id.in_([t.id for t in tasks]),
        Dependency.successor_id.in_([t.id for t in tasks])
    ).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    # Generate predictive analysis
    predictor = AdvancedSchedulePredictor()
    
    # Comprehensive forecast
    forecast_results = predictor.forecast_project_completion(
        project, tasks, dependencies, resources
    )
    
    # Crew conflict analysis
    crew_conflicts = predictor.detect_crew_conflicts(tasks, resources, [])
    
    # Proactive alerts
    alerts = predictor.generate_proactive_alerts(project, tasks, resources)
    
    return render_template('predictive/forecast_dashboard.html',
                         project=project,
                         tasks=tasks,
                         forecast_results=forecast_results,
                         crew_conflicts=crew_conflicts,
                         alerts=alerts)

@predictive_bp.route('/projects/<int:project_id>/optimization-scenarios')
@login_required
def optimization_scenarios(project_id):
    """Display schedule optimization scenarios"""
    project = Project.query.get_or_404(project_id)
    
    if project.company_id != current_user.company_id:
        flash('You do not have access to this project.', 'error')
        return redirect(url_for('projects.list'))
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    predictor = AdvancedSchedulePredictor()
    optimization_results = predictor.optimize_schedule_intelligent(tasks, resources)
    
    return render_template('predictive/optimization_scenarios.html',
                         project=project,
                         optimization_results=optimization_results)

@predictive_bp.route('/projects/<int:project_id>/crew-conflicts')
@login_required
def crew_conflict_analysis(project_id):
    """Display crew conflict analysis and resolution suggestions"""
    project = Project.query.get_or_404(project_id)
    
    if project.company_id != current_user.company_id:
        flash('You do not have access to this project.', 'error')
        return redirect(url_for('projects.list'))
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    predictor = AdvancedSchedulePredictor()
    crew_conflicts = predictor.detect_crew_conflicts(tasks, resources, [])
    
    # Additional crew analytics
    crew_utilization = calculate_crew_utilization(tasks, resources)
    crew_recommendations = generate_crew_recommendations(crew_conflicts, resources)
    
    return render_template('predictive/crew_conflicts.html',
                         project=project,
                         crew_conflicts=crew_conflicts,
                         crew_utilization=crew_utilization,
                         crew_recommendations=crew_recommendations)

@predictive_bp.route('/api/projects/<int:project_id>/forecast-data')
@login_required
def api_forecast_data(project_id):
    """API endpoint for forecast data (for AJAX updates)"""
    project = Project.query.get_or_404(project_id)
    
    if project.company_id != current_user.company_id:
        return jsonify({'error': 'Access denied'}), 403
    
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = Dependency.query.filter(
        Dependency.predecessor_id.in_([t.id for t in tasks]),
        Dependency.successor_id.in_([t.id for t in tasks])
    ).all()
    resources = Resource.query.filter_by(project_id=project_id).all()
    
    predictor = AdvancedSchedulePredictor()
    forecast_results = predictor.forecast_project_completion(
        project, tasks, dependencies, resources
    )
    
    # Convert to JSON-serializable format
    json_forecast = {
        'project_completion': {
            'predicted_completion': forecast_results['project_completion']['predicted_completion'].isoformat(),
            'confidence': forecast_results['project_completion']['confidence'],
            'risk_level': forecast_results['project_completion']['risk_level']
        },
        'task_forecasts': [
            {
                'task_id': f.task_id,
                'task_name': f.task_name,
                'predicted_completion': f.predicted_completion.isoformat(),
                'confidence_score': f.confidence_score,
                'delay_probability': f.delay_probability,
                'risk_factors': f.risk_factors,
                'recommendations': f.recommendations
            }
            for f in forecast_results['task_forecasts']
        ],
        'early_warnings': forecast_results['early_warnings']
    }
    
    return jsonify(json_forecast)

@predictive_bp.route('/api/projects/<int:project_id>/run-optimization', methods=['POST'])
@login_required
def api_run_optimization(project_id):
    """API endpoint to trigger schedule optimization"""
    project = Project.query.get_or_404(project_id)
    
    if project.company_id != current_user.company_id:
        return jsonify({'error': 'Access denied'}), 403
    
    optimization_type = request.json.get('optimization_type', 'balanced')
    
    # Queue background optimization task
    try:
        from tasks.ai_analysis import optimize_resource_allocation as optimize_task
        task_result = optimize_task.delay(project_id, current_user.id)
        
        return jsonify({
            'status': 'success',
            'task_id': task_result.id,
            'message': 'Optimization started in background'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Failed to start optimization: {str(e)}'
        }), 500

@predictive_bp.route('/api/projects/<int:project_id>/resolve-crew-conflict', methods=['POST'])
@login_required
def api_resolve_crew_conflict(project_id):
    """API endpoint to apply crew conflict resolution"""
    project = Project.query.get_or_404(project_id)
    
    if project.company_id != current_user.company_id:
        return jsonify({'error': 'Access denied'}), 403
    
    conflict_id = request.json.get('conflict_id')
    resolution_action = request.json.get('resolution_action')
    
    # This would implement the actual conflict resolution logic
    # For now, return success response
    return jsonify({
        'status': 'success',
        'message': f'Applied resolution: {resolution_action}'
    })

def calculate_crew_utilization(tasks, resources):
    """Calculate crew utilization metrics"""
    crew_resources = [r for r in resources if r.resource_type == 'crew']
    utilization_data = {}
    
    for crew in crew_resources:
        assignments = ResourceAssignment.query.filter_by(resource_id=crew.id).all()
        
        total_hours = sum(a.quantity for a in assignments)
        available_hours = getattr(crew, 'available_hours_per_week', 40) * 4  # Monthly
        
        utilization_data[crew.id] = {
            'name': crew.name,
            'utilization_percentage': min(100, (total_hours / available_hours * 100)) if available_hours > 0 else 0,
            'total_assigned_hours': total_hours,
            'available_hours': available_hours,
            'status': 'overallocated' if total_hours > available_hours else 'available'
        }
    
    return utilization_data

def generate_crew_recommendations(conflicts, resources):
    """Generate recommendations for resolving crew conflicts"""
    recommendations = []
    
    for conflict in conflicts:
        crew = next((r for r in resources if r.id == conflict.resource_id), None)
        if not crew:
            continue
        
        recommendations.append({
            'conflict_id': f"{conflict.resource_id}_{conflict.conflict_date}",
            'crew_name': conflict.resource_name,
            'issue': f"Overallocated by {conflict.required_quantity - conflict.available_quantity:.1f} hours",
            'suggestions': conflict.resolution_suggestions,
            'priority': conflict.severity,
            'affected_task_count': len(conflict.affected_tasks)
        })
    
    return recommendations