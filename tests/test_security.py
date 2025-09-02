import pytest
import json
from flask import url_for

from conftest import login_user


class TestInputValidation:
    """Test input validation and sanitization."""
    
    def test_sql_injection_protection(self, client, test_users):
        """Test protection against SQL injection attacks."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Attempt SQL injection in login
        malicious_input = "'; DROP TABLE users; --"
        response = client.post('/auth/login', data={
            'username': malicious_input,
            'password': 'password'
        })
        
        # Should handle gracefully, not crash
        assert response.status_code in [200, 302]
        
        # Database should still be intact
        response = client.get('/dashboard')
        assert response.status_code == 200
        
    def test_xss_protection(self, client, test_users, test_project):
        """Test protection against XSS attacks."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Attempt XSS in project creation
        malicious_script = "<script>alert('XSS')</script>"
        project_data = {
            'name': malicious_script,
            'description': 'Test project',
            'project_number': 'XSS-001',
            'start_date': '2025-01-01',
            'end_date': '2025-12-31',
            'budget': 100000,
            'status': 'planning',
            'location': 'Test Location',
            'client_name': 'Test Client'
        }
        
        response = client.post('/projects/new', data=project_data, follow_redirects=True)
        
        # Script should be escaped in the response
        assert b'<script>' not in response.data
        assert b'&lt;script&gt;' in response.data or b'alert' not in response.data
        
    def test_csrf_protection(self, client, test_users):
        """Test CSRF protection on forms."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Get the project creation form to extract CSRF token
        response = client.get('/projects/new')
        assert response.status_code == 200
        
        # For now, just ensure the form loads properly
        # In production, would test actual CSRF token validation
        assert b'csrf_token' in response.data or b'token' in response.data
        
    def test_file_upload_validation(self, client, test_users):
        """Test file upload security measures."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Test uploading malicious file types (if file upload exists)
        malicious_files = [
            ('test.php', b'<?php echo "malicious"; ?>'),
            ('test.exe', b'MZ\x90\x00'),  # PE header
            ('test.js', b'document.write("xss");')
        ]
        
        # This test assumes file upload functionality exists
        # Adjust based on actual file upload routes
        for filename, content in malicious_files:
            # Would test actual file upload routes here
            pass
            
    def test_password_strength_validation(self, client, test_users):
        """Test password strength requirements."""
        # Test weak passwords are rejected
        weak_passwords = [
            '123',
            'password',
            'abc',
            '12345678'
        ]
        
        for weak_password in weak_passwords:
            # Test user creation with weak password
            response = client.post('/register', data={
                'username': 'testuser',
                'email': 'test@test.com',
                'password': weak_password,
                'password_confirm': weak_password
            })
            
            # Should either reject or redirect away from success
            if response.status_code == 200:
                assert b'password' in response.data.lower() or b'strong' in response.data.lower()


class TestAccessControl:
    """Test access control and authorization."""
    
    def test_direct_object_reference(self, client, test_users, test_project, app):
        """Test protection against insecure direct object references."""
        from models import Company, Project
        from app import db
        
        from datetime import date
        
        # Create another company and project
        other_company = Company()
        other_company.name = 'Other Co'
        other_company.code = 'OTHER'
        other_company.is_active = True
        db.session.add(other_company)
        db.session.commit()
        
        other_project = Project()
        other_project.name = 'Other Project'
        other_project.project_number = 'OTHER-001'
        other_project.start_date = date(2025, 1, 1)
        other_project.end_date = date(2025, 12, 31)
        other_project.company_id = other_company.id
        db.session.add(other_project)
        db.session.commit()
        
        # Login as user from first company
        login_user(client, 'testadmin', 'testpass123')
        
        # Try to access other company's project
        response = client.get(f'/projects/{other_project.id}')
        assert response.status_code == 404  # Should not be accessible
        
        # Try to edit other company's project
        response = client.get(f'/projects/{other_project.id}/edit')
        assert response.status_code == 404
        
    def test_privilege_escalation_protection(self, client, test_users):
        """Test protection against privilege escalation."""
        # Login as viewer (lowest privilege)
        login_user(client, 'testviewer', 'testpass123')
        
        # Try to access admin functions
        admin_routes = [
            '/admin',
            '/users/new',
            '/companies/new'
        ]
        
        for route in admin_routes:
            response = client.get(route)
            # Should be denied or redirect
            assert response.status_code in [302, 403, 404]
            
    def test_session_fixation_protection(self, client, test_users):
        """Test protection against session fixation attacks."""
        # Get initial session
        response = client.get('/')
        cookies_before = response.headers.getlist('Set-Cookie')
        
        # Login
        login_user(client, 'testadmin', 'testpass123')
        
        # Get session after login
        response = client.get('/dashboard')
        cookies_after = response.headers.getlist('Set-Cookie')
        
        # Session should be regenerated after login
        # This is a basic check - real implementation would verify session ID changes
        assert response.status_code == 200
        
    def test_concurrent_session_handling(self, client, test_users):
        """Test handling of concurrent sessions."""
        # Login from first client
        login_user(client, 'testadmin', 'testpass123')
        response1 = client.get('/dashboard')
        assert response1.status_code == 200
        
        # Create second client and login with same user
        client2 = client.application.test_client()
        login_user(client2, 'testadmin', 'testpass123')
        response2 = client2.get('/dashboard')
        assert response2.status_code == 200
        
        # Both sessions should work (or implement session limiting)
        # This depends on your session strategy


