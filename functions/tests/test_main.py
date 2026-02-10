"""
Unit tests for Firebase Cloud Functions.
Tests all callable functions including search, CRUD, and AI analysis.
"""

import pytest
from unittest.mock import patch, MagicMock, Mock
import uuid


class TestBM25SearchFunction:
    """Tests for bm25_search function"""

    @patch('main.get_connection')
    @patch('main.bm25_search_indexed')
    def test_bm25_search_success(self, mock_search, mock_get_conn, mock_callable_request):
        """Test successful search"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "flying mountains", "top_k": 10})
        
        mock_search.return_value = {
            "query": "flying mountains",
            "results": [
                {"dream_id": "uuid-1", "score": 2.5, "snippet": "Flying over mountains"}
            ]
        }
        
        result = bm25_search(request)
        
        assert result["query"] == "flying mountains"
        assert len(result["results"]) == 1
        mock_search.assert_called_once()

    def test_bm25_search_empty_query(self, mock_callable_request):
        """Test search with empty query"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "", "top_k": 10})
        result = bm25_search(request)
        
        assert "error" in result
        assert "required" in result["error"].lower()

    def test_bm25_search_whitespace_query(self, mock_callable_request):
        """Test search with whitespace-only query"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "   ", "top_k": 10})
        result = bm25_search(request)
        
        assert "error" in result
        assert "cannot be empty" in result["error"].lower()

    def test_bm25_search_invalid_top_k_low(self, mock_callable_request):
        """Test search with top_k < 1"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "test", "top_k": 0})
        result = bm25_search(request)
        
        assert "error" in result
        assert "between 1 and 100" in result["error"]

    def test_bm25_search_invalid_top_k_high(self, mock_callable_request):
        """Test search with top_k > 100"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "test", "top_k": 101})
        result = bm25_search(request)
        
        assert "error" in result
        assert "between 1 and 100" in result["error"]

    def test_bm25_search_default_top_k(self, mock_callable_request):
        """Test search uses default top_k when not provided"""
        from main import bm25_search
        
        with patch('main.get_connection'):
            with patch('main.bm25_search_indexed') as mock_search:
                mock_search.return_value = {"query": "test", "results": []}
                
                request = mock_callable_request({"query": "test"})
                bm25_search(request)
                
                # Verify default top_k=20 was used
                call_args = mock_search.call_args
                assert call_args[1]['top_k'] == 20

    @patch('main.get_connection')
    @patch('main.bm25_search_indexed')
    def test_bm25_search_exception_handling(self, mock_search, mock_get_conn, mock_callable_request):
        """Test search handles exceptions gracefully"""
        from main import bm25_search
        
        request = mock_callable_request({"query": "test", "top_k": 10})
        mock_search.side_effect = Exception("Database error")
        
        result = bm25_search(request)
        
        assert "error" in result
        assert "Search failed" in result["error"]


class TestAddDreamFunction:
    """Tests for add_dream function"""

    @patch('main.get_connection')
    @patch('main.uuid.uuid4')
    def test_add_dream_success(self, mock_uuid, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successfully adding a dream"""
        from main import add_dream
        
        request = mock_callable_request({"text": "I had a wonderful dream"})
        conn, cursor = mock_db_connection
        mock_get_conn.return_value = conn
        mock_uuid.return_value = uuid.UUID("550e8400-e29b-41d4-a716-446655440000")
        
        result = add_dream(request)
        
        assert result["success"] == True
        assert result["dream_id"] == "550e8400-e29b-41d4-a716-446655440000"
        assert "successfully" in result["message"].lower()
        cursor.execute.assert_called_once()
        conn.commit.assert_called_once()
        cursor.close.assert_called_once()

    def test_add_dream_empty_text(self, mock_callable_request):
        """Test adding dream with empty text"""
        from main import add_dream
        
        request = mock_callable_request({"text": ""})
        result = add_dream(request)
        
        assert "error" in result
        assert "required" in result["error"].lower()

    def test_add_dream_whitespace_text(self, mock_callable_request):
        """Test adding dream with whitespace-only text"""
        from main import add_dream
        
        request = mock_callable_request({"text": "   "})
        result = add_dream(request)
        
        assert "error" in result
        assert "cannot be empty" in result["error"].lower()

    @patch('main.get_connection')
    def test_add_dream_database_error(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test adding dream handles database errors"""
        from main import add_dream
        
        request = mock_callable_request({"text": "Test dream"})
        conn, cursor = mock_db_connection
        cursor.execute.side_effect = Exception("Database error")
        mock_get_conn.return_value = conn
        
        result = add_dream(request)
        
        assert "error" in result
        assert "Failed to add dream" in result["error"]

    @patch('main.get_connection')
    def test_add_dream_strips_whitespace(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test adding dream strips leading/trailing whitespace"""
        from main import add_dream
        
        request = mock_callable_request({"text": "  Test dream  "})
        conn, cursor = mock_db_connection
        mock_get_conn.return_value = conn
        
        add_dream(request)
        
        # Verify text was stripped
        call_args = cursor.execute.call_args
        assert call_args[0][1][1] == "Test dream"


class TestUpdateDreamFunction:
    """Tests for update_dream function"""

    @patch('main.get_connection')
    def test_update_dream_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successfully updating a dream"""
        from main import update_dream
        
        request = mock_callable_request({
            "dream_id": "uuid-123",
            "text": "Updated dream text"
        })
        conn, cursor = mock_db_connection
        cursor.rowcount = 1  # 1 row affected
        mock_get_conn.return_value = conn
        
        result = update_dream(request)
        
        assert result["success"] == True
        assert result["dream_id"] == "uuid-123"
        assert "successfully" in result["message"].lower()
        cursor.execute.assert_called_once()
        conn.commit.assert_called_once()

    def test_update_dream_missing_id(self, mock_callable_request):
        """Test updating dream without ID"""
        from main import update_dream
        
        request = mock_callable_request({"text": "Updated text"})
        result = update_dream(request)
        
        assert "error" in result
        assert "dream_id" in result["error"].lower()

    def test_update_dream_empty_text(self, mock_callable_request):
        """Test updating dream with empty text"""
        from main import update_dream
        
        request = mock_callable_request({
            "dream_id": "uuid-123",
            "text": ""
        })
        result = update_dream(request)
        
        assert "error" in result
        assert "required" in result["error"].lower()

    @patch('main.get_connection')
    def test_update_dream_not_found(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test updating non-existent dream"""
        from main import update_dream
        
        request = mock_callable_request({
            "dream_id": "uuid-123",
            "text": "Updated text"
        })
        conn, cursor = mock_db_connection
        cursor.rowcount = 0  # No rows affected
        mock_get_conn.return_value = conn
        
        result = update_dream(request)
        
        assert "error" in result
        assert "not found" in result["error"].lower()


class TestDeleteDreamFunction:
    """Tests for delete_dream function"""

    @patch('main.get_connection')
    def test_delete_dream_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successfully deleting a dream"""
        from main import delete_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.rowcount = 1
        mock_get_conn.return_value = conn
        
        result = delete_dream(request)
        
        assert result["success"] == True
        assert result["dream_id"] == "uuid-123"
        assert "successfully" in result["message"].lower()
        cursor.execute.assert_called_once()
        conn.commit.assert_called_once()

    def test_delete_dream_missing_id(self, mock_callable_request):
        """Test deleting dream without ID"""
        from main import delete_dream
        
        request = mock_callable_request({})
        result = delete_dream(request)
        
        assert "error" in result
        assert "dream_id" in result["error"].lower()

    @patch('main.get_connection')
    def test_delete_dream_not_found(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test deleting non-existent dream"""
        from main import delete_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.rowcount = 0
        mock_get_conn.return_value = conn
        
        result = delete_dream(request)
        
        assert "error" in result
        assert "not found" in result["error"].lower()


class TestGetDreamFunction:
    """Tests for get_dream function"""

    @patch('main.get_connection')
    def test_get_dream_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successfully getting a dream"""
        from main import get_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = ("uuid-123", "Dream text content")
        mock_get_conn.return_value = conn
        
        result = get_dream(request)
        
        assert result["dream_id"] == "uuid-123"
        assert result["text"] == "Dream text content"
        cursor.execute.assert_called_once()

    def test_get_dream_missing_id(self, mock_callable_request):
        """Test getting dream without ID"""
        from main import get_dream
        
        request = mock_callable_request({})
        result = get_dream(request)
        
        assert "error" in result
        assert "dream_id" in result["error"].lower()

    @patch('main.get_connection')
    def test_get_dream_not_found(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test getting non-existent dream"""
        from main import get_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = None
        mock_get_conn.return_value = conn
        
        result = get_dream(request)
        
        assert "error" in result
        assert "not found" in result["error"].lower()


class TestListDreamsFunction:
    """Tests for list_dreams function"""

    @patch('main.get_connection')
    def test_list_dreams_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successfully listing dreams"""
        from main import list_dreams
        
        request = mock_callable_request({"limit": 20, "offset": 0})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = (100,)  # Total count
        cursor.fetchall.return_value = [
            ("uuid-1", "Dream text 1"),
            ("uuid-2", "Dream text 2"),
        ]
        mock_get_conn.return_value = conn
        
        result = list_dreams(request)
        
        assert result["total"] == 100
        assert len(result["dreams"]) == 2
        assert result["limit"] == 20
        assert result["offset"] == 0
        assert result["dreams"][0]["dream_id"] == "uuid-1"
        assert result["dreams"][0]["text"] == "Dream text 1"

    @patch('main.get_connection')
    def test_list_dreams_with_snippet(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test dream list includes snippets"""
        from main import list_dreams
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = (1,)
        long_text = "A" * 300
        cursor.fetchall.return_value = [("uuid-1", long_text)]
        mock_get_conn.return_value = conn
        
        result = list_dreams(request)
        
        assert len(result["dreams"][0]["snippet"]) <= 201
        assert result["dreams"][0]["snippet"].endswith("…")

    def test_list_dreams_default_params(self, mock_callable_request):
        """Test list_dreams uses default parameters"""
        from main import list_dreams
        
        with patch('main.get_connection') as mock_conn:
            conn, cursor = MagicMock(), MagicMock()
            cursor.fetchone.return_value = (0,)
            cursor.fetchall.return_value = []
            conn.cursor.return_value = cursor
            mock_conn.return_value = conn
            
            request = mock_callable_request({})
            result = list_dreams(request)
            
            assert result["limit"] == 20
            assert result["offset"] == 0

    def test_list_dreams_invalid_limit_low(self, mock_callable_request):
        """Test list_dreams with invalid limit (too low)"""
        from main import list_dreams
        
        request = mock_callable_request({"limit": 0})
        result = list_dreams(request)
        
        assert "error" in result
        assert "between 1 and 100" in result["error"]

    def test_list_dreams_invalid_limit_high(self, mock_callable_request):
        """Test list_dreams with invalid limit (too high)"""
        from main import list_dreams
        
        request = mock_callable_request({"limit": 101})
        result = list_dreams(request)
        
        assert "error" in result
        assert "between 1 and 100" in result["error"]

    def test_list_dreams_invalid_offset(self, mock_callable_request):
        """Test list_dreams with negative offset"""
        from main import list_dreams
        
        request = mock_callable_request({"offset": -1})
        result = list_dreams(request)
        
        assert "error" in result
        assert "non-negative" in result["error"]


class TestAnalyseDreamFunction:
    """Tests for analyse_dream function"""

    @patch('main.genai.Client')
    @patch('main.get_connection')
    @patch.dict('os.environ', {'GEMINI_API_KEY': 'test-api-key'})
    def test_analyse_dream_success(self, mock_get_conn, mock_genai, mock_callable_request, mock_db_connection):
        """Test successfully analyzing a dream"""
        from main import analyse_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = ("Flying over mountains",)
        mock_get_conn.return_value = conn
        
        # Mock Gemini client
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "**Emotional Tone:** Positive dream...\n**Symbols:** Flying represents freedom..."
        mock_client.models.generate_content.return_value = mock_response
        mock_genai.return_value = mock_client
        
        result = analyse_dream(request)
        
        assert result["dream_id"] == "uuid-123"
        assert "analysis" in result
        assert "disclaimer" in result
        assert "Positive dream" in result["analysis"]

    def test_analyse_dream_missing_id(self, mock_callable_request):
        """Test analyzing dream without ID"""
        from main import analyse_dream
        
        request = mock_callable_request({})
        result = analyse_dream(request)
        
        assert "error" in result
        assert "dream_id" in result["error"].lower()

    @patch('main.get_connection')
    def test_analyse_dream_not_found(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test analyzing non-existent dream"""
        from main import analyse_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = None
        mock_get_conn.return_value = conn
        
        result = analyse_dream(request)
        
        assert "error" in result
        assert "not found" in result["error"].lower()

    @patch('main.get_connection')
    def test_analyse_dream_empty_text(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test analyzing dream with empty text"""
        from main import analyse_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = ("",)
        mock_get_conn.return_value = conn
        
        result = analyse_dream(request)
        
        assert "error" in result
        assert "empty" in result["error"].lower()

    @patch('main.genai.Client')
    @patch('main.get_connection')
    @patch.dict('os.environ', {'GEMINI_API_KEY': 'test-api-key'})
    def test_analyse_dream_gemini_empty_response(self, mock_get_conn, mock_genai, mock_callable_request, mock_db_connection):
        """Test handling of empty Gemini response"""
        from main import analyse_dream
        
        request = mock_callable_request({"dream_id": "uuid-123"})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = ("Dream text",)
        mock_get_conn.return_value = conn
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = ""
        mock_client.models.generate_content.return_value = mock_response
        mock_genai.return_value = mock_client
        
        result = analyse_dream(request)
        
        assert "error" in result
        assert "empty response" in result["error"].lower()


class TestRandomDreamFunction:
    """Tests for random_dream function"""

    @patch('main.get_connection')
    def test_random_dream_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successful random dream retrieval"""
        from main import random_dream
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        test_dream_id = str(uuid.uuid4())
        test_text = "A random dream about flying through clouds and starlight."
        cursor.fetchone.return_value = (test_dream_id, test_text)
        mock_get_conn.return_value = conn
        
        result = random_dream(request)
        
        assert "dream_id" in result
        assert "text" in result
        assert "snippet" in result
        assert result["dream_id"] == test_dream_id
        assert result["text"] == test_text
        cursor.execute.assert_called_once()
        assert "RANDOM()" in cursor.execute.call_args[0][0]

    @patch('main.get_connection')
    def test_random_dream_no_dreams(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test random dream when database is empty"""
        from main import random_dream
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = None
        mock_get_conn.return_value = conn
        
        result = random_dream(request)
        
        assert "error" in result
        assert "no dreams found" in result["error"].lower()

    @patch('main.get_connection')
    def test_random_dream_with_long_text(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test random dream with text longer than snippet size"""
        from main import random_dream
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        test_dream_id = str(uuid.uuid4())
        test_text = "A" * 250  # Longer than 200 chars
        cursor.fetchone.return_value = (test_dream_id, test_text)
        mock_get_conn.return_value = conn
        
        result = random_dream(request)
        
        assert result["text"] == test_text
        assert len(result["snippet"]) == 201  # 200 + ellipsis
        assert result["snippet"].endswith("…")

    @patch('main.get_connection')
    def test_random_dream_database_error(self, mock_get_conn, mock_callable_request):
        """Test random dream with database error"""
        from main import random_dream
        
        request = mock_callable_request({})
        mock_get_conn.side_effect = Exception("Database connection failed")
        
        result = random_dream(request)
        
        assert "error" in result
        assert "failed to get random dream" in result["error"].lower()


class TestGetDreamCountFunction:
    """Tests for get_dream_count function"""

    @patch('main.get_connection')
    def test_get_dream_count_success(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test successful dream count retrieval"""
        from main import get_dream_count
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = (99,)
        mock_get_conn.return_value = conn
        
        result = get_dream_count(request)
        
        assert "count" in result
        assert result["count"] == 99
        cursor.execute.assert_called_once_with("SELECT COUNT(*) FROM dreamscape;")

    @patch('main.get_connection')
    def test_get_dream_count_zero(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test dream count when database is empty"""
        from main import get_dream_count
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = (0,)
        mock_get_conn.return_value = conn
        
        result = get_dream_count(request)
        
        assert "count" in result
        assert result["count"] == 0

    @patch('main.get_connection')
    def test_get_dream_count_large_number(self, mock_get_conn, mock_callable_request, mock_db_connection):
        """Test dream count with large number"""
        from main import get_dream_count
        
        request = mock_callable_request({})
        conn, cursor = mock_db_connection
        cursor.fetchone.return_value = (30801,)
        mock_get_conn.return_value = conn
        
        result = get_dream_count(request)
        
        assert result["count"] == 30801

    @patch('main.get_connection')
    def test_get_dream_count_database_error(self, mock_get_conn, mock_callable_request):
        """Test dream count with database error"""
        from main import get_dream_count
        
        request = mock_callable_request({})
        mock_get_conn.side_effect = Exception("Database unavailable")
        
        result = get_dream_count(request)
        
        assert "error" in result
        assert "failed to get dream count" in result["error"].lower()
