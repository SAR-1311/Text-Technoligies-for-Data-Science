"""
Unit tests for BM25 search functionality.
Tests tokenization, search algorithms, and ranking.
"""

import pytest
from bm25 import (
    tokenise,
    _term_frequencies,
    _bm25_idf,
    _bm25_term_score,
    bm25_search_indexed,
    SearchHit,
)


class TestTokenise:
    """Tests for tokenise function"""

    def test_tokenise_basic(self):
        """Test basic tokenization with stopword removal"""
        result = tokenise("Flying over the mountains")
        assert result == ["flying", "over", "mountains"]

    def test_tokenise_no_stopwords(self):
        """Test tokenization keeping stopwords"""
        result = tokenise("the big dog", drop_stopwords=False)
        assert "the" in result
        assert "big" in result
        assert "dog" in result

    def test_tokenise_empty(self):
        """Test tokenization of empty string"""
        result = tokenise("")
        assert result == []

    def test_tokenise_only_stopwords(self):
        """Test tokenization of only stopwords"""
        result = tokenise("the and or but if")
        assert result == []

    def test_tokenise_mixed_case(self):
        """Test tokenization handles mixed case"""
        result = tokenise("Flying OVER Mountains")
        assert result == ["flying", "over", "mountains"]

    def test_tokenise_numbers(self):
        """Test tokenization handles numbers"""
        result = tokenise("dream 123 test 456", drop_stopwords=False)
        assert "123" in result
        assert "456" in result
        assert "dream" in result
        assert "test" in result

    def test_tokenise_special_chars(self):
        """Test tokenization removes special characters"""
        result = tokenise("hello! world? test.", drop_stopwords=False)
        assert result == ["hello", "world", "test"]

    def test_tokenise_multiple_spaces(self):
        """Test tokenization handles multiple spaces"""
        result = tokenise("flying    over     mountains")
        assert result == ["flying", "over", "mountains"]


class TestTermFrequencies:
    """Tests for _term_frequencies helper"""

    def test_term_frequencies_basic(self):
        """Test term frequency counting"""
        tokens = ["flying", "mountains", "flying", "sky"]
        query_terms = {"flying", "mountains"}
        result = _term_frequencies(tokens, query_terms)
        assert result == {"flying": 2, "mountains": 1}

    def test_term_frequencies_no_matches(self):
        """Test term frequencies with no matching terms"""
        tokens = ["swimming", "ocean"]
        query_terms = {"flying", "mountains"}
        result = _term_frequencies(tokens, query_terms)
        assert result == {}

    def test_term_frequencies_empty_tokens(self):
        """Test term frequencies with empty tokens"""
        tokens = []
        query_terms = {"flying"}
        result = _term_frequencies(tokens, query_terms)
        assert result == {}


class TestBM25IDF:
    """Tests for BM25 IDF calculation"""

    def test_bm25_idf_basic(self):
        """Test BM25 IDF calculation"""
        idf = _bm25_idf(n_docs=100, df=10)
        assert idf > 0
        assert isinstance(idf, float)

    def test_bm25_idf_rare_term(self):
        """Test IDF is higher for rare terms"""
        idf_rare = _bm25_idf(n_docs=100, df=1)
        idf_common = _bm25_idf(n_docs=100, df=50)
        assert idf_rare > idf_common

    def test_bm25_idf_all_docs(self):
        """Test IDF when term appears in all documents"""
        idf = _bm25_idf(n_docs=100, df=100)
        assert idf >= 0  # Should be close to 0


class TestBM25TermScore:
    """Tests for BM25 term scoring"""

    def test_bm25_term_score_basic(self):
        """Test basic BM25 term score calculation"""
        score = _bm25_term_score(
            tf=2,
            doc_len=100,
            avgdl=80,
            idf=2.5,
            k1=1.5,
            b=0.75
        )
        assert score > 0
        assert isinstance(score, float)

    def test_bm25_term_score_zero_tf(self):
        """Test BM25 score with zero term frequency"""
        score = _bm25_term_score(
            tf=0,
            doc_len=100,
            avgdl=80,
            idf=2.5,
            k1=1.5,
            b=0.75
        )
        assert score == 0.0

    def test_bm25_term_score_higher_tf(self):
        """Test higher TF gives higher score"""
        score1 = _bm25_term_score(tf=1, doc_len=100, avgdl=80, idf=2.5, k1=1.5, b=0.75)
        score2 = _bm25_term_score(tf=3, doc_len=100, avgdl=80, idf=2.5, k1=1.5, b=0.75)
        assert score2 > score1


