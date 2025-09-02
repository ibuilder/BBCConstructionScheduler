"""
Enhanced resource models for materials management, equipment tracking, 
delivery planning, and procurement system.
"""

from datetime import datetime, date, timedelta
from sqlalchemy.dialects.postgresql import JSON
from app import db


# Enhanced Material Management Models

class MaterialSpecification(db.Model):
    """Detailed material specifications and certifications."""
    __tablename__ = 'material_specifications'
    
    id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=False)
    
    # Technical specifications
    grade = db.Column(db.String(50))  # Grade/quality level
    strength = db.Column(db.String(100))  # Compressive/tensile strength
    dimensions = db.Column(db.String(200))  # Physical dimensions
    finish = db.Column(db.String(100))  # Surface finish/treatment
    color = db.Column(db.String(50))
    
    # Standards and certifications
    astm_standard = db.Column(db.String(100))  # ASTM standards
    iso_standard = db.Column(db.String(100))  # ISO standards
    other_certifications = db.Column(JSON)  # Array of other certifications
    
    # Storage and handling
    storage_requirements = db.Column(db.Text)  # Temperature, humidity, etc.
    handling_instructions = db.Column(db.Text)
    shelf_life = db.Column(db.Integer)  # Days
    hazmat_classification = db.Column(db.String(20))  # DOT hazmat class
    
    # Environmental impact
    recycled_content = db.Column(db.Float)  # Percentage recycled content
    carbon_footprint = db.Column(db.Float)  # CO2 equivalent
    leed_points = db.Column(db.Float)  # LEED contribution points
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    resource = db.relationship('Resource', backref='specifications')


class MaterialDelivery(db.Model):
    """Material delivery scheduling and tracking."""
    __tablename__ = 'material_deliveries'
    
    id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    
    # Delivery information
    delivery_date = db.Column(db.Date, nullable=False)
    delivery_time_start = db.Column(db.Time)  # Delivery window start
    delivery_time_end = db.Column(db.Time)  # Delivery window end
    quantity_ordered = db.Column(db.Float, nullable=False)
    quantity_delivered = db.Column(db.Float, default=0.0)
    
    # Delivery details
    supplier_name = db.Column(db.String(200), nullable=False)
    supplier_contact = db.Column(db.String(200))
    delivery_address = db.Column(db.Text, nullable=False)
    delivery_instructions = db.Column(db.Text)
    
    # Status tracking
    status = db.Column(db.String(20), default='scheduled')  # scheduled, in_transit, delivered, delayed, cancelled
    tracking_number = db.Column(db.String(100))
    carrier = db.Column(db.String(100))  # Delivery company
    
    # Quality control
    inspection_required = db.Column(db.Boolean, default=False)
    inspection_completed = db.Column(db.Boolean, default=False)
    inspection_passed = db.Column(db.Boolean, default=True)
    inspection_notes = db.Column(db.Text)
    
    # Costs
    unit_cost = db.Column(db.Numeric(10, 2))
    delivery_cost = db.Column(db.Numeric(10, 2), default=0.00)
    total_cost = db.Column(db.Numeric(12, 2))
    
    # Timestamps
    scheduled_at = db.Column(db.DateTime, default=datetime.utcnow)
    delivered_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    resource = db.relationship('Resource', backref='deliveries')
    project = db.relationship('Project', backref='material_deliveries')


# Enhanced Equipment Management Models

class EquipmentSpecification(db.Model):
    """Detailed equipment specifications and capabilities."""
    __tablename__ = 'equipment_specifications'
    
    id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=False)
    
    # Technical specifications
    manufacturer = db.Column(db.String(100))
    model_year = db.Column(db.Integer)
    capacity = db.Column(db.String(100))  # Lifting capacity, volume, etc.
    power_source = db.Column(db.String(50))  # Diesel, electric, hydraulic
    operating_weight = db.Column(db.Float)  # Operating weight in tons
    dimensions = db.Column(db.String(200))  # LxWxH
    
    # Performance specifications
    max_reach = db.Column(db.Float)  # Maximum reach/boom length
    max_lift = db.Column(db.Float)  # Maximum lifting capacity
    operating_speed = db.Column(db.Float)  # Operating speed
    fuel_consumption = db.Column(db.Float)  # Fuel consumption rate
    
    # Certifications and compliance
    osha_compliance = db.Column(db.Boolean, default=True)
    inspection_date = db.Column(db.Date)
    certification_expiry = db.Column(db.Date)
    insurance_coverage = db.Column(db.Numeric(12, 2))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    resource = db.relationship('Resource', backref='equipment_specs')


