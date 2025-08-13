import requests
import sys
import json
from datetime import datetime
import uuid

class CodeKeeperAPITester:
    def __init__(self, base_url="https://codex-keeper.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.created_snippet_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            test_headers.update(headers)

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        print(f"   Method: {method}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, params=data)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers)

            success = response.status_code == expected_status
            
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_root_endpoint(self):
        """Test root endpoint"""
        success, response = self.run_test(
            "Root Endpoint",
            "GET",
            "",
            200
        )
        return success

    def test_register(self):
        """Test user registration"""
        test_email = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}@example.com"
        test_password = "TestPassword123!"
        
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data={"email": test_email, "password": test_password}
        )
        
        if success and 'id' in response:
            self.user_id = response['id']
            self.test_email = test_email
            self.test_password = test_password
            print(f"   Registered user: {test_email}")
            return True
        return False

    def test_login(self):
        """Test user login"""
        if not hasattr(self, 'test_email'):
            print("❌ Cannot test login - no registered user")
            return False
            
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data={"email": self.test_email, "password": self.test_password}
        )
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            print(f"   Token received: {self.token[:20]}...")
            return True
        return False

    def test_get_current_user(self):
        """Test getting current user info"""
        if not self.token:
            print("❌ Cannot test current user - no token")
            return False
            
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )
        
        if success and 'email' in response:
            print(f"   Current user: {response['email']}")
            return True
        return False

    def test_create_snippet(self):
        """Test creating a code snippet"""
        if not self.token:
            print("❌ Cannot test create snippet - no token")
            return False
            
        snippet_data = {
            "title": "React useState Hook",
            "code": "const [count, setCount] = useState(0);",
            "language": "javascript",
            "description": "Basic state management in React",
            "tags": "react, hooks, state",
            "is_private": True,
            "is_favorite": False
        }
        
        success, response = self.run_test(
            "Create Code Snippet",
            "POST",
            "snippets",
            200,
            data=snippet_data
        )
        
        if success and 'id' in response:
            self.created_snippet_id = response['id']
            print(f"   Created snippet ID: {self.created_snippet_id}")
            return True
        return False

    def test_get_snippets(self):
        """Test getting all snippets"""
        if not self.token:
            print("❌ Cannot test get snippets - no token")
            return False
            
        success, response = self.run_test(
            "Get All Snippets",
            "GET",
            "snippets",
            200
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} snippets")
            return True
        return False

    def test_get_single_snippet(self):
        """Test getting a single snippet"""
        if not self.token or not self.created_snippet_id:
            print("❌ Cannot test get single snippet - no token or snippet ID")
            return False
            
        success, response = self.run_test(
            "Get Single Snippet",
            "GET",
            f"snippets/{self.created_snippet_id}",
            200
        )
        
        if success and 'title' in response:
            print(f"   Retrieved snippet: {response['title']}")
            return True
        return False

    def test_update_snippet(self):
        """Test updating a snippet"""
        if not self.token or not self.created_snippet_id:
            print("❌ Cannot test update snippet - no token or snippet ID")
            return False
            
        update_data = {
            "title": "Updated React useState Hook",
            "is_favorite": True
        }
        
        success, response = self.run_test(
            "Update Snippet",
            "PUT",
            f"snippets/{self.created_snippet_id}",
            200,
            data=update_data
        )
        
        if success and response.get('is_favorite') == True:
            print(f"   Updated snippet title: {response.get('title')}")
            return True
        return False

    def test_search_snippets(self):
        """Test searching snippets"""
        if not self.token:
            print("❌ Cannot test search snippets - no token")
            return False
            
        success, response = self.run_test(
            "Search Snippets",
            "GET",
            "snippets",
            200,
            data={"search": "React"}
        )
        
        if success and isinstance(response, list):
            print(f"   Search returned {len(response)} results")
            return True
        return False

    def test_filter_by_language(self):
        """Test filtering snippets by language"""
        if not self.token:
            print("❌ Cannot test filter snippets - no token")
            return False
            
        success, response = self.run_test(
            "Filter by Language",
            "GET",
            "snippets",
            200,
            data={"language": "javascript"}
        )
        
        if success and isinstance(response, list):
            print(f"   Language filter returned {len(response)} results")
            return True
        return False

    def test_favorites_only(self):
        """Test getting favorites only"""
        if not self.token:
            print("❌ Cannot test favorites - no token")
            return False
            
        success, response = self.run_test(
            "Get Favorites Only",
            "GET",
            "snippets",
            200,
            data={"favorites_only": "true"}
        )
        
        if success and isinstance(response, list):
            print(f"   Favorites filter returned {len(response)} results")
            return True
        return False

    def test_get_languages(self):
        """Test getting available languages"""
        if not self.token:
            print("❌ Cannot test get languages - no token")
            return False
            
        success, response = self.run_test(
            "Get Languages List",
            "GET",
            "snippets/languages/list",
            200
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} languages: {response}")
            return True
        return False

    def test_delete_snippet(self):
        """Test deleting a snippet"""
        if not self.token or not self.created_snippet_id:
            print("❌ Cannot test delete snippet - no token or snippet ID")
            return False
            
        success, response = self.run_test(
            "Delete Snippet",
            "DELETE",
            f"snippets/{self.created_snippet_id}",
            200
        )
        
        if success:
            print(f"   Snippet deleted successfully")
            return True
        return False

    def test_invalid_login(self):
        """Test login with invalid credentials"""
        success, response = self.run_test(
            "Invalid Login",
            "POST",
            "auth/login",
            401,
            data={"email": "invalid@example.com", "password": "wrongpassword"}
        )
        return success

    def test_unauthorized_access(self):
        """Test accessing protected endpoint without token"""
        # Temporarily remove token
        temp_token = self.token
        self.token = None
        
        success, response = self.run_test(
            "Unauthorized Access",
            "GET",
            "snippets",
            401
        )
        
        # Restore token
        self.token = temp_token
        return success

def main():
    print("🚀 Starting Code Keeper API Tests")
    print("=" * 50)
    
    tester = CodeKeeperAPITester()
    
    # Test sequence
    tests = [
        tester.test_root_endpoint,
        tester.test_register,
        tester.test_login,
        tester.test_get_current_user,
        tester.test_create_snippet,
        tester.test_get_snippets,
        tester.test_get_single_snippet,
        tester.test_update_snippet,
        tester.test_search_snippets,
        tester.test_filter_by_language,
        tester.test_favorites_only,
        tester.test_get_languages,
        tester.test_delete_snippet,
        tester.test_invalid_login,
        tester.test_unauthorized_access,
    ]
    
    # Run all tests
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"❌ Test failed with exception: {str(e)}")
    
    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print(f"⚠️  {tester.tests_run - tester.tests_passed} tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())