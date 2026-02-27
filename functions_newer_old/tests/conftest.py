# Pytest configuration and shared fixtures

import pytest
from unittest.mock import MagicMock, Mock, patch
import sys


# Mock Firebase modules before imports
def mock_decorator(*args, **kwargs):
    """Passthrough decorator for Firebase functions"""
    def decorator(func):
        return func
    return decorator


@pytest.fixture(scope='session', autouse=True)
def mock_firebase_modules():
    """Mock Firebase modules at the session level"""
    # Create mock modules
    mock_firebase_admin = MagicMock()
    mock_firebase_functions = MagicMock()
    mock_google_genai = MagicMock()
    
    # Make the decorator a passthrough
    mock_https_fn = MagicMock()
    mock_https_fn.on_call = mock_decorator
    mock_https_fn.CallableRequest = type('CallableRequest', (), {})
    
    mock_firebase_functions.https_fn = mock_https_fn
    
    # Add to sys.modules
    sys.modules['firebase_admin'] = mock_firebase_admin
    sys.modules['firebase_functions'] = mock_firebase_functions
    sys.modules['google.genai'] = mock_google_genai
    
    # Mock the initialize_app function
    mock_firebase_admin.initialize_app = MagicMock()
    
    yield


@pytest.fixture
def mock_db_connection():
    """
    Mock database connection with cursor.
    
    Returns:
        tuple: (connection, cursor) mocks
    """
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value = cursor
    cursor.__enter__ = Mock(return_value=cursor)
    cursor.__exit__ = Mock(return_value=False)
    return conn, cursor


@pytest.fixture
def sample_dreams():
    """
    Sample dream data for testing.
    
    Returns:
        list: List of (dream_id, text) tuples
    """
    return [
        ("550e8400-e29b-41d4-a716-446655440001", "I was flying over tall mountains with eagles"),
        ("550e8400-e29b-41d4-a716-446655440002", "Swimming in the ocean with dolphins and whales"),
        ("550e8400-e29b-41d4-a716-446655440003", "Running through a dark forest at night"),
        ("550e8400-e29b-41d4-a716-446655440004", "Climbing a mountain in the snow"),
        ("550e8400-e29b-41d4-a716-446655440005", "Flying in an airplane over the ocean"),
    ]


@pytest.fixture
def mock_callable_request():
    """
    Mock Firebase callable request.
    
    Returns:
        callable: Function that creates MockRequest with data
    """
    class MockRequest:
        def __init__(self, data):
            self.data = data
            self.auth = None
    
    return MockRequest


@pytest.fixture
def sample_search_results():
    """
    Sample search results for testing.
    
    Returns:
        list: List of (dream_id, text, score) tuples
    """
    return [
        ("550e8400-e29b-41d4-a716-446655440001", "Flying over mountains", 2.5),
        ("550e8400-e29b-41d4-a716-446655440004", "Climbing a mountain", 1.8),
        ("550e8400-e29b-41d4-a716-446655440005", "Flying in an airplane", 1.2),
    ]