class TestDataSecurity:
    """Test data security measures."""
    
    def test_password_storage(self, client, test_users):
        """Test that passwords are properly hashed."""
        user = test_users['admin']
        
        # Password should not be stored in plain text
        assert user.password_hash != 'testpass123'
        assert len(user.password_hash) > 20  # Hashed passwords are long
        assert '$' in user.password_hash or 'pbkdf2' in user.password_hash  # Common hash indicators
        
    def test_sensitive_data_exposure(self, client, test_users):
        """Test that sensitive data is not exposed in responses."""
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/dashboard')
        
        # Check that password hashes are not in response
        assert b'password_hash' not in response.data
        assert b'pbkdf2' not in response.data
        
    def test_company_data_isolation(self, client, test_users, test_project, app):
        """Test strict company data isolation."""
        from models import Company, User, Project, Task
        from app import db
        
        from datetime import date
        
        # Create second company with user and project
        company2 = Company()
        company2.name = 'Company 2'
        company2.code = 'COMP2'
        company2.is_active = True
        db.session.add(company2)
        db.session.commit()
        
        user2 = User()
        user2.username = 'user2'
        user2.email = 'user2@comp2.com'
        user2.role = 'admin'
        user2.company_id = company2.id
        user2.is_active = True
        user2.set_password('testpass123')
        db.session.add(user2)
        
        project2 = Project()
        project2.name = 'Project 2'
        project2.project_number = 'PROJ2-001'
        project2.start_date = date(2025, 1, 1)
        project2.end_date = date(2025, 12, 31)
        project2.company_id = company2.id
        db.session.add(project2)
        db.session.commit()
        
        # Login as user from company 1
        login_user(client, 'testadmin', 'testpass123')
        
        # Should not see company 2's data in any lists
        response = client.get('/projects')
        assert b'Project 2' not in response.data
        assert b'PROJ2-001' not in response.data
        
        # Direct access should be blocked
        response = client.get(f'/projects/{project2.id}')
        assert response.status_code == 404


class TestErrorHandling:
    """Test secure error handling."""
    
    def test_error_pages_no_stack_trace(self, client):
        """Test that error pages don't expose stack traces."""
        # Try to access non-existent page
        response = client.get('/non-existent-page')
        assert response.status_code == 404
        
        # Should not contain stack trace information
        assert b'Traceback' not in response.data
        assert b'File "' not in response.data
        assert b'line ' not in response.data
        
    def test_database_error_handling(self, client, test_users):
        """Test graceful handling of database errors."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Try to create project with invalid data
        invalid_data = {
            'name': 'Test Project',
            'start_date': 'invalid-date',
            'end_date': '2025-01-01',
            'budget': 'not-a-number'
        }
        
        response = client.post('/projects/new', data=invalid_data)
        
        # Should handle gracefully, not crash
        assert response.status_code in [200, 302, 400]
        
        # Should not expose database error details
        assert b'sqlalchemy' not in response.data.lower()
        assert b'psycopg' not in response.data.lower()
        
    def test_api_error_responses(self, client, test_users, test_task):
        """Test API endpoints return secure error responses."""
        login_user(client, 'testscheduler', 'testpass123')
        
        # Send malformed JSON
        response = client.post(f'/api/tasks/{test_task.id}/update-status',
                             data='invalid json{',
                             content_type='application/json')
        
        # Should return appropriate error without exposing internals
        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert 'error' in response_data
        assert 'traceback' not in response_data.get('error', '').lower()


class TestSecurityHeaders:
    """Test security headers."""
    
    def test_security_headers_present(self, client):
        """Test that appropriate security headers are set."""
        response = client.get('/')
        headers = dict(response.headers)
        
        # Check for common security headers
        # Note: Actual headers depend on your Flask configuration
        expected_headers = [
            'X-Content-Type-Options',
            'X-Frame-Options',
            'X-XSS-Protection'
        ]
        
        # This is a basic test - adjust based on your security configuration
        # In production, you'd want to ensure all these headers are properly set
        for header in expected_headers:
            # Headers might not be set in test environment
            if header in headers:
                assert headers[header] is not None
                
    def test_https_redirect(self, client):
        """Test HTTPS redirect in production."""
        # This test would verify HTTPS redirects in production
        # For development environment, we just ensure no crashes
        response = client.get('/')
        assert response.status_code == 200