# Pytest configuration and shared fixtures

import pytest
from unittest.mock import MagicMock, Mock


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
