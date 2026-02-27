"""
Unit tests for database utilities.
Tests connection pooling, caching, and health checks.
"""

import pytest
import time
from unittest.mock import patch, MagicMock, Mock
import os


# We need to mock these imports before importing db_utils
@pytest.fixture(autouse=True)
def mock_imports():
    """Mock external dependencies"""
    with patch.dict('sys.modules', {
        'google.cloud.sql.connector': MagicMock(),
    }):
        yield


class TestGetConnection:
    """Tests for get_connection function"""

    @patch('db_utils._get_connector')
    @patch.dict(os.environ, {
        'INSTANCE_CONNECTION_NAME': 'project:region:instance',
        'DB_USER': 'test_user',
        'DB_PASS': 'test_pass',
        'DB_NAME': 'test_db'
    })
    def test_get_connection_creates_new(self, mock_get_connector):
        """Test creating a new connection"""
        from db_utils import get_connection
        import db_utils
        
        # Reset cached connection
        db_utils._cached_conn = None
        
        # Mock connector
        mock_connector = MagicMock()
        mock_conn = MagicMock()
        mock_connector.connect.return_value = mock_conn
        mock_get_connector.return_value = mock_connector
        
        # Get connection
        result = get_connection()
        
        # Verify connection was created
        assert result == mock_conn
        mock_connector.connect.assert_called_once_with(
            instance_connection_string='project:region:instance',
            driver='pg8000',
            user='test_user',
            password='test_pass',
            db='test_db'
        )

    @patch('db_utils._get_connector')
    @patch.dict(os.environ, {
        'INSTANCE_CONNECTION_NAME': 'project:region:instance',
        'DB_USER': 'test_user',
        'DB_PASS': 'test_pass',
        'DB_NAME': 'test_db'
    })
    def test_get_connection_reuses_cached(self, mock_get_connector):
        """Test reusing cached connection (fresh)"""
        from db_utils import get_connection
        import db_utils
        
        # Set up cached connection
        mock_conn = MagicMock()
        db_utils._cached_conn = mock_conn
        db_utils._conn_created_at = time.time()  # Fresh connection
        
        # Get connection
        result = get_connection()
        
        # Verify cached connection was reused
        assert result == mock_conn
        # Connector should not be called for cached connection
        mock_get_connector.assert_not_called()

    @patch('db_utils._get_connector')
    @patch.dict(os.environ, {
        'INSTANCE_CONNECTION_NAME': 'project:region:instance',
        'DB_USER': 'test_user',
        'DB_PASS': 'test_pass',
        'DB_NAME': 'test_db'
    })
    def test_get_connection_health_check_old_conn(self, mock_get_connector):
        """Test health check for older connections"""
        from db_utils import get_connection
        import db_utils
        
        # Set up old cached connection (35 seconds old)
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        
        db_utils._cached_conn = mock_conn
        db_utils._conn_created_at = time.time() - 35  # 35 seconds old
        
        # Get connection
        result = get_connection()
        
        # Verify health check was performed
        assert result == mock_conn
        mock_cursor.execute.assert_called_once_with("SELECT 1")
        mock_cursor.fetchone.assert_called_once()
        mock_cursor.close.assert_called_once()

    @patch('db_utils._get_connector')
    @patch.dict(os.environ, {
        'INSTANCE_CONNECTION_NAME': 'project:region:instance',
        'DB_USER': 'test_user',
        'DB_PASS': 'test_pass',
        'DB_NAME': 'test_db'
    })
    def test_get_connection_recreates_dead_conn(self, mock_get_connector):
        """Test recreating connection when health check fails"""
        from db_utils import get_connection
        import db_utils
        
        # Set up old cached connection that will fail health check
        mock_old_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Connection dead")
        mock_old_conn.cursor.return_value = mock_cursor
        
        db_utils._cached_conn = mock_old_conn
        db_utils._conn_created_at = time.time() - 35
        
        # Mock new connection
        mock_connector = MagicMock()
        mock_new_conn = MagicMock()
        mock_connector.connect.return_value = mock_new_conn
        mock_get_connector.return_value = mock_connector
        
        # Get connection
        result = get_connection()
        
        # Verify new connection was created
        assert result == mock_new_conn
        mock_old_conn.close.assert_called_once()
        mock_connector.connect.assert_called_once()

    @patch.dict(os.environ, {}, clear=True)
    def test_get_connection_missing_credentials(self):
        """Test error when credentials are missing"""
        from db_utils import get_connection
        import db_utils
        
        # Reset cached connection
        db_utils._cached_conn = None
        
        # Should raise RuntimeError
        with pytest.raises(RuntimeError, match="Missing database credentials"):
            get_connection()

    @patch('db_utils._get_connector')
    @patch.dict(os.environ, {
        'INSTANCE_CONNECTION_NAME': 'project:region:instance',
        'DB_USER': 'test_user',
        'DB_PASS': 'test_pass',
        'DB_NAME': 'test_db'
    })
    def test_get_connection_expired(self, mock_get_connector):
        """Test connection recreation when expired (> 10 minutes)"""
        from db_utils import get_connection
        import db_utils
        
        # Set up expired cached connection (11 minutes old)
        mock_old_conn = MagicMock()
        db_utils._cached_conn = mock_old_conn
        db_utils._conn_created_at = time.time() - 660  # 11 minutes
        
        # Mock new connection
        mock_connector = MagicMock()
        mock_new_conn = MagicMock()
        mock_connector.connect.return_value = mock_new_conn
        mock_get_connector.return_value = mock_connector
        
        # Get connection
        result = get_connection()
        
        # Verify new connection was created (old one expired)
        assert result == mock_new_conn
        mock_connector.connect.assert_called_once()


class TestGetConnector:
    """Tests for _get_connector function"""

    @patch('db_utils.Connector')
    def test_get_connector_creates_once(self, mock_connector_class):
        """Test connector is created only once"""
        from db_utils import _get_connector
        import db_utils
        
        # Reset global connector
        db_utils._connector = None
        
        # Mock Connector class
        mock_connector_instance = MagicMock()
        mock_connector_class.return_value = mock_connector_instance
        
        # Call twice
        result1 = _get_connector()
        result2 = _get_connector()
        
        # Verify connector created only once and reused
        assert result1 == mock_connector_instance
        assert result2 == mock_connector_instance
        mock_connector_class.assert_called_once()

    @patch('db_utils.Connector')
    def test_get_connector_lazy_init(self, mock_connector_class):
        """Test connector is lazily initialized"""
        from db_utils import _get_connector
        import db_utils
        
        # Reset global connector
        db_utils._connector = None
        
        mock_connector_instance = MagicMock()
        mock_connector_class.return_value = mock_connector_instance
        
        # Connector should not be created until _get_connector is called
        assert db_utils._connector is None
        
        result = _get_connector()
        
        # Now connector should be created
        assert result == mock_connector_instance
        assert db_utils._connector == mock_connector_instance