class EquipmentMaintenance(db.Model):
    """Equipment maintenance scheduling and tracking."""
    __tablename__ = 'equipment_maintenance'
    
    id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=False)
    
    # Maintenance details
    maintenance_type = db.Column(db.String(50), nullable=False)  # preventive, corrective, emergency
    description = db.Column(db.Text, nullable=False)
    scheduled_date = db.Column(db.Date, nullable=False)
    estimated_duration = db.Column(db.Integer, default=1)  # Hours
    
    # Status tracking
    status = db.Column(db.String(20), default='scheduled')  # scheduled, in_progress, completed, overdue
    actual_start = db.Column(db.DateTime)
    actual_completion = db.Column(db.DateTime)
    
    # Service provider
    service_provider = db.Column(db.String(200))
    technician = db.Column(db.String(100))
    work_order_number = db.Column(db.String(50))
    
    # Parts and costs
    parts_cost = db.Column(db.Numeric(10, 2), default=0.00)
    labor_cost = db.Column(db.Numeric(10, 2), default=0.00)
    total_cost = db.Column(db.Numeric(10, 2), default=0.00)
    
    # Results
    work_performed = db.Column(db.Text)
    parts_replaced = db.Column(JSON)  # List of parts replaced
    next_service_date = db.Column(db.Date)
    equipment_condition = db.Column(db.String(20))  # excellent, good, fair, poor
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    resource = db.relationship('Resource', backref='maintenance_records')


# Procurement and Long-Lead Items Tracking

class ProcurementItem(db.Model):
    """Long-lead procurement items tracking system."""
    __tablename__ = 'procurement_items'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey('resources.id'), nullable=True)  # Optional link to resource
    
    # Item identification
    item_name = db.Column(db.String(200), nullable=False)
    item_description = db.Column(db.Text)
    item_code = db.Column(db.String(100))  # Internal item code
    manufacturer_part_number = db.Column(db.String(100))
    
    # Procurement details
    quantity_required = db.Column(db.Float, nullable=False)
    unit_of_measure = db.Column(db.String(20), nullable=False)
    estimated_cost = db.Column(db.Numeric(12, 2))
    actual_cost = db.Column(db.Numeric(12, 2))
    
    # Timing and lead times
    required_date = db.Column(db.Date, nullable=False)  # When needed on site
    lead_time_days = db.Column(db.Integer, nullable=False)  # Manufacturing/procurement lead time
    order_by_date = db.Column(db.Date, nullable=False)  # Latest order date to meet required date
    buffer_days = db.Column(db.Integer, default=5)  # Safety buffer
    
    # Supplier information
    preferred_supplier = db.Column(db.String(200))
    backup_suppliers = db.Column(JSON)  # Array of backup supplier options
    supplier_contact = db.Column(db.String(200))
    
    # Order tracking
    purchase_order_number = db.Column(db.String(100))
    order_date = db.Column(db.Date)
    confirmed_delivery_date = db.Column(db.Date)
    actual_delivery_date = db.Column(db.Date)
    
    # Status tracking
    procurement_status = db.Column(db.String(30), default='not_ordered')  
    # not_ordered, rfq_sent, quotes_received, po_issued, order_confirmed, in_production, shipped, delivered
    
    priority_level = db.Column(db.String(20), default='medium')  # critical, high, medium, low
    critical_path = db.Column(db.Boolean, default=False)  # Is this on the critical path?
    
    # Risk assessment
    risk_level = db.Column(db.String(20), default='low')  # high, medium, low
    risk_factors = db.Column(JSON)  # Array of identified risks
    mitigation_plan = db.Column(db.Text)
    
    # Tracking and notifications
    alert_days_before = db.Column(db.Integer, default=7)  # Days before order_by_date to alert
    last_status_check = db.Column(db.DateTime)
    next_followup_date = db.Column(db.Date)
    
    # Approval workflow
    requires_approval = db.Column(db.Boolean, default=False)
    approved = db.Column(db.Boolean, default=False)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    # Notes and documentation
    notes = db.Column(db.Text)
    attachments = db.Column(JSON)  # Array of document references
    
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = db.relationship('Project', backref='procurement_items')
    resource = db.relationship('Resource', backref='procurement_links')
    created_by = db.relationship('User', foreign_keys=[created_by_id], backref='created_procurements')
    approved_by = db.relationship('User', foreign_keys=[approved_by_id], backref='approved_procurements')
    
    def days_until_order_deadline(self):
        """Calculate days remaining until order deadline."""
        if self.order_by_date:
            return (self.order_by_date - date.today()).days
        return None
    
    def is_order_overdue(self):
        """Check if order is overdue."""
        if self.order_by_date and self.procurement_status == 'not_ordered':
            return date.today() > self.order_by_date
        return False
    
    def get_status_color(self):
        """Get color coding for status display."""
        if self.is_order_overdue():
            return 'red'
        elif self.days_until_order_deadline() and self.days_until_order_deadline() <= self.alert_days_before:
            return 'orange'
        elif self.procurement_status in ['delivered', 'order_confirmed']:
            return 'green'
        else:
            return 'blue'


