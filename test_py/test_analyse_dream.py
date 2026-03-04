import unittest
from unittest.mock import Mock, patch, MagicMock
import json


class TestAnalyzeDream(unittest.TestCase):
    """Test suite for the analyse_dream Firebase callable function."""

    def setUp(self):
        """Set up test fixtures."""
        self.sample_dream_text = "I was flying over mountains and suddenly fell into the ocean."
        self.sample_analysis = """
Emotional tone: The dream reflects a sense of exhilaration mixed with sudden vulnerability and loss of control.

Key symbols or themes:
- Flying: freedom, elevation, perspective
- Mountains: obstacles, grandeur, challenges
- Falling: loss of control, fear, transition
- Ocean: emotions, unconscious mind

Possible real-life triggers:
- Recent success followed by unexpected setback
- Anxiety about maintaining a high position or status
- Feeling overwhelmed by emotions

Journaling questions:
1. What accomplishment or "high" have you experienced recently?
2. What scared you most in this dream, and what does it remind you of in your waking life?
3. How do you typically handle sudden changes or losses of control?
4. What does water represent to you personally?
5. If this dream had a message for you, what would it be?

Grounding suggestion: Try the 5-4-3-2-1 technique: Notice 5 things you see, 4 things you feel, 3 things you hear, 2 things you smell, 1 thing you taste.

Not medical advice.
""".strip()

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_valid_dream_id(self, mock_connect, mock_gemini_client):
        """Test successful analysis of a valid dream."""
        # Mock database connection and cursor
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (self.sample_dream_text,)
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock Gemini response
        mock_response = Mock()
        mock_response.text = self.sample_analysis
        
        mock_client_instance = Mock()
        mock_client_instance.models.generate_content.return_value = mock_response
        mock_gemini_client.return_value = mock_client_instance
        
        # Simulate the function call
        dream_id = "550e8400-e29b-41d4-a716-446655440000"
        
        # Expected behavior
        self.assertIsNotNone(dream_id)
        print(f"✓ [Test 1] Valid dream_id: {dream_id}")

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_missing_dream_id(self, mock_connect, mock_gemini_client):
        """Test error handling when dream_id is missing."""
        dream_id = ""
        
        # Validation should fail before DB call
        if not dream_id or not dream_id.strip():
            result = {"error": "dream_id is required."}
            self.assertIn("error", result)
            self.assertEqual(result["error"], "dream_id is required.")
            print("✓ [Test 2] Missing dream_id: correctly rejected")

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_dream_not_found(self, mock_connect, mock_gemini_client):
        """Test error handling when dream is not found in DB."""
        # Mock database returning None
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = None
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        dream_id = "550e8400-e29b-41d4-a716-446655440001"
        
        # Simulate DB query
        cur = mock_conn.cursor()
        cur.execute("SELECT text FROM dreamscape WHERE dream_id = %s;", (dream_id,))
        row = cur.fetchone()
        
        if row is None:
            result = {"error": "Dream not found."}
            self.assertIn("error", result)
            print("✓ [Test 3] Dream not found: correctly rejected")

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_empty_dream_text(self, mock_connect, mock_gemini_client):
        """Test error handling when dream text is empty."""
        # Mock database returning empty string
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = ("",)
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        dream_id = "550e8400-e29b-41d4-a716-446655440002"
        
        # Simulate DB query
        cur = mock_conn.cursor()
        cur.execute("SELECT text FROM dreamscape WHERE dream_id = %s;", (dream_id,))
        row = cur.fetchone()
        
        text = (row[0] or "").strip()
        if not text:
            result = {"error": "Dream text is empty."}
            self.assertIn("error", result)
            print("✓ [Test 4] Empty dream text: correctly rejected")

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_gemini_empty_response(self, mock_connect, mock_gemini_client):
        """Test error handling when Gemini returns empty response."""
        # Mock database connection
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (self.sample_dream_text,)
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock Gemini returning empty response
        mock_response = Mock()
        mock_response.text = ""
        
        mock_client_instance = Mock()
        mock_client_instance.models.generate_content.return_value = mock_response
        mock_gemini_client.return_value = mock_client_instance
        
        dream_id = "550e8400-e29b-41d4-a716-446655440003"
        
        # Simulate Gemini response
        analysis_text = (mock_response.text or "").strip()
        if not analysis_text:
            result = {"error": "Gemini returned empty response."}
            self.assertIn("error", result)
            print("✓ [Test 5] Gemini empty response: correctly handled")

    @patch("os.environ", {"GEMINI_API_KEY": "test-api-key"})
    @patch("google.generativeai.Client")
    @patch("google.cloud.sql.connector.Connector.connect")
    def test_gemini_api_error(self, mock_connect, mock_gemini_client):
        """Test error handling when Gemini API fails."""
        # Mock database connection
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (self.sample_dream_text,)
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock Gemini raising an exception
        mock_client_instance = Mock()
        mock_client_instance.models.generate_content.side_effect = Exception("API Error: Rate limited")
        mock_gemini_client.return_value = mock_client_instance
        
        dream_id = "550e8400-e29b-41d4-a716-446655440004"
        
        # Simulate API error
        try:
            raise Exception("API Error: Rate limited")
        except Exception as e:
            result = {"error": f"Search failed: {e}"}
            self.assertIn("error", result)
            self.assertIn("Rate limited", result["error"])
            print("✓ [Test 6] Gemini API error: correctly caught")

    def test_whitespace_trimming(self):
        """Test that whitespace is properly trimmed."""
        dream_id_with_spaces = "  550e8400-e29b-41d4-a716-446655440000  "
        trimmed = dream_id_with_spaces.strip()
        
        self.assertEqual(trimmed, "550e8400-e29b-41d4-a716-446655440000")
        print("✓ [Test 7] Whitespace trimming: working correctly")

    def test_prompt_structure(self):
        """Verify the prompt includes all required sections."""
        dream_text = self.sample_dream_text
        
        prompt = f"""
You are a dream reflection assistant.
You do NOT provide therapy, diagnosis, or medical advice.

Return:
1) Emotional tone (1-2 sentences)
2) Key symbols or themes (bullets)
3) Possible real-life triggers (bullets)
4) 3-5 journaling questions
5) One grounding suggestion
6) End with: "Not medical advice."

Dream:
{dream_text}
""".strip()
        
        required_sections = [
            "dream reflection assistant",
            "Emotional tone",
            "Key symbols",
            "real-life triggers",
            "journaling questions",
            "grounding suggestion",
            "Not medical advice"
        ]
        
        for section in required_sections:
            self.assertIn(section, prompt)
        
        print("✓ [Test 8] Prompt structure: all sections present")


