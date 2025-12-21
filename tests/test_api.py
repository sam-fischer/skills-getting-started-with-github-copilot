"""
Tests for the High School Management System API
"""

import copy
import pytest
from fastapi.testclient import TestClient
from src.app import app, activities


@pytest.fixture
def client():
    """Create a test client"""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_activities():
    """Reset activities data before each test and restore after"""
    # Save the original state
    original_activities = copy.deepcopy(activities)
    
    # Setup: Reset to test state
    activities.clear()
    activities.update({
        "Soccer Team": {
            "description": "Join the varsity soccer team for practice and competitive matches",
            "schedule": "Mondays, Wednesdays, Fridays, 4:00 PM - 6:00 PM",
            "max_participants": 25,
            "participants": ["alex@mergington.edu", "sarah@mergington.edu"]
        },
        "Basketball Club": {
            "description": "Improve your basketball skills and play in inter-school tournaments",
            "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
            "max_participants": 15,
            "participants": ["james@mergington.edu"]
        },
        "Drama Club": {
            "description": "Participate in theatrical productions and develop acting skills",
            "schedule": "Wednesdays, 3:30 PM - 5:30 PM",
            "max_participants": 25,
            "participants": []
        }
    })
    
    # Yield control to the test
    yield
    
    # Teardown: Restore original state
    activities.clear()
    activities.update(original_activities)


class TestGetActivities:
    """Tests for GET /activities endpoint"""

    def test_get_activities_success(self, client):
        """Test getting all activities"""
        response = client.get("/activities")
        assert response.status_code == 200
        data = response.json()
        assert "Soccer Team" in data
        assert "Basketball Club" in data
        assert len(data["Soccer Team"]["participants"]) == 2
        assert "alex@mergington.edu" in data["Soccer Team"]["participants"]

    def test_activities_structure(self, client):
        """Test that activities have correct structure"""
        response = client.get("/activities")
        data = response.json()
        
        for activity_name, activity_data in data.items():
            assert "description" in activity_data
            assert "schedule" in activity_data
            assert "max_participants" in activity_data
            assert "participants" in activity_data
            assert isinstance(activity_data["participants"], list)


