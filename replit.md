# replit.md

## Overview

This is a comprehensive construction project scheduling application built with Flask. The application provides multi-tenant functionality for managing construction projects with advanced scheduling capabilities including Gantt charts, linear scheduling, and pull planning (Last Planner System). It features role-based access control, resource management, cost tracking, and schedule versioning through snapshots.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Flask Framework**: Core web application framework with modular blueprint structure
- **SQLAlchemy ORM**: Database abstraction layer with declarative models for projects, tasks, resources, and users
- **Flask-Login**: Session-based authentication and user management with role-based permissions (admin, manager, scheduler, viewer)
- **Flask-WTF**: Form handling and validation for secure data input
- **Flask-Migrate**: Database schema versioning and migrations

### Database Design
- **Multi-tenant Architecture**: Company-based data isolation with foreign key relationships
- **Hierarchical Project Structure**: Companies → Projects → Phases → Tasks with resource assignments
- **User Management**: Role-based access control with company association
- **Schedule Snapshots**: Version control system for tracking schedule changes over time

### Frontend Architecture
- **Bootstrap 5**: Responsive UI framework with dark theme support
- **Chart.js**: Data visualization for project metrics and progress tracking
- **Custom JavaScript**: Interactive Gantt charts, linear scheduling, and pull planning boards
- **Feather Icons**: Consistent iconography throughout the application

### Authentication & Authorization
- **Session-based Authentication**: Flask-Login manages user sessions
- **Role-based Access Control**: Four permission levels (admin, manager, scheduler, viewer)
- **Company Isolation**: Users can only access data within their assigned company

### Scheduling Systems
- **Gantt Charts**: Traditional project timeline visualization with critical path analysis
- **Linear Scheduling**: Time-location diagrams for repetitive construction activities
- **Pull Planning**: Last Planner System implementation with constraint management
- **Cost Loading**: Budget integration with schedule timeline

### Data Management
- **Schedule Versioning**: Snapshot system for tracking project changes
- **Resource Management**: Crew, equipment, and material tracking with cost calculations
- **Progress Tracking**: Task completion monitoring with percentage-based updates

## External Dependencies

### Required Services
- **Database**: PostgreSQL for production (SQLite supported for development)
- **Session Storage**: Server-side session management through Flask

### Frontend Libraries
- **Bootstrap 5**: UI framework loaded from CDN
- **Chart.js**: Data visualization library for metrics dashboards
- **Feather Icons**: Icon library for consistent UI elements

### Python Dependencies
- **Flask**: Web framework
- **SQLAlchemy**: Database ORM
- **Flask-Login**: User authentication
- **Flask-WTF**: Form handling and CSRF protection
- **Flask-Migrate**: Database migrations
- **WTForms**: Form validation
- **Werkzeug**: WSGI utilities and password hashing

### Environment Variables
- **DATABASE_URL**: Database connection string
- **SESSION_SECRET**: Secret key for session encryption

### Azure AI Foundry & Microsoft Fabric Integration
- **AZURE_TENANT_ID**: Azure Active Directory tenant ID
- **AZURE_CLIENT_ID**: Azure service principal client ID  
- **AZURE_CLIENT_SECRET**: Azure service principal secret
- **AZURE_AI_FOUNDRY_ENDPOINT**: Azure AI Foundry Studio endpoint
- **AZURE_AI_FOUNDRY_KEY**: Azure AI Foundry API key
- **MICROSOFT_FABRIC_WORKSPACE_ID**: Microsoft Fabric workspace identifier
- **MICROSOFT_FABRIC_CAPACITY_ID**: Microsoft Fabric capacity identifier

### Comprehensive Integrations

#### BIM Integration System (Complete)
- **3D Visualization**: Full Three.js-based 3D viewer with model loading and annotation system
- **Large File Support**: Handles industry-standard BIM files with streaming upload:
  - **Revit files** (.rvt, .rfa) - up to 1GB with parametric modeling metadata
  - **IFC files** (.ifc, .ifcxml) - up to 512MB with open BIM standard compliance
  - **JSON BIM data** (.json, .geojson) - intelligent parsing of geometry and materials
  - **Navisworks** (.nwd, .nwc, .nwf) - clash detection and 4D simulation support
  - **CAD formats** (.dwg, .dxf) - AutoCAD integration for comprehensive project views
  - **Additional formats**: .step, .stp, .iges, .skp, .3dm, .dgn, .max, .blend, .c4d
- **Smart Metadata Processing**: Automatic detection of file capabilities and conversion requirements
- **Construction Drawing Integration**: Project-based model organization with task linking

#### Enhanced File Import/Export (Complete)
- **Comprehensive Pandas Integration**: Advanced data processing with transformation pipelines
- **Multi-Format Support**: CSV, JSON, Excel (.xlsx/.xls), Parquet, TSV, HTML, XML
- **Project Management Tool Connections**:
  - **Asana**: Task and project synchronization with API integration
  - **Monday.com**: Board and item export with GraphQL API
  - **Trello**: Card and board management via REST API  
  - **Notion**: Database export with property type handling
  - **ClickUp**: Task hierarchy and space management
  - **Smartsheet**: Spreadsheet-style project data exchange
- **Advanced Export Options**: Formatted Excel with styling, Parquet for large datasets
- **Bulk Operations**: Mass task updates and data transformation workflows

#### API Extensions (Complete)
- **Mobile-Ready RESTful API**: Comprehensive endpoints optimized for mobile applications
- **Advanced Authentication System**: API key management with granular permissions
- **Webhook Integration**: Real-time external system notifications with signature verification
- **Interactive Documentation**: Complete API docs with testing interface and Postman collection
- **Rate Limiting**: Tiered limits based on permission levels with Redis backend
- **Usage Analytics**: Request tracking and performance monitoring
- **Mobile App Endpoints**: Specialized endpoints for dashboard, sync, and progress updates