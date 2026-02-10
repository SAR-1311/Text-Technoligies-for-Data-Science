import requests
import json


# Firebase callable function endpoint
FUNCTION_URL = "https://bm25-search-7erw6pbjoa-ey.a.run.app"


def test_bm25():
    """Test the BM25 search Firebase function."""
    
    print("Testing BM25 Search Firebase Function\n")
    print("=" * 50)
    
    # Test case 1: Valid query with default top_k
    print("\n[Test 1] Valid query with default top_k")
    payload = {"data": {"query": "flying over mountains"}}
    try:
        response = requests.post(FUNCTION_URL, json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test case 2: Valid query with custom top_k
    print("\n[Test 2] Valid query with custom top_k=5")
    payload = {"data": {"query": "bird migration patterns", "top_k": 5}}
    try:
        response = requests.post(FUNCTION_URL, json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test case 3: Invalid - empty query
    print("\n[Test 3] Invalid: empty query")
    payload = {"data": {"query": ""}}
    try:
        response = requests.post(FUNCTION_URL, json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test case 4: Invalid - top_k out of range
    print("\n[Test 4] Invalid: top_k=150 (exceeds max of 100)")
    payload = {"data": {"query": "test query", "top_k": 150}}
    try:
        response = requests.post(FUNCTION_URL, json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test case 5: Invalid - top_k < 1
    print("\n[Test 5] Invalid: top_k=0")
    payload = {"data": {"query": "test query", "top_k": 0}}
    try:
        response = requests.post(FUNCTION_URL, json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")
    
    print("\n" + "=" * 50)
    print("Tests completed")


if __name__ == "__main__":
    test_bm25()