class TestSignup:
    """Tests for POST /activities/{activity_name}/signup endpoint"""

    def test_signup_success(self, client):
        """Test successful signup"""
        response = client.post(
            "/activities/Drama%20Club/signup?email=newstudent@mergington.edu"
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "newstudent@mergington.edu" in data["message"]
        assert "Drama Club" in data["message"]

        # Verify participant was added
        activities_response = client.get("/activities")
        activities_data = activities_response.json()
        assert "newstudent@mergington.edu" in activities_data["Drama Club"]["participants"]

    def test_signup_duplicate(self, client):
        """Test signup when already registered"""
        response = client.post(
            "/activities/Soccer%20Team/signup?email=alex@mergington.edu"
        )
        assert response.status_code == 400
        data = response.json()
        assert "already signed up" in data["detail"].lower()

    def test_signup_nonexistent_activity(self, client):
        """Test signup for non-existent activity"""
        response = client.post(
            "/activities/Nonexistent%20Activity/signup?email=student@mergington.edu"
        )
        assert response.status_code == 404
        data = response.json()
        assert "not found" in data["detail"].lower()

    def test_signup_increases_participant_count(self, client):
        """Test that signup increases participant count"""
        # Get initial count
        response = client.get("/activities")
        initial_count = len(response.json()["Drama Club"]["participants"])
        
        # Sign up new student
        client.post("/activities/Drama%20Club/signup?email=student@mergington.edu")
        
        # Verify count increased
        response = client.get("/activities")
        new_count = len(response.json()["Drama Club"]["participants"])
        assert new_count == initial_count + 1

    def test_signup_at_max_capacity(self, client):
        """Test signup when activity has reached maximum capacity"""
        # Basketball Club has max_participants of 15, currently has 1 participant
        # Fill up the activity to max capacity
        for i in range(2, 16):  # Add 14 more students to reach 15 total
            response = client.post(
                f"/activities/Basketball%20Club/signup?email=student{i}@mergington.edu"
            )
            assert response.status_code == 200
        
        # Verify activity is at capacity
        response = client.get("/activities")
        data = response.json()
        assert len(data["Basketball Club"]["participants"]) == 15
        
        # Attempt to sign up one more student
        response = client.post(
            "/activities/Basketball%20Club/signup?email=toolate@mergington.edu"
        )
        assert response.status_code == 400
        data = response.json()
        assert "full" in data["detail"].lower()


class TestUnregister:
    """Tests for POST /activities/{activity_name}/unregister endpoint"""

    def test_unregister_success(self, client):
        """Test successful unregistration"""
        response = client.post(
            "/activities/Soccer%20Team/unregister?email=alex@mergington.edu"
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "alex@mergington.edu" in data["message"]
        assert "Soccer Team" in data["message"]

        # Verify participant was removed
        activities_response = client.get("/activities")
        activities_data = activities_response.json()
        assert "alex@mergington.edu" not in activities_data["Soccer Team"]["participants"]

    def test_unregister_not_registered(self, client):
        """Test unregister when not registered"""
        response = client.post(
            "/activities/Drama%20Club/unregister?email=notregistered@mergington.edu"
        )
        assert response.status_code == 400
        data = response.json()
        assert "not signed up" in data["detail"].lower()

    def test_unregister_nonexistent_activity(self, client):
        """Test unregister from non-existent activity"""
        response = client.post(
            "/activities/Nonexistent%20Activity/unregister?email=student@mergington.edu"
        )
        assert response.status_code == 404
        data = response.json()
        assert "not found" in data["detail"].lower()

    def test_unregister_decreases_participant_count(self, client):
        """Test that unregister decreases participant count"""
        # Get initial count
        response = client.get("/activities")
        initial_count = len(response.json()["Soccer Team"]["participants"])
        
        # Unregister a student
        client.post("/activities/Soccer%20Team/unregister?email=alex@mergington.edu")
        
        # Verify count decreased
        response = client.get("/activities")
        new_count = len(response.json()["Soccer Team"]["participants"])
        assert new_count == initial_count - 1

    def test_signup_after_unregister(self, client):
        """Test that a student can sign up again after unregistering"""
        # Unregister
        client.post("/activities/Soccer%20Team/unregister?email=alex@mergington.edu")
        
        # Sign up again
        response = client.post("/activities/Soccer%20Team/signup?email=alex@mergington.edu")
        assert response.status_code == 200
        
        # Verify participant is in the list
        activities_response = client.get("/activities")
        activities_data = activities_response.json()
        assert "alex@mergington.edu" in activities_data["Soccer Team"]["participants"]


class TestRootEndpoint:
    """Tests for root endpoint"""

    def test_root_redirects(self, client):
        """Test that root redirects to static/index.html"""
        response = client.get("/", follow_redirects=False)
        assert response.status_code == 307 or response.status_code == 302
        assert "/static/index.html" in response.headers["location"]


class TestEmailValidation:
    """Tests for email validation"""

    def test_signup_with_invalid_email_format(self, client):
        """Test signup with invalid email format"""
        response = client.post(
            "/activities/Drama%20Club/signup?email=invalidemail"
        )
        assert response.status_code == 400
        data = response.json()
        assert "invalid email format" in data["detail"].lower()

    def test_signup_with_wrong_domain(self, client):
        """Test signup with wrong domain"""
        response = client.post(
            "/activities/Drama%20Club/signup?email=student@example.com"
        )
        assert response.status_code == 400
        data = response.json()
        assert "mergington.edu" in data["detail"].lower()

    def test_signup_with_malicious_characters(self, client):
        """Test signup with potentially malicious characters"""
        malicious_emails = [
            "student<script>@mergington.edu",
            "student;drop@mergington.edu",
            "student'@mergington.edu",
            "student\"@mergington.edu",
        ]
        for email in malicious_emails:
            response = client.post(
                f"/activities/Drama%20Club/signup?email={email}"
            )
            assert response.status_code == 400
            data = response.json()
            assert "invalid" in data["detail"].lower()

    def test_unregister_with_invalid_email_format(self, client):
        """Test unregister with invalid email format"""
        response = client.post(
            "/activities/Soccer%20Team/unregister?email=invalidemail"
        )
        assert response.status_code == 400
        data = response.json()
        assert "invalid email format" in data["detail"].lower()

    def test_unregister_with_wrong_domain(self, client):
        """Test unregister with wrong domain"""
        response = client.post(
            "/activities/Soccer%20Team/unregister?email=student@example.com"
        )
        assert response.status_code == 400
        data = response.json()
        assert "mergington.edu" in data["detail"].lower()

    def test_valid_mergington_email_accepted(self, client):
        """Test that valid mergington.edu emails are accepted"""
        response = client.post(
            "/activities/Drama%20Club/signup?email=validstudent@mergington.edu"
        )
        assert response.status_code == 200