class TestSearchHit:
    """Tests for SearchHit dataclass"""

    def test_search_hit_creation(self):
        """Test SearchHit creation"""
        hit = SearchHit(
            dream_id="uuid-123",
            score=2.5,
            snippet="Dream snippet..."
        )
        assert hit.dream_id == "uuid-123"
        assert hit.score == 2.5
        assert hit.snippet == "Dream snippet..."

    def test_search_hit_to_dict(self):
        """Test SearchHit conversion to dict"""
        hit = SearchHit(
            dream_id="uuid-123",
            score=2.5,
            snippet="Dream snippet..."
        )
        result = hit.__dict__
        assert result["dream_id"] == "uuid-123"
        assert result["score"] == 2.5
        assert result["snippet"] == "Dream snippet..."


class TestBM25SearchIndexed:
    """Tests for indexed BM25 search"""

    def test_bm25_search_indexed_empty_query(self, mock_db_connection):
        """Test search with empty query"""
        conn, cursor = mock_db_connection
        result = bm25_search_indexed(conn, query="", table="dreamscape")
        
        assert result["query"] == ""
        assert result["query_tokens"] == []
        assert result["results"] == []

    def test_bm25_search_indexed_success(self, mock_db_connection, sample_search_results):
        """Test successful indexed search"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = sample_search_results
        
        result = bm25_search_indexed(
            conn,
            query="flying mountains",
            table="dreamscape",
            top_k=20
        )
        
        assert result["query"] == "flying mountains"
        assert "flying" in result["query_tokens"]
        assert "mountains" in result["query_tokens"]
        assert result["method"] == "indexed_tsvector"
        assert len(result["results"]) == 3
        assert result["results"][0]["dream_id"] == "550e8400-e29b-41d4-a716-446655440001"
        assert result["results"][0]["score"] == 2.5

    def test_bm25_search_indexed_stopwords_removed(self, mock_db_connection):
        """Test that stopwords are removed from query"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = []
        
        result = bm25_search_indexed(
            conn,
            query="the flying and the mountains",
            table="dreamscape"
        )
        
        assert "the" not in result["query_tokens"]
        assert "and" not in result["query_tokens"]
        assert "flying" in result["query_tokens"]
        assert "mountains" in result["query_tokens"]

    def test_bm25_search_indexed_top_k_limit(self, mock_db_connection):
        """Test top_k parameter is passed to SQL"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = []
        
        bm25_search_indexed(
            conn,
            query="flying",
            table="dreamscape",
            top_k=10
        )
        
        # Verify LIMIT was called with correct value
        cursor.execute.assert_called_once()
        call_args = cursor.execute.call_args
        assert call_args[0][1][2] == 10  # Third parameter is top_k

    def test_bm25_search_indexed_long_text_snippet(self, mock_db_connection):
        """Test snippet generation for long text"""
        conn, cursor = mock_db_connection
        long_text = "A" * 300  # Text longer than 200 chars
        cursor.fetchall.return_value = [
            ("uuid-1", long_text, 1.5)
        ]
        
        result = bm25_search_indexed(conn, query="test")
        
        assert len(result["results"]) == 1
        assert len(result["results"][0]["snippet"]) <= 201  # 200 + "…"
        assert result["results"][0]["snippet"].endswith("…")

    def test_bm25_search_indexed_short_text_no_ellipsis(self, mock_db_connection):
        """Test no ellipsis for short text"""
        conn, cursor = mock_db_connection
        short_text = "Short dream text"
        cursor.fetchall.return_value = [
            ("uuid-1", short_text, 1.5)
        ]
        
        result = bm25_search_indexed(conn, query="test")
        
        assert result["results"][0]["snippet"] == short_text
        assert not result["results"][0]["snippet"].endswith("…")

    def test_bm25_search_indexed_cursor_closed(self, mock_db_connection):
        """Test cursor is properly closed after search"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = []
        
        bm25_search_indexed(conn, query="test")
        
        cursor.close.assert_called_once()

    def test_bm25_search_indexed_custom_k1_b(self, mock_db_connection):
        """Test custom k1 and b parameters"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = []
        
        # Should not raise any errors
        bm25_search_indexed(
            conn,
            query="test",
            k1=2.0,
            b=0.5
        )

    def test_bm25_search_indexed_custom_table(self, mock_db_connection):
        """Test custom table name"""
        conn, cursor = mock_db_connection
        cursor.fetchall.return_value = []
        
        bm25_search_indexed(
            conn,
            query="test",
            table="custom_table"
        )
        
        # Verify table name was used in SQL
        call_args = cursor.execute.call_args
        assert "custom_table" in call_args[0][0]