class DeliveryCalendar(db.Model):
    """Central delivery calendar for all project deliveries."""
    __tablename__ = 'delivery_calendar'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    
    # Calendar event details
    delivery_date = db.Column(db.Date, nullable=False)
    time_slot_start = db.Column(db.Time, nullable=False)
    time_slot_end = db.Column(db.Time, nullable=False)
    
    # Delivery information
    delivery_type = db.Column(db.String(20), nullable=False)  # material, equipment, general
    item_description = db.Column(db.String(500), nullable=False)
    supplier_name = db.Column(db.String(200), nullable=False)
    
    # Linked records
    material_delivery_id = db.Column(db.Integer, db.ForeignKey('material_deliveries.id'), nullable=True)
    procurement_item_id = db.Column(db.Integer, db.ForeignKey('procurement_items.id'), nullable=True)
    
    # Site logistics
    delivery_location = db.Column(db.String(200))  # Specific site location
    access_requirements = db.Column(db.Text)  # Special access needs
    unloading_equipment = db.Column(db.String(200))  # Required unloading equipment
    storage_location = db.Column(db.String(200))  # Where to store after delivery
    
    # Coordination
    site_contact = db.Column(db.String(100))  # On-site contact person
    requires_inspection = db.Column(db.Boolean, default=False)
    inspector_assigned = db.Column(db.String(100))
    
    # Conflicts and constraints
    conflicts_with = db.Column(JSON)  # Array of conflicting activities/deliveries
    weather_dependent = db.Column(db.Boolean, default=False)
    traffic_restrictions = db.Column(db.Boolean, default=False)
    
    # Status
    status = db.Column(db.String(20), default='scheduled')  # scheduled, confirmed, in_transit, delivered, delayed
    confirmation_received = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = db.relationship('Project', backref='delivery_calendar')
    material_delivery = db.relationship('MaterialDelivery', backref='calendar_entry')
    procurement_item = db.relationship('ProcurementItem', backref='calendar_entries')


class VendorManagement(db.Model):
    """Vendor/supplier management and performance tracking."""
    __tablename__ = 'vendor_management'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    
    # Vendor information
    vendor_name = db.Column(db.String(200), nullable=False)
    vendor_code = db.Column(db.String(50), unique=True)  # Internal vendor code
    vendor_type = db.Column(db.String(50))  # material_supplier, equipment_rental, subcontractor
    
    # Contact information
    primary_contact = db.Column(db.String(100))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    
    # Business details
    tax_id = db.Column(db.String(50))
    license_number = db.Column(db.String(100))
    insurance_certificate = db.Column(db.String(200))  # Document reference
    bond_information = db.Column(db.Text)
    
    # Performance metrics
    on_time_delivery_rate = db.Column(db.Float, default=0.0)  # Percentage
    quality_rating = db.Column(db.Float, default=0.0)  # 1-10 scale
    total_orders = db.Column(db.Integer, default=0)
    total_value = db.Column(db.Numeric(15, 2), default=0.00)
    
    # Status and approvals
    status = db.Column(db.String(20), default='active')  # active, inactive, suspended
    approved = db.Column(db.Boolean, default=False)
    approved_categories = db.Column(JSON)  # Array of approved categories
    
    # Risk assessment
    risk_rating = db.Column(db.String(20), default='low')  # high, medium, low
    insurance_expiry = db.Column(db.Date)
    last_performance_review = db.Column(db.Date)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = db.relationship('Company', backref='vendors')