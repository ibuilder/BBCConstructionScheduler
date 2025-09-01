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

### Optional Integrations
- **BIM Integration**: Prepared for 3D model integration (Three.js infrastructure present)
- **File Import/Export**: Framework ready for spreadsheet integration via Pandas
- **API Extensions**: RESTful API structure prepared for mobile app integration