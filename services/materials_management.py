"""
Materials management service with delivery planning and procurement tracking.
"""

from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from sqlalchemy import and_, or_, func
from app import db
from models import Resource, Project, Task


class MaterialsManagementService:
    """Service for comprehensive materials management and delivery planning."""
    
    def __init__(self, project_id: int):
        self.project_id = project_id
    
    def create_delivery_plan(self, task_materials: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Create optimized delivery plan for task materials."""
        delivery_plan = {
            'deliveries': [],
            'total_cost': 0.0,
            'critical_items': [],
            'delivery_schedule': {}
        }
        
        for material in task_materials:
            # Calculate optimal delivery timing
            optimal_delivery = self._calculate_optimal_delivery_date(material)
            
            # Check for long-lead items
            if optimal_delivery.get('is_long_lead'):
                delivery_plan['critical_items'].append(optimal_delivery)
            
            delivery_plan['deliveries'].append(optimal_delivery)
            delivery_plan['total_cost'] += optimal_delivery.get('total_cost', 0)
        
        # Optimize delivery schedule to minimize conflicts
        delivery_plan['delivery_schedule'] = self._optimize_delivery_schedule(
            delivery_plan['deliveries']
        )
        
        return delivery_plan
    
    def _calculate_optimal_delivery_date(self, material: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate optimal delivery date based on task schedule and storage constraints."""
        task_start_date = material.get('task_start_date')
        storage_days = material.get('storage_days', 3)  # Default 3 days early
        lead_time = material.get('lead_time_days', 7)  # Default 7 days lead time
        
        if task_start_date:
            # Deliver just before needed to minimize storage costs
            optimal_date = task_start_date - timedelta(days=storage_days)
            order_by_date = optimal_date - timedelta(days=lead_time)
            
            return {
                'material_id': material.get('resource_id'),
                'material_name': material.get('name'),
                'quantity': material.get('quantity'),
                'optimal_delivery_date': optimal_date,
                'order_by_date': order_by_date,
                'is_long_lead': lead_time > 30,  # Long-lead if >30 days
                'storage_cost_per_day': material.get('storage_cost_per_day', 0),
                'total_cost': material.get('unit_cost', 0) * material.get('quantity', 0),
                'critical_path': material.get('critical_path', False)
            }
        
        return {}
    
    def _optimize_delivery_schedule(self, deliveries: List[Dict[str, Any]]) -> Dict[str, List]:
        """Optimize delivery schedule to minimize site congestion and conflicts."""
        schedule = {}
        
        # Group deliveries by date
        for delivery in deliveries:
            delivery_date = delivery.get('optimal_delivery_date')
            if delivery_date:
                date_str = delivery_date.strftime('%Y-%m-%d')
                if date_str not in schedule:
                    schedule[date_str] = []
                schedule[date_str].append(delivery)
        
        # Optimize each day's deliveries
        optimized_schedule = {}
        for date_str, daily_deliveries in schedule.items():
            optimized_schedule[date_str] = self._optimize_daily_deliveries(daily_deliveries)
        
        return optimized_schedule
    
    def _optimize_daily_deliveries(self, deliveries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Optimize deliveries for a single day."""
        # Sort by priority: critical path first, then by size/complexity
        deliveries.sort(key=lambda x: (
            not x.get('critical_path', False),  # Critical path first (False sorts before True)
            -x.get('quantity', 0)  # Larger quantities first
        ))
        
        # Assign time slots (assuming 8 AM - 4 PM, 2-hour slots)
        time_slots = ['08:00', '10:00', '12:00', '14:00']
        
        for i, delivery in enumerate(deliveries):
            if i < len(time_slots):
                delivery['assigned_time_slot'] = time_slots[i]
            else:
                delivery['assigned_time_slot'] = 'TBD'  # Need to schedule for another day
        
        return deliveries
    
    def track_procurement_items(self, project_id: int) -> Dict[str, Any]:
        """Track all procurement items for a project."""
        # This would query the ProcurementItem model when it's added to the main models
        return {
            'critical_items': self._get_critical_procurement_items(project_id),
            'overdue_orders': self._get_overdue_orders(project_id),
            'upcoming_deadlines': self._get_upcoming_order_deadlines(project_id),
            'status_summary': self._get_procurement_status_summary(project_id)
        }
    
    def _get_critical_procurement_items(self, project_id: int) -> List[Dict[str, Any]]:
        """Get items on critical path or with high risk."""
        # Placeholder - would query ProcurementItem model
        return []
    
    def _get_overdue_orders(self, project_id: int) -> List[Dict[str, Any]]:
        """Get items that should have been ordered but weren't."""
        # Placeholder - would query ProcurementItem model
        return []
    
    def _get_upcoming_order_deadlines(self, project_id: int) -> List[Dict[str, Any]]:
        """Get items approaching order deadlines."""
        # Placeholder - would query ProcurementItem model
        return []
    
    def _get_procurement_status_summary(self, project_id: int) -> Dict[str, int]:
        """Get summary of procurement status counts."""
        # Placeholder - would query ProcurementItem model
        return {
            'not_ordered': 0,
            'rfq_sent': 0,
            'quotes_received': 0,
            'po_issued': 0,
            'order_confirmed': 0,
            'in_production': 0,
            'shipped': 0,
            'delivered': 0
        }
    
    def generate_procurement_alerts(self, project_id: int) -> List[Dict[str, Any]]:
        """Generate alerts for procurement items requiring attention."""
        alerts = []
        
        # Check for overdue orders
        overdue_items = self._get_overdue_orders(project_id)
        for item in overdue_items:
            alerts.append({
                'type': 'overdue_order',
                'priority': 'high',
                'message': f"Item '{item['name']}' order is overdue by {item['days_overdue']} days",
                'item_id': item['id'],
                'action_required': 'Place order immediately'
            })
        
        # Check for upcoming deadlines
        upcoming_items = self._get_upcoming_order_deadlines(project_id)
        for item in upcoming_items:
            days_remaining = item.get('days_until_deadline', 0)
            if days_remaining <= 7:
                alerts.append({
                    'type': 'upcoming_deadline',
                    'priority': 'medium' if days_remaining > 3 else 'high',
                    'message': f"Item '{item['name']}' must be ordered within {days_remaining} days",
                    'item_id': item['id'],
                    'action_required': 'Prepare and submit purchase order'
                })
        
        return alerts


class EquipmentManagementService:
    """Service for equipment management, maintenance, and rental tracking."""
    
    def __init__(self, project_id: int):
        self.project_id = project_id
    
    def create_equipment_schedule(self, task_equipment: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Create optimized equipment schedule for project tasks."""
        equipment_schedule = {
            'assignments': [],
            'conflicts': [],
            'maintenance_windows': [],
            'rental_periods': [],
            'total_cost': 0.0
        }
        
        # Check for equipment conflicts
        conflicts = self._detect_equipment_conflicts(task_equipment)
        equipment_schedule['conflicts'] = conflicts
        
        # Schedule maintenance windows
        maintenance_windows = self._schedule_maintenance_windows(task_equipment)
        equipment_schedule['maintenance_windows'] = maintenance_windows
        
        # Optimize rental periods
        rental_optimization = self._optimize_rental_periods(task_equipment)
        equipment_schedule['rental_periods'] = rental_optimization
        
        return equipment_schedule
    
    def _detect_equipment_conflicts(self, task_equipment: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect scheduling conflicts for equipment."""
        conflicts = []
        
        # Group by equipment ID
        equipment_bookings = {}
        for booking in task_equipment:
            eq_id = booking.get('equipment_id')
            if eq_id not in equipment_bookings:
                equipment_bookings[eq_id] = []
            equipment_bookings[eq_id].append(booking)
        
        # Check for overlapping dates
        for eq_id, bookings in equipment_bookings.items():
            for i, booking1 in enumerate(bookings):
                for booking2 in bookings[i+1:]:
                    if self._dates_overlap(booking1, booking2):
                        conflicts.append({
                            'equipment_id': eq_id,
                            'equipment_name': booking1.get('equipment_name'),
                            'conflict_tasks': [booking1.get('task_id'), booking2.get('task_id')],
                            'overlap_start': max(booking1.get('start_date'), booking2.get('start_date')),
                            'overlap_end': min(booking1.get('end_date'), booking2.get('end_date')),
                            'resolution_needed': True
                        })
        
        return conflicts
    
    def _dates_overlap(self, booking1: Dict[str, Any], booking2: Dict[str, Any]) -> bool:
        """Check if two bookings have overlapping dates."""
        start1, end1 = booking1.get('start_date'), booking1.get('end_date')
        start2, end2 = booking2.get('start_date'), booking2.get('end_date')
        
        if not all([start1, end1, start2, end2]):
            return False
        
        return start1 <= end2 and start2 <= end1
    
    def _schedule_maintenance_windows(self, task_equipment: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Schedule maintenance windows between equipment uses."""
        maintenance_windows = []
        
        # Group by equipment and find gaps between uses
        equipment_usage = {}
        for usage in task_equipment:
            eq_id = usage.get('equipment_id')
            if eq_id not in equipment_usage:
                equipment_usage[eq_id] = []
            equipment_usage[eq_id].append(usage)
        
        for eq_id, usages in equipment_usage.items():
            # Sort by start date
            usages.sort(key=lambda x: x.get('start_date', date.today()))
            
            # Find gaps between usages for maintenance
            for i in range(len(usages) - 1):
                current_end = usages[i].get('end_date')
                next_start = usages[i + 1].get('start_date')
                
                if current_end and next_start:
                    gap_days = (next_start - current_end).days
                    if gap_days >= 2:  # At least 2 days for maintenance
                        maintenance_windows.append({
                            'equipment_id': eq_id,
                            'equipment_name': usages[i].get('equipment_name'),
                            'maintenance_start': current_end + timedelta(days=1),
                            'maintenance_end': next_start - timedelta(days=1),
                            'available_days': gap_days - 1,
                            'maintenance_type': 'preventive'
                        })
        
        return maintenance_windows
    
    def _optimize_rental_periods(self, task_equipment: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Optimize equipment rental periods to minimize costs."""
        rental_optimization = []
        
        # Group by equipment type to identify consolidation opportunities
        equipment_by_type = {}
        for equipment in task_equipment:
            eq_type = equipment.get('equipment_type')
            if eq_type not in equipment_by_type:
                equipment_by_type[eq_type] = []
            equipment_by_type[eq_type].append(equipment)
        
        for eq_type, equipment_list in equipment_by_type.items():
            # Calculate if continuous rental is more cost-effective than separate rentals
            optimization = self._calculate_rental_optimization(equipment_list)
            rental_optimization.append(optimization)
        
        return rental_optimization
    
    def _calculate_rental_optimization(self, equipment_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate optimal rental strategy for equipment group."""
        if not equipment_list:
            return {}
        
        # Sort by start date
        equipment_list.sort(key=lambda x: x.get('start_date', date.today()))
        
        first_start = equipment_list[0].get('start_date')
        last_end = max(eq.get('end_date') for eq in equipment_list)
        
        # Calculate costs for separate vs continuous rental
        separate_cost = sum(eq.get('rental_cost', 0) for eq in equipment_list)
        
        if first_start and last_end:
            total_days = (last_end - first_start).days + 1
            daily_rate = equipment_list[0].get('daily_rate', 0)
            continuous_cost = total_days * daily_rate
            
            return {
                'equipment_type': equipment_list[0].get('equipment_type'),
                'separate_rental_cost': separate_cost,
                'continuous_rental_cost': continuous_cost,
                'savings': separate_cost - continuous_cost,
                'recommendation': 'continuous' if continuous_cost < separate_cost else 'separate',
                'rental_period': {
                    'start_date': first_start,
                    'end_date': last_end,
                    'total_days': total_days
                }
            }
        
        return {}


class ProcurementTrackingService:
    """Service for tracking long-lead procurement items."""
    
    def __init__(self, company_id: int):
        self.company_id = company_id
    
    def identify_long_lead_items(self, project_id: int) -> List[Dict[str, Any]]:
        """Identify items requiring long-lead procurement tracking."""
        # This would analyze project requirements and identify long-lead items
        # Based on material specifications, custom equipment, etc.
        
        long_lead_items = []
        
        # Example categories that typically have long lead times
        long_lead_categories = [
            'custom_fabrication',
            'engineered_equipment', 
            'imported_materials',
            'specialized_components',
            'high_value_equipment'
        ]
        
        # Query resources that match long-lead categories
        from models import Resource
        resources = Resource.query.filter(
            Resource.project_id == project_id,
            Resource.category.in_(long_lead_categories)
        ).all()
        
        for resource in resources:
            long_lead_items.append({
                'resource_id': resource.id,
                'name': resource.name,
                'category': resource.category,
                'estimated_lead_time': self._estimate_lead_time(resource),
                'risk_level': self._assess_procurement_risk(resource),
                'recommended_order_date': self._calculate_order_date(resource)
            })
        
        return long_lead_items
    
    def _estimate_lead_time(self, resource: Resource) -> int:
        """Estimate lead time based on resource category and specifications."""
        lead_time_map = {
            'custom_fabrication': 60,
            'engineered_equipment': 90,
            'imported_materials': 45,
            'specialized_components': 30,
            'high_value_equipment': 120
        }
        
        return lead_time_map.get(resource.category, 14)  # Default 14 days
    
    def _assess_procurement_risk(self, resource: Resource) -> str:
        """Assess procurement risk level for the resource."""
        # Basic risk assessment based on category and cost
        high_risk_categories = ['custom_fabrication', 'engineered_equipment']
        
        if resource.category in high_risk_categories:
            return 'high'
        elif resource.cost_per_unit and resource.cost_per_unit > 10000:
            return 'medium'
        else:
            return 'low'
    
    def _calculate_order_date(self, resource: Resource) -> date:
        """Calculate recommended order date based on project needs."""
        # This would analyze project schedule to determine when item is needed
        # For now, use a simple calculation
        estimated_need_date = date.today() + timedelta(days=90)  # Example
        lead_time = self._estimate_lead_time(resource)
        buffer_days = 7  # Safety buffer
        
        return estimated_need_date - timedelta(days=lead_time + buffer_days)