#!/usr/bin/env python
"""
Simple test runner to validate production readiness.
"""

import pytest
import sys
import os
from app import app

def run_basic_tests():
    """Run a subset of critical tests for production readiness."""
    print("🚀 Starting production readiness testing...")
    
    # Basic import test
    try:
        from models import Company, User, Project, Task, Resource
        print("✅ Models imported successfully")
    except Exception as e:
        print(f"❌ Model import failed: {e}")
        return False
    
    # Database connection test
    try:
        with app.app_context():
            companies = Company.query.limit(1).all()
            print("✅ Database connection working")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False
    
    # App configuration test
    try:
        assert app.secret_key is not None
        print("✅ App properly configured")
    except Exception as e:
        print(f"❌ App configuration issue: {e}")
        return False
    
    print("✅ All basic tests passed!")
    return True

def run_security_checks():
    """Run basic security validation."""
    print("\n🔒 Running security checks...")
    
    security_issues = []
    
    # Check for debug mode in production
    if app.debug:
        security_issues.append("Debug mode should be disabled in production")
    
    # Check for secure session configuration
    if not app.secret_key or app.secret_key == 'dev':
        security_issues.append("Weak or default secret key detected")
    
    # Check for CSRF protection
    csrf_enabled = app.config.get('WTF_CSRF_ENABLED', True)
    if not csrf_enabled:
        security_issues.append("CSRF protection disabled")
    
    if security_issues:
        print("❌ Security issues found:")
        for issue in security_issues:
            print(f"   - {issue}")
        return False
    else:
        print("✅ Basic security checks passed")
        return True

if __name__ == "__main__":
    print("Construction Scheduling App - Production Readiness Test")
    print("=" * 60)
    
    basic_passed = run_basic_tests()
    security_passed = run_security_checks()
    
    if basic_passed and security_passed:
        print("\n🎉 System ready for production deployment!")
        sys.exit(0)
    else:
        print("\n⚠️  Issues found - resolve before production deployment")
        sys.exit(1)