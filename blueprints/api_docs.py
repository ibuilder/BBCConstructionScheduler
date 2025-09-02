"""
API Documentation Blueprint
Comprehensive API documentation with interactive testing interface.
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required
import json

api_docs_bp = Blueprint('api_docs', __name__, url_prefix='/api-docs')

@api_docs_bp.route('/')
@login_required
def index():
    """API documentation main page."""
    return render_template('api_docs/index.html')

@api_docs_bp.route('/openapi.json')
def openapi_spec():
    """OpenAPI 3.0 specification for the API."""
    spec = {
        "openapi": "3.0.0",
        "info": {
            "title": "Construction Scheduler API",
            "version": "2.0.0",
            "description": "Comprehensive project management API for construction scheduling",
            "contact": {
                "name": "API Support",
                "url": f"{request.url_root}",
            }
        },
        "servers": [
            {
                "url": f"{request.url_root}api/v2",
                "description": "Production server"
            }
        ],
        "components": {
            "securitySchemes": {
                "ApiKeyAuth": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-API-Key"
                }
            },
            "schemas": {
                "Project": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "status": {"type": "string", "enum": ["planning", "active", "on_hold", "completed"]},
                        "start_date": {"type": "string", "format": "date"},
                        "end_date": {"type": "string", "format": "date"},
                        "progress": {"type": "number", "minimum": 0, "maximum": 100},
                        "budget": {"type": "number"},
                        "location": {"type": "string"},
                        "client_name": {"type": "string"}
                    }
                },
                "Task": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "status": {"type": "string", "enum": ["not_started", "in_progress", "completed", "on_hold"]},
                        "progress": {"type": "number", "minimum": 0, "maximum": 100},
                        "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                        "start_date": {"type": "string", "format": "date"},
                        "end_date": {"type": "string", "format": "date"},
                        "duration": {"type": "integer"},
                        "budgeted_cost": {"type": "number"},
                        "actual_cost": {"type": "number"}
                    }
                },
                "User": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "username": {"type": "string"},
                        "full_name": {"type": "string"},
                        "role": {"type": "string", "enum": ["admin", "manager", "scheduler", "viewer"]}
                    }
                },
                "Error": {
                    "type": "object",
                    "properties": {
                        "error": {"type": "string"},
                        "code": {"type": "integer"},
                        "details": {"type": "object"}
                    }
                },
                "LoginRequest": {
                    "type": "object",
                    "required": ["username", "password"],
                    "properties": {
                        "username": {"type": "string"},
                        "password": {"type": "string"},
                        "device_id": {"type": "string"},
                        "device_info": {"type": "object"}
                    }
                },
                "LoginResponse": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "user": {"$ref": "#/components/schemas/User"},
                        "api_key": {"type": "string"},
                        "permissions": {"type": "array", "items": {"type": "string"}}
                    }
                },
                "DashboardResponse": {
                    "type": "object",
                    "properties": {
                        "user": {"$ref": "#/components/schemas/User"},
                        "projects": {"type": "array", "items": {"$ref": "#/components/schemas/Project"}},
                        "assigned_tasks": {"type": "array", "items": {"$ref": "#/components/schemas/Task"}},
                        "recent_activity": {"type": "array", "items": {"type": "object"}}
                    }
                },
                "UpdateProgressRequest": {
                    "type": "object",
                    "required": ["progress"],
                    "properties": {
                        "progress": {"type": "number", "minimum": 0, "maximum": 100},
                        "notes": {"type": "string"}
                    }
                },
                "WebhookRequest": {
                    "type": "object",
                    "required": ["name", "url", "events"],
                    "properties": {
                        "name": {"type": "string"},
                        "url": {"type": "string", "format": "uri"},
                        "events": {"type": "array", "items": {"type": "string"}}
                    }
                }
            }
        },
        "paths": {
            "/mobile/auth/login": {
                "post": {
                    "summary": "Mobile App Login",
                    "description": "Authenticate user and receive API key for mobile session",
                    "tags": ["Mobile Authentication"],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/LoginRequest"}
                            }
                        }
                    },
                    "responses": {
                        "200": {
                            "description": "Successful authentication",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/LoginResponse"}
                                }
                            }
                        },
                        "401": {
                            "description": "Invalid credentials",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Error"}
                                }
                            }
                        }
                    }
                }
            },
            "/mobile/dashboard": {
                "get": {
                    "summary": "Mobile Dashboard",
                    "description": "Get dashboard data for mobile app",
                    "tags": ["Mobile App"],
                    "security": [{"ApiKeyAuth": []}],
                    "responses": {
                        "200": {
                            "description": "Dashboard data",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/DashboardResponse"}
                                }
                            }
                        }
                    }
                }
            },
            "/mobile/projects": {
                "get": {
                    "summary": "List Projects",
                    "description": "Get paginated list of projects with filtering",
                    "tags": ["Projects"],
                    "security": [{"ApiKeyAuth": []}],
                    "parameters": [
                        {
                            "name": "page",
                            "in": "query",
                            "description": "Page number",
                            "schema": {"type": "integer", "default": 1}
                        },
                        {
                            "name": "per_page",
                            "in": "query",
                            "description": "Items per page",
                            "schema": {"type": "integer", "default": 20, "maximum": 100}
                        },
                        {
                            "name": "status",
                            "in": "query",
                            "description": "Filter by status",
                            "schema": {"type": "string", "enum": ["planning", "active", "on_hold", "completed"]}
                        },
                        {
                            "name": "search",
                            "in": "query",
                            "description": "Search in project names",
                            "schema": {"type": "string"}
                        }
                    ],
                    "responses": {
                        "200": {
                            "description": "List of projects",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "projects": {
                                                "type": "array",
                                                "items": {"$ref": "#/components/schemas/Project"}
                                            },
                                            "pagination": {
                                                "type": "object",
                                                "properties": {
                                                    "page": {"type": "integer"},
                                                    "pages": {"type": "integer"},
                                                    "per_page": {"type": "integer"},
                                                    "total": {"type": "integer"},
                                                    "has_next": {"type": "boolean"},
                                                    "has_prev": {"type": "boolean"}
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "/mobile/tasks/{task_id}/update-progress": {
                "post": {
                    "summary": "Update Task Progress",
                    "description": "Update task progress from mobile app",
                    "tags": ["Tasks"],
                    "security": [{"ApiKeyAuth": []}],
                    "parameters": [
                        {
                            "name": "task_id",
                            "in": "path",
                            "required": True,
                            "description": "Task ID",
                            "schema": {"type": "integer"}
                        }
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/UpdateProgressRequest"}
                            }
                        }
                    },
                    "responses": {
                        "200": {
                            "description": "Progress updated successfully",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "success": {"type": "boolean"},
                                            "task": {"$ref": "#/components/schemas/Task"}
                                        }
                                    }
                                }
                            }
                        },
                        "400": {
                            "description": "Invalid progress value",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Error"}
                                }
                            }
                        }
                    }
                }
            },
            "/webhooks": {
                "get": {
                    "summary": "List Webhooks",
                    "description": "List configured webhooks",
                    "tags": ["Webhooks"],
                    "security": [{"ApiKeyAuth": []}],
                    "responses": {
                        "200": {
                            "description": "List of webhooks",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "webhooks": {
                                                "type": "array",
                                                "items": {
                                                    "type": "object",
                                                    "properties": {
                                                        "id": {"type": "integer"},
                                                        "name": {"type": "string"},
                                                        "url": {"type": "string"},
                                                        "events": {"type": "array", "items": {"type": "string"}},
                                                        "is_active": {"type": "boolean"},
                                                        "created_at": {"type": "string", "format": "date-time"}
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                },
                "post": {
                    "summary": "Create Webhook",
                    "description": "Create new webhook",
                    "tags": ["Webhooks"],
                    "security": [{"ApiKeyAuth": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/WebhookRequest"}
                            }
                        }
                    },
                    "responses": {
                        "201": {
                            "description": "Webhook created successfully",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "success": {"type": "boolean"},
                                            "webhook": {
                                                "type": "object",
                                                "properties": {
                                                    "id": {"type": "integer"},
                                                    "name": {"type": "string"},
                                                    "url": {"type": "string"},
                                                    "events": {"type": "array", "items": {"type": "string"}},
                                                    "secret": {"type": "string"}
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    
    return jsonify(spec)

@api_docs_bp.route('/postman-collection')
def postman_collection():
    """Generate Postman collection for API testing."""
    collection = {
        "info": {
            "name": "Construction Scheduler API v2",
            "description": "Comprehensive API for construction project management",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
        },
        "auth": {
            "type": "apikey",
            "apikey": [
                {
                    "key": "key",
                    "value": "X-API-Key",
                    "type": "string"
                },
                {
                    "key": "value",
                    "value": "{{api_key}}",
                    "type": "string"
                }
            ]
        },
        "variable": [
            {
                "key": "base_url",
                "value": f"{request.url_root}api/v2",
                "type": "string"
            },
            {
                "key": "api_key",
                "value": "your-api-key-here",
                "type": "string"
            }
        ],
        "item": [
            {
                "name": "Mobile Authentication",
                "item": [
                    {
                        "name": "Mobile Login",
                        "request": {
                            "method": "POST",
                            "header": [
                                {
                                    "key": "Content-Type",
                                    "value": "application/json"
                                }
                            ],
                            "body": {
                                "mode": "raw",
                                "raw": json.dumps({
                                    "username": "your_username",
                                    "password": "your_password",
                                    "device_id": "unique-device-id",
                                    "device_info": {
                                        "platform": "iOS",
                                        "version": "14.0"
                                    }
                                }, indent=2)
                            },
                            "url": {
                                "raw": "{{base_url}}/mobile/auth/login",
                                "host": ["{{base_url}}"],
                                "path": ["mobile", "auth", "login"]
                            }
                        }
                    }
                ]
            },
            {
                "name": "Mobile App",
                "item": [
                    {
                        "name": "Dashboard",
                        "request": {
                            "method": "GET",
                            "url": {
                                "raw": "{{base_url}}/mobile/dashboard",
                                "host": ["{{base_url}}"],
                                "path": ["mobile", "dashboard"]
                            }
                        }
                    },
                    {
                        "name": "Projects List",
                        "request": {
                            "method": "GET",
                            "url": {
                                "raw": "{{base_url}}/mobile/projects?page=1&per_page=20",
                                "host": ["{{base_url}}"],
                                "path": ["mobile", "projects"],
                                "query": [
                                    {"key": "page", "value": "1"},
                                    {"key": "per_page", "value": "20"}
                                ]
                            }
                        }
                    },
                    {
                        "name": "Tasks List",
                        "request": {
                            "method": "GET",
                            "url": {
                                "raw": "{{base_url}}/mobile/tasks?assigned_only=true",
                                "host": ["{{base_url}}"],
                                "path": ["mobile", "tasks"],
                                "query": [
                                    {"key": "assigned_only", "value": "true"}
                                ]
                            }
                        }
                    },
                    {
                        "name": "Update Task Progress",
                        "request": {
                            "method": "POST",
                            "header": [
                                {
                                    "key": "Content-Type",
                                    "value": "application/json"
                                }
                            ],
                            "body": {
                                "mode": "raw",
                                "raw": json.dumps({
                                    "progress": 75,
                                    "notes": "Making good progress"
                                }, indent=2)
                            },
                            "url": {
                                "raw": "{{base_url}}/mobile/tasks/1/update-progress",
                                "host": ["{{base_url}}"],
                                "path": ["mobile", "tasks", "1", "update-progress"]
                            }
                        }
                    }
                ]
            },
            {
                "name": "Webhooks",
                "item": [
                    {
                        "name": "List Webhooks",
                        "request": {
                            "method": "GET",
                            "url": {
                                "raw": "{{base_url}}/webhooks",
                                "host": ["{{base_url}}"],
                                "path": ["webhooks"]
                            }
                        }
                    },
                    {
                        "name": "Create Webhook",
                        "request": {
                            "method": "POST",
                            "header": [
                                {
                                    "key": "Content-Type",
                                    "value": "application/json"
                                }
                            ],
                            "body": {
                                "mode": "raw",
                                "raw": json.dumps({
                                    "name": "Project Updates",
                                    "url": "https://your-app.com/webhook",
                                    "events": ["task.progress_updated", "project.status_changed"]
                                }, indent=2)
                            },
                            "url": {
                                "raw": "{{base_url}}/webhooks",
                                "host": ["{{base_url}}"],
                                "path": ["webhooks"]
                            }
                        }
                    }
                ]
            }
        ]
    }
    
    return jsonify(collection)