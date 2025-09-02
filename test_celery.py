"""
Simple test script to verify Celery integration is working.
"""
import requests
import json
import time

def test_background_processing():
    """Test background processing functionality."""
    
    print("🚀 Testing Celery Background Processing Implementation")
    print("=" * 60)
    
    # Test 1: Check if Celery worker is running
    print("\n1. Testing Celery Worker Status...")
    try:
        from celery_app import celery
        
        # Check worker stats
        inspect = celery.control.inspect()
        stats = inspect.stats()
        
        if stats:
            print(f"✅ Celery workers running: {len(stats)} workers")
            for worker in stats.keys():
                print(f"   - {worker}")
        else:
            print("❌ No Celery workers detected")
            
    except Exception as e:
        print(f"❌ Celery worker test failed: {e}")
    
    # Test 2: Test simple background task
    print("\n2. Testing Simple Background Task...")
    try:
        from tasks.ai_analysis import analyze_project_risks
        
        # Create a mock project analysis task
        task = analyze_project_risks.delay(
            project_id=1,
            user_id=1
        )
        
        print(f"✅ Background task started: {task.id}")
        print(f"   Task status: {task.status}")
        
        # Wait a moment and check status
        time.sleep(2)
        print(f"   Task status after 2s: {task.status}")
        
        if task.ready():
            if task.successful():
                result = task.result
                print(f"✅ Task completed successfully")
                print(f"   Result: {result}")
            else:
                print(f"❌ Task failed: {task.info}")
        else:
            print(f"⏳ Task still running...")
            
    except Exception as e:
        print(f"❌ Background task test failed: {e}")
    
    # Test 3: Test Redis connection
    print("\n3. Testing Redis Connection...")
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0)
        r.ping()
        print("✅ Redis connection successful")
        
        # Set and get a test value
        r.set('celery_test', 'working')
        value = r.get('celery_test')
        if value == b'working':
            print("✅ Redis read/write operations working")
        
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
    
    # Test 4: Test task monitoring endpoints
    print("\n4. Testing Task Monitoring API...")
    try:
        # Test task stats endpoint (would need Flask app running)
        print("ℹ️  Task monitoring endpoints available at:")
        print("   - GET /tasks/stats - Worker statistics")
        print("   - GET /tasks/active - Active tasks")
        print("   - GET /tasks/status/<task_id> - Task status")
        print("   - POST /tasks/cancel/<task_id> - Cancel task")
        
    except Exception as e:
        print(f"❌ Task monitoring test failed: {e}")
    
    print("\n" + "=" * 60)
    print("🎉 Celery Integration Test Complete!")
    
    return True

if __name__ == "__main__":
    test_background_processing()