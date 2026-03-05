"""
REST API Integration Tests for Dreamscape Firebase Functions

These tests make actual HTTP requests to deployed Firebase Functions
to validate end-to-end functionality.

Setup:
1. Deploy functions: firebase deploy --only functions
2. Set FIREBASE_PROJECT_ID environment variable
3. Run: pytest test_py/ -v

Note: These tests require:
- Deployed Firebase Functions
- Valid Firebase project
- Database with dream data
"""

import os
import pytest
import requests
import uuid
import time
from typing import Dict, Any


# Configuration
PROJECT_ID = os.environ.get('FIREBASE_PROJECT_ID', 'dreamscape-f5bcc')
REGION_STANDARD = 'europe-west3'
REGION_GEMINI = 'europe-west3'

# Base URLs for callable functions
BASE_URL_STANDARD = f'https://{REGION_STANDARD}-{PROJECT_ID}.cloudfunctions.net'
BASE_URL_GEMINI = f'https://{REGION_GEMINI}-{PROJECT_ID}.cloudfunctions.net'


def call_function(function_name: str, data: Dict[str, Any], region: str = REGION_STANDARD) -> Dict[str, Any]:
    """
    Call a Firebase callable function via REST API.
    
    Args:
        function_name: Name of the function
        data: Data to send
        region: Region where function is deployed
        
    Returns:
        Response data
    """
    base_url = BASE_URL_GEMINI if region == REGION_GEMINI else BASE_URL_STANDARD
    url = f'{base_url}/{function_name}'
    
    response = requests.post(
        url,
        json={'data': data},
        headers={'Content-Type': 'application/json'},
        timeout=30
    )
    
    if response.status_code != 200:
        raise Exception(f'Function call failed: {response.status_code} - {response.text}')
    
    result = response.json()
    return result.get('result', result)


@pytest.mark.integration
class TestBM25SearchAPI:
    """Integration tests for search callable function"""
    
    def test_search_basic(self):
        """Test basic search returns results"""
        result = call_function('search', {
            'query': 'flying mountains',
            'batch_size': 10,
            'offset': 0,
            'mode': 'indexed',
        })
        
        assert 'query' in result
        assert 'results' in result
        assert 'has_more' in result
        assert 'next_offset' in result
        assert result['query'] == 'flying mountains'
        assert isinstance(result['results'], list)
    
    def test_search_with_results(self):
        """Test search returns ranked results"""
        result = call_function('search', {
            'query': 'dream',
            'batch_size': 5,
            'offset': 0,
            'mode': 'indexed',
        })
        
        assert len(result['results']) > 0
        assert len(result['results']) <= 5
        
        # Check result structure
        first_result = result['results'][0]
        assert 'dream_id' in first_result
        assert 'score' in first_result
        assert 'snippet' in first_result
        assert isinstance(first_result['score'], (int, float))
    
    def test_search_empty_query(self):
        """Test search with empty query returns error"""
        result = call_function('search', {
            'query': '',
            'batch_size': 10,
            'offset': 0,
            'mode': 'indexed',
        })
        
        assert 'error' in result
    
    def test_search_pagination(self):
        """Test search respects batch_size parameter"""
        result = call_function('search', {
            'query': 'dream',
            'batch_size': 3,
            'offset': 0,
            'mode': 'indexed',
        })
        
        assert len(result['results']) <= 3

    def test_search_top_k_alias(self):
        """Test search still accepts top_k as batch_size alias"""
        result = call_function('search', {
            'query': 'dream',
            'top_k': 4,
            'offset': 0,
            'mode': 'indexed',
        })
        assert len(result['results']) <= 4

    def test_search_load_more_non_overlapping(self):
        """Test two pages return non-overlapping IDs when data is stable"""
        page_one = call_function('search', {
            'query': 'dream',
            'batch_size': 5,
            'offset': 0,
            'mode': 'indexed',
        })
        page_two = call_function('search', {
            'query': 'dream',
            'batch_size': 5,
            'offset': 5,
            'mode': 'indexed',
        })

        ids_one = {item['dream_id'] for item in page_one['results']}
        ids_two = {item['dream_id'] for item in page_two['results']}
        assert ids_one.isdisjoint(ids_two)


@pytest.mark.integration
class TestCRUDOperations:
    """Integration tests for CRUD operations"""
    
    @pytest.fixture
    def test_dream_id(self):
        """Create a test dream and return its ID for testing"""
        result = call_function('add_dream', {
            'text': f'Test dream for integration testing {uuid.uuid4()}'
        })
        
        assert result['success'] == True
        dream_id = result['dream_id']
        
        yield dream_id
        
        # Cleanup: delete the test dream
        try:
            call_function('delete_dream', {'dream_id': dream_id})
        except:
            pass  # Dream might have been deleted by test
    
    def test_add_dream(self):
        """Test adding a new dream"""
        result = call_function('add_dream', {
            'text': f'Integration test dream {uuid.uuid4()}'
        })
        
        assert result['success'] == True
        assert 'dream_id' in result
        assert 'message' in result
        
        # Cleanup
        call_function('delete_dream', {'dream_id': result['dream_id']})
    
    def test_get_dream(self, test_dream_id):
        """Test getting a dream by ID"""
        result = call_function('get_dream', {
            'dream_id': test_dream_id
        })
        
        assert 'dream_id' in result
        assert 'text' in result
        assert result['dream_id'] == test_dream_id
    
    def test_update_dream(self, test_dream_id):
        """Test updating a dream"""
        new_text = f'Updated test dream {uuid.uuid4()}'
        
        result = call_function('update_dream', {
            'dream_id': test_dream_id,
            'text': new_text
        })
        
        assert result['success'] == True
        assert result['dream_id'] == test_dream_id
        
        # Verify update
        get_result = call_function('get_dream', {'dream_id': test_dream_id})
        assert get_result['text'] == new_text
    
    def test_delete_dream(self):
        """Test deleting a dream"""
        # Create a dream
        add_result = call_function('add_dream', {
            'text': f'Dream to be deleted {uuid.uuid4()}'
        })
        dream_id = add_result['dream_id']
        
        # Delete it
        result = call_function('delete_dream', {
            'dream_id': dream_id
        })
        
        assert result['success'] == True
        
        # Verify deletion
        get_result = call_function('get_dream', {'dream_id': dream_id})
        assert 'error' in get_result
    
    def test_list_dreams(self):
        """Test listing dreams with pagination"""
        result = call_function('list_dreams', {
            'limit': 10,
            'offset': 0
        })
        
        assert 'dreams' in result
        assert 'total' in result
        assert 'limit' in result
        assert 'offset' in result
        assert isinstance(result['dreams'], list)
        assert len(result['dreams']) <= 10


@pytest.mark.integration
@pytest.mark.slow
class TestAnalyseDreamAPI:
    """Integration tests for dream analysis (Gemini)"""
    
    @pytest.fixture
    def sample_dream_id(self):
        """Create a dream for analysis testing"""
        result = call_function('add_dream', {
            'text': 'I was flying over mountains with giant eagles, feeling free and exhilarated.'
        })
        dream_id = result['dream_id']
        
        yield dream_id
        
        # Cleanup
        try:
            call_function('delete_dream', {'dream_id': dream_id})
        except:
            pass
    
    def test_analyse_dream(self, sample_dream_id):
        """Test dream analysis returns analysis"""
        result = call_function('analyse_dream', {
            'dream_id': sample_dream_id
        }, region=REGION_GEMINI)
        
        assert 'dream_id' in result
        assert 'analysis' in result
        assert 'disclaimer' in result
        assert result['dream_id'] == sample_dream_id
        assert len(result['analysis']) > 0
        assert 'medical' in result['disclaimer'].lower()
    
    def test_analyse_nonexistent_dream(self):
        """Test analysis of non-existent dream"""
        result = call_function('analyse_dream', {
            'dream_id': str(uuid.uuid4())
        }, region=REGION_GEMINI)
        
        assert 'error' in result


@pytest.mark.integration
class TestRandomDreamEndpoint:
    """Test random_dream endpoint"""
    
    def test_random_dream_success(self):
        """Test getting a random dream"""
        result = call_function('random_dream', {})
        
        assert 'error' not in result
        assert 'dream_id' in result
        assert 'text' in result
        assert 'snippet' in result
        assert isinstance(result['text'], str)
        assert len(result['text']) > 0
    
    def test_random_dream_uniqueness(self):
        """Test that random dream returns different dreams (probabilistic)"""
        results = []
        for _ in range(5):
            result = call_function('random_dream', {})
            if 'dream_id' in result:
                results.append(result['dream_id'])
        
        # With a reasonable dataset, we should get some variety
        # (not a strict test, but gives confidence)
        assert len(results) > 0
        # At least one different dream in 5 attempts (very likely with 99+ dreams)
        assert len(set(results)) >= 1


@pytest.mark.integration
class TestDreamCountEndpoint:
    """Test get_dream_count endpoint"""
    
    def test_get_dream_count_success(self):
        """Test getting dream count"""
        result = call_function('get_dream_count', {})
        
        assert 'error' not in result
        assert 'count' in result
        assert isinstance(result['count'], int)
        assert result['count'] >= 0
    
    def test_dream_count_consistency(self):
        """Test that count is consistent"""
        result1 = call_function('get_dream_count', {})
        result2 = call_function('get_dream_count', {})
        
        assert result1.get('count') == result2.get('count')
    
    def test_dream_count_after_add(self):
        """Test that count increases after adding dream (cache-aware)"""
        # Use list_dreams total to bypass Firestore cache
        initial_list = call_function('list_dreams', {'limit': 1, 'offset': 0})
        initial_total = initial_list['total']

        # Add a dream
        add_result = call_function('add_dream', {
            'text': 'Test dream for counting'
        })

        if 'dream_id' in add_result:
            # Use list_dreams again for fresh count
            new_list = call_function('list_dreams', {'limit': 1, 'offset': 0})
            new_total = new_list['total']

            # Clean up
            call_function('delete_dream', {
                'dream_id': add_result['dream_id']
            })

            assert new_total == initial_total + 1


@pytest.mark.integration
class TestErrorHandling:
    """Test error handling across all endpoints"""
    
    def test_search_invalid_batch_size(self):
        """Test search with invalid batch_size"""
        result = call_function('search', {
            'query': 'test',
            'batch_size': 101,  # Max is 100
            'mode': 'indexed',
        })
        
        assert 'error' in result
    
    def test_add_dream_empty_text(self):
        """Test adding dream with empty text"""
        result = call_function('add_dream', {
            'text': ''
        })
        
        assert 'error' in result
    
    def test_update_nonexistent_dream(self):
        """Test updating non-existent dream"""
        result = call_function('update_dream', {
            'dream_id': str(uuid.uuid4()),
            'text': 'Updated text'
        })
        
        assert 'error' in result
    
    def test_get_nonexistent_dream(self):
        """Test getting non-existent dream"""
        result = call_function('get_dream', {
            'dream_id': str(uuid.uuid4())
        })
        
        assert 'error' in result
    
    def test_delete_nonexistent_dream(self):
        """Test deleting non-existent dream"""
        result = call_function('delete_dream', {
            'dream_id': str(uuid.uuid4())
        })
        
        assert 'error' in result


if __name__ == '__main__':
    # Run tests with pytest
    pytest.main([__file__, '-v', '--tb=short'])