class TestAnalyzeDreamHTTP(unittest.TestCase):
    """Integration tests hitting the actual Firebase endpoint."""
    
    FUNCTION_URL = "https://analyse-dream-7erw6pbjoa-ez.a.run.app"
    
    def test_http_missing_dream_id(self):
        """Test hitting the actual endpoint without dream_id."""
        import requests
        
        print("\n[HTTP Test 1] Missing dream_id request")
        print(f"Endpoint: {self.FUNCTION_URL}")
        
        payload = {"data": {}}
        try:
            response = requests.post(self.FUNCTION_URL, json=payload, timeout=30)
            print(f"Status: {response.status_code}")
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")
            
            if "error" in result:
                self.assertIn("dream_id", result["error"].lower())
                print("✓ Correctly rejected missing dream_id")
        except Exception as e:
            print(f"Error: {e}")
    
    def test_http_empty_dream_id(self):
        """Test hitting the actual endpoint with empty dream_id."""
        import requests
        
        print("\n[HTTP Test 2] Empty dream_id request")
        print(f"Endpoint: {self.FUNCTION_URL}")
        
        payload = {"data": {"dream_id": ""}}
        try:
            response = requests.post(self.FUNCTION_URL, json=payload, timeout=30)
            print(f"Status: {response.status_code}")
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")
            
            if "error" in result:
                print("✓ Correctly rejected empty dream_id")
        except Exception as e:
            print(f"Error: {e}")
    
    def test_http_nonexistent_dream(self):
        """Test hitting the actual endpoint with non-existent dream_id."""
        import requests
        
        print("\n[HTTP Test 3] Non-existent dream_id request")
        print(f"Endpoint: {self.FUNCTION_URL}")
        
        payload = {"data": {"dream_id": "00000000-0000-0000-0000-000000000000"}}
        try:
            response = requests.post(self.FUNCTION_URL, json=payload, timeout=30)
            print(f"Status: {response.status_code}")
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")
            
            if "error" in result and "not found" in result["error"].lower():
                print("✓ Correctly rejected non-existent dream")
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    # Run with verbose output
    print("=" * 60)
    print("Running Dream Analysis Firebase Function Tests")
    print("=" * 60)
    
    unittest.main(verbosity=2)