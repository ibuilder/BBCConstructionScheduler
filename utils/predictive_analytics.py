"""
Advanced predictive analytics for construction scheduling
Provides schedule forecasting, risk analysis, and intelligent recommendations
"""
import json
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import statistics


@dataclass
class ScheduleForecast:
    """Container for schedule forecast results"""
    task_id: int
    task_name: str
    predicted_completion: datetime
    confidence_score: float
    risk_factors: List[str]
    delay_probability: float
    recommendations: List[str]


@dataclass
class ResourceConflict:
    """Container for resource conflict analysis"""
    resource_id: int
    resource_name: str
    conflict_date: datetime
    required_quantity: float
    available_quantity: float
    affected_tasks: List[int]
    severity: str
    resolution_suggestions: List[str]


class AdvancedSchedulePredictor:
    """Advanced schedule forecasting and predictive analytics"""
    
    def __init__(self):
        self.historical_data = {}
        self.risk_weights = {
            'weather': 0.15,
            'resource_availability': 0.25,
            'dependency_chain': 0.20,
            'crew_productivity': 0.20,
            'material_supply': 0.10,
            'permit_approvals': 0.10
        }
    
    def forecast_project_completion(self, project, tasks, dependencies, resources):
        """
        Comprehensive project completion forecasting with risk analysis
        """
        current_date = datetime.now().date()
        forecasts = []
        
        # Analyze each task for completion prediction
        for task in tasks:
            if task.status == 'completed':
                continue
                
            forecast = self._predict_task_completion(task, tasks, dependencies, resources)
            forecasts.append(forecast)
        
        # Calculate project-level metrics
        project_forecast = self._calculate_project_forecast(forecasts, project)
        
        return {
            'task_forecasts': forecasts,
            'project_completion': project_forecast,
            'risk_analysis': self._analyze_project_risks(forecasts, project),
            'optimization_opportunities': self._identify_optimization_opportunities(forecasts, tasks),
            'early_warnings': self._generate_early_warnings(forecasts, current_date)
        }
    
    def _predict_task_completion(self, task, all_tasks, dependencies, resources):
        """Predict completion for individual task"""
        risk_factors = []
        recommendations = []
        delay_probability = 0.0
        
        # Base prediction from current progress
        if task.progress > 0:
            completion_rate = task.progress / ((datetime.now().date() - task.start_date).days + 1)
            remaining_days = (100 - task.progress) / max(completion_rate, 1)
        else:
            remaining_days = task.duration or 5
        
        predicted_date = datetime.now() + timedelta(days=remaining_days)
        
        # Risk factor analysis
        
        # 1. Dependency chain risk
        predecessors = self._get_predecessors(task, dependencies)
        if any(pred.status != 'completed' and pred.end_date < datetime.now().date() 
               for pred in predecessors):
            risk_factors.append("Dependent on delayed tasks")
            delay_probability += 0.3
            recommendations.append("Coordinate with delayed predecessor tasks")
        
        # 2. Resource availability risk
        resource_risk = self._assess_resource_risk(task, resources)
        if resource_risk > 0.5:
            risk_factors.append("Resource availability concerns")
            delay_probability += resource_risk * 0.4
            recommendations.append("Secure additional resources or adjust schedule")
        
        # 3. Critical path impact
        if hasattr(task, 'is_critical') and task.is_critical:
            delay_probability += 0.2
            risk_factors.append("Critical path task - no schedule slack")
            recommendations.append("Monitor daily and consider resource acceleration")
        
        # 4. Historical performance
        productivity_factor = self._calculate_productivity_factor(task)
        if productivity_factor < 0.8:
            delay_probability += 0.25
            risk_factors.append("Below-average productivity trend")
            recommendations.append("Review work methods and crew allocation")
            predicted_date += timedelta(days=remaining_days * 0.3)
        
        # 5. Weather sensitivity (for outdoor tasks)
        if self._is_weather_sensitive(task):
            delay_probability += 0.15
            risk_factors.append("Weather-dependent activity")
            recommendations.append("Plan for weather contingencies")
        
        # Calculate confidence score
        confidence_score = max(20, 100 - (delay_probability * 100))
        
        return ScheduleForecast(
            task_id=task.id,
            task_name=task.name,
            predicted_completion=predicted_date,
            confidence_score=confidence_score,
            risk_factors=risk_factors,
            delay_probability=min(delay_probability, 0.95),
            recommendations=recommendations
        )
    
    def detect_crew_conflicts(self, tasks, resources, crew_assignments):
        """
        Advanced crew conflict detection and resolution
        """
        conflicts = []
        crew_schedule = defaultdict(lambda: defaultdict(list))
        
        # Build crew schedule matrix
        for task in tasks:
            if not task.start_date or not task.end_date or task.status == 'completed':
                continue
            
            current_date = task.start_date
            while current_date <= task.end_date:
                # Get crew assignments for this task
                task_crews = self._get_task_crews(task, crew_assignments)
                
                for crew_id in task_crews:
                    crew_schedule[crew_id][current_date].append({
                        'task_id': task.id,
                        'task_name': task.name,
                        'priority': getattr(task, 'priority', 'medium'),
                        'hours_required': self._calculate_crew_hours(task, crew_id)
                    })
                
                current_date += timedelta(days=1)
        
        # Detect conflicts
        for crew_id, schedule in crew_schedule.items():
            crew = self._get_crew_by_id(crew_id, resources)
            if not crew:
                continue
                
            max_daily_hours = getattr(crew, 'max_daily_hours', 8.0)
            
            for date, assignments in schedule.items():
                if len(assignments) > 1:  # Multiple assignments on same day
                    total_hours = sum(a['hours_required'] for a in assignments)
                    
                    if total_hours > max_daily_hours:
                        conflicts.append(ResourceConflict(
                            resource_id=crew_id,
                            resource_name=crew.name if crew else f"Crew {crew_id}",
                            conflict_date=date,
                            required_quantity=total_hours,
                            available_quantity=max_daily_hours,
                            affected_tasks=[a['task_id'] for a in assignments],
                            severity='high' if total_hours > max_daily_hours * 1.5 else 'medium',
                            resolution_suggestions=self._suggest_crew_conflict_resolution(assignments, crew)
                        ))
        
        return conflicts
    
    def optimize_schedule_intelligent(self, tasks, resources, constraints=None):
        """
        AI-powered schedule optimization with multiple scenarios
        """
        optimization_scenarios = []
        
        # Scenario 1: Time-optimized (crash schedule)
        time_optimized = self._create_time_optimized_schedule(tasks, resources)
        optimization_scenarios.append({
            'name': 'Time-Optimized',
            'description': 'Minimum project duration with additional resources',
            'schedule': time_optimized,
            'benefits': ['Fastest completion', 'Early project delivery'],
            'trade_offs': ['Higher resource costs', 'Increased crew coordination complexity'],
            'cost_impact': '+15-25%',
            'time_savings': '10-20%'
        })
        
        # Scenario 2: Resource-leveled (smooth resource usage)
        resource_leveled = self._create_resource_leveled_schedule(tasks, resources)
        optimization_scenarios.append({
            'name': 'Resource-Leveled',
            'description': 'Balanced resource usage throughout project',
            'schedule': resource_leveled,
            'benefits': ['Consistent crew utilization', 'Reduced resource conflicts'],
            'trade_offs': ['Longer duration', 'Less schedule flexibility'],
            'cost_impact': '+5-10%',
            'time_savings': '0%'
        })
        
        # Scenario 3: Cost-optimized (minimum cost)
        cost_optimized = self._create_cost_optimized_schedule(tasks, resources)
        optimization_scenarios.append({
            'name': 'Cost-Optimized',
            'description': 'Minimum project cost with standard resources',
            'schedule': cost_optimized,
            'benefits': ['Lowest project cost', 'Standard resource requirements'],
            'trade_offs': ['Longer duration', 'Higher delay risk'],
            'cost_impact': '-5-10%',
            'time_savings': '-10-15%'
        })
        
        # Scenario 4: Risk-minimized (conservative approach)
        risk_minimized = self._create_risk_minimized_schedule(tasks, resources)
        optimization_scenarios.append({
            'name': 'Risk-Minimized',
            'description': 'Conservative schedule with buffer time',
            'schedule': risk_minimized,
            'benefits': ['High completion confidence', 'Built-in contingency'],
            'trade_offs': ['Longest duration', 'Potential resource underutilization'],
            'cost_impact': '+10-15%',
            'time_savings': '-15-25%'
        })
        
        return {
            'scenarios': optimization_scenarios,
            'current_schedule_rating': self._rate_current_schedule(tasks, resources),
            'recommended_scenario': self._select_best_scenario(optimization_scenarios, tasks),
            'implementation_plan': self._create_implementation_plan(tasks, resources)
        }
    
    def generate_proactive_alerts(self, project, tasks, resources):
        """
        Generate early warning alerts for potential problems
        """
        alerts = []
        current_date = datetime.now().date()
        
        # Look ahead 2-4 weeks for potential issues
        look_ahead_start = current_date
        look_ahead_end = current_date + timedelta(days=28)
        
        # Resource bottleneck alerts
        resource_demands = self._calculate_future_resource_demands(tasks, look_ahead_start, look_ahead_end)
        for resource_id, demand_profile in resource_demands.items():
            peak_demand = max(demand_profile.values()) if demand_profile else 0
            resource = self._get_resource_by_id(resource_id, resources)
            availability = getattr(resource, 'availability', 1) if resource else 1
            
            if peak_demand > availability * 1.2:
                alerts.append({
                    'type': 'resource_bottleneck',
                    'severity': 'high',
                    'title': f"Resource Shortage Coming: {resource.name if resource else 'Unknown Resource'}",
                    'message': f"Peak demand of {peak_demand:.1f} exceeds availability of {availability} in the next 4 weeks",
                    'suggested_actions': [
                        'Secure additional resources',
                        'Consider task rescheduling',
                        'Evaluate subcontractor options'
                    ],
                    'impact_date': max(demand_profile.keys(), key=lambda x: demand_profile[x]) if demand_profile else current_date
                })
        
        # Critical path vulnerability alerts
        critical_tasks = [t for t in tasks if getattr(t, 'is_critical', False)]
        for task in critical_tasks:
            if (task.start_date and task.start_date <= look_ahead_end and 
                task.status not in ['completed', 'in_progress']):
                
                risk_score = self._calculate_task_risk_score(task, tasks, resources)
                if risk_score > 0.6:
                    alerts.append({
                        'type': 'critical_path_risk',
                        'severity': 'high',
                        'title': f"Critical Task at Risk: {task.name}",
                        'message': f"High-risk critical path task starting soon (Risk Score: {risk_score:.0%})",
                        'suggested_actions': [
                            'Review task requirements and dependencies',
                            'Assign experienced crews',
                            'Prepare contingency plans'
                        ],
                        'impact_date': task.start_date
                    })
        
        # Schedule milestone alerts
        upcoming_milestones = self._get_upcoming_milestones(tasks, look_ahead_start, look_ahead_end)
        for milestone in upcoming_milestones:
            completion_risk = self._assess_milestone_completion_risk(milestone, tasks)
            if completion_risk > 0.4:
                alerts.append({
                    'type': 'milestone_risk',
                    'severity': 'medium',
                    'title': f"Milestone at Risk: {milestone.name}",
                    'message': f"Milestone may be delayed (Risk: {completion_risk:.0%})",
                    'suggested_actions': [
                        'Review prerequisite tasks',
                        'Consider schedule acceleration',
                        'Communicate with stakeholders'
                    ],
                    'impact_date': milestone.end_date
                })
        
        return sorted(alerts, key=lambda x: x.get('impact_date', current_date))
    
    # Helper methods for internal calculations
    def _get_predecessors(self, task, dependencies):
        """Get predecessor tasks for a given task"""
        pred_ids = [dep.predecessor_id for dep in dependencies if dep.successor_id == task.id]
        return [t for t in [] if t.id in pred_ids]  # This would need to access the task list
    
    def _assess_resource_risk(self, task, resources):
        """Assess resource availability risk for a task"""
        # Simplified risk assessment - in practice would check actual availability
        return 0.3  # Placeholder
    
    def _calculate_productivity_factor(self, task):
        """Calculate productivity factor based on historical data"""
        # Simplified - would use actual historical performance data
        return 0.85
    
    def _is_weather_sensitive(self, task):
        """Determine if task is weather-sensitive"""
        weather_sensitive_keywords = ['concrete', 'excavat', 'roof', 'exterior', 'paint', 'asphalt']
        return any(keyword in task.name.lower() for keyword in weather_sensitive_keywords)
    
    def _calculate_project_forecast(self, task_forecasts, project):
        """Calculate overall project completion forecast"""
        if not task_forecasts:
            return {'predicted_completion': datetime.now(), 'confidence': 50}
        
        latest_completion = max(f.predicted_completion for f in task_forecasts)
        avg_confidence = statistics.mean(f.confidence_score for f in task_forecasts)
        
        return {
            'predicted_completion': latest_completion,
            'confidence': avg_confidence,
            'risk_level': 'high' if avg_confidence < 70 else 'medium' if avg_confidence < 85 else 'low'
        }
    
    def _analyze_project_risks(self, forecasts, project):
        """Analyze project-level risks"""
        high_risk_tasks = [f for f in forecasts if f.delay_probability > 0.5]
        
        return {
            'total_tasks_at_risk': len(high_risk_tasks),
            'overall_risk_score': statistics.mean(f.delay_probability for f in forecasts),
            'top_risk_factors': self._identify_top_risk_factors(forecasts),
            'mitigation_priority': [f.task_name for f in sorted(high_risk_tasks, key=lambda x: x.delay_probability, reverse=True)[:5]]
        }
    
    def _identify_optimization_opportunities(self, forecasts, tasks):
        """Identify schedule optimization opportunities"""
        return [
            "Consider parallel execution of non-dependent tasks",
            "Evaluate resource reallocation for high-risk tasks",
            "Review critical path for compression opportunities"
        ]
    
    def _generate_early_warnings(self, forecasts, current_date):
        """Generate early warning alerts"""
        warnings = []
        for forecast in forecasts:
            if forecast.delay_probability > 0.6:
                warnings.append({
                    'task': forecast.task_name,
                    'warning': f"High delay probability ({forecast.delay_probability:.0%})",
                    'action_needed': 'immediate'
                })
        return warnings
    
    def _identify_top_risk_factors(self, forecasts):
        """Identify most common risk factors across tasks"""
        risk_counter = defaultdict(int)
        for forecast in forecasts:
            for risk in forecast.risk_factors:
                risk_counter[risk] += 1
        
        return sorted(risk_counter.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Additional helper methods would be implemented here for crew conflict resolution,
    # schedule optimization scenarios, and resource demand calculations...
    
    def _get_task_crews(self, task, crew_assignments):
        """Get crew IDs assigned to a task"""
        return []  # Placeholder - would integrate with actual crew assignment system
    
    def _calculate_crew_hours(self, task, crew_id):
        """Calculate hours required for crew on task"""
        return 8.0  # Placeholder
    
    def _get_crew_by_id(self, crew_id, resources):
        """Get crew resource by ID"""
        return next((r for r in resources if r.id == crew_id and r.resource_type == 'crew'), None)
    
    def _suggest_crew_conflict_resolution(self, assignments, crew):
        """Suggest resolutions for crew conflicts"""
        return [
            "Reschedule lower priority tasks",
            "Consider overtime or additional shift",
            "Assign alternative crew if available"
        ]
    
    def _create_time_optimized_schedule(self, tasks, resources):
        """Create time-optimized schedule scenario"""
        return {'optimization_type': 'time', 'details': 'Time-optimized schedule'}
    
    def _create_resource_leveled_schedule(self, tasks, resources):
        """Create resource-leveled schedule scenario"""
        return {'optimization_type': 'resource_level', 'details': 'Resource-leveled schedule'}
    
    def _create_cost_optimized_schedule(self, tasks, resources):
        """Create cost-optimized schedule scenario"""
        return {'optimization_type': 'cost', 'details': 'Cost-optimized schedule'}
    
    def _create_risk_minimized_schedule(self, tasks, resources):
        """Create risk-minimized schedule scenario"""
        return {'optimization_type': 'risk_minimized', 'details': 'Risk-minimized schedule'}
    
    def _rate_current_schedule(self, tasks, resources):
        """Rate the current schedule"""
        return {'rating': 75, 'strengths': ['Good resource utilization'], 'weaknesses': ['Some critical path risks']}
    
    def _select_best_scenario(self, scenarios, tasks):
        """Select the best optimization scenario"""
        return scenarios[0]['name'] if scenarios else 'Current Schedule'
    
    def _create_implementation_plan(self, tasks, resources):
        """Create implementation plan for optimization"""
        return ['Review resource availability', 'Update task dependencies', 'Communicate changes to teams']
    
    def _calculate_future_resource_demands(self, tasks, start_date, end_date):
        """Calculate resource demands over a future period"""
        return defaultdict(dict)  # Placeholder
    
    def _get_resource_by_id(self, resource_id, resources):
        """Get resource by ID"""
        return next((r for r in resources if r.id == resource_id), None)
    
    def _calculate_task_risk_score(self, task, all_tasks, resources):
        """Calculate risk score for a task"""
        return 0.5  # Placeholder
    
    def _get_upcoming_milestones(self, tasks, start_date, end_date):
        """Get milestones in the upcoming period"""
        return []  # Placeholder
    
    def _assess_milestone_completion_risk(self, milestone, tasks):
        """Assess risk of milestone not being completed on time"""
        return 0.3  # Placeholder