"""
Test the edge case where multiple path parameters exist at the same level
and we need backtracking to find the correct route.

Edge Case:
  /users/:id/xyz   -> "Result1"
  /users/:pid/xyz2 -> "Result2"

Query: /users/1/xyz2

Expected: Should match "Result2" with params {':pid': '1'}

Without backtracking: Would incorrectly try :id branch first, fail, and return None
With backtracking: Tries :id, fails, backtracks, tries :pid, succeeds!
"""
from cosell.org.router.router3 import Router


def test_multiple_params_backtracking():
    """Test that backtracking works when multiple path params exist"""
    router = Router()
    
    # Add routes with different path params at same level
    router.add_route("/users/:id/xyz", "Result1")
    router.add_route("/users/:pid/xyz2", "Result2")
    
    print("Route Tree:")
    router.print_tree()
    print("\n" + "="*60 + "\n")
    
    # Test cases
    test_cases = [
        ("/users/1/xyz", "Result1", {":id": "1"}),
        ("/users/1/xyz2", "Result2", {":pid": "1"}),
        ("/users/999/xyz", "Result1", {":id": "999"}),
        ("/users/abc/xyz2", "Result2", {":pid": "abc"}),
    ]
    
    print("Testing Multiple Path Parameter Backtracking:\n")
    all_passed = True
    
    for path, expected_result, expected_params in test_cases:
        result, params = router.match(path)
        passed = result == expected_result and params == expected_params
        
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status} | Path: {path}")
        print(f"       Expected: {expected_result}, {expected_params}")
        print(f"       Got:      {result}, {params}")
        print()
        
        if not passed:
            all_passed = False
    
    return all_passed


def test_complex_scenarios():
    """Test more complex routing scenarios"""
    router = Router()
    
    # Complex route setup
    router.add_route("/api/:version/users/:id", "user_detail")
    router.add_route("/api/:version/users/:userId/posts/:postId", "post_detail")
    router.add_route("/api/v1/users/admin", "admin_page")
    router.add_route("/api/*/debug", "debug_endpoint")
    
    print("="*60)
    print("\nComplex Scenarios:\n")
    
    test_cases = [
        ("/api/v1/users/admin", "admin_page", {}),
        ("/api/v2/users/123", "user_detail", {":version": "v2", ":id": "123"}),
        ("/api/v3/users/456/posts/789", "post_detail", {":version": "v3", ":userId": "456", ":postId": "789"}),
        ("/api/anything/debug", "debug_endpoint", {}),
    ]
    
    all_passed = True
    
    for path, expected_result, expected_params in test_cases:
        result, params = router.match(path)
        passed = result == expected_result and params == expected_params
        
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status} | Path: {path}")
        print(f"       Expected: {expected_result}, {expected_params}")
        print(f"       Got:      {result}, {params}")
        print()
        
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    result1 = test_multiple_params_backtracking()
    result2 = test_complex_scenarios()
    
    print("="*60)
    if result1 and result2:
        print("\n🎉 All tests passed!")
    else:
        print("\n❌ Some tests failed")

