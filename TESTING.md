# Dreamscape Testing Guide

Comprehensive testing documentation for Firebase Functions and Flutter application.

## Table of Contents

- [Overview](#overview)
- [Test Structure](#test-structure)
- [Backend Testing (Python)](#backend-testing-python)
- [Frontend Testing (Flutter)](#frontend-testing-flutter)
- [Infrastructure Testing](#infrastructure-testing)
- [Integration Testing](#integration-testing)
- [Running Tests](#running-tests)
- [Test Coverage](#test-coverage)
- [CI/CD Integration](#cicd-integration)

## Overview

Dreamscape uses a multi-layered testing approach:

1. **Unit Tests**: Test individual functions and components
2. **Widget Tests**: Test Flutter UI components
3. **Integration Tests**: Test complete user flows
4. **Infrastructure Tests**: Test setup and deployment scripts

## Test Structure

```
app/
├── functions/
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_bm25.py           # BM25 search tests
│   │   ├── test_db_utils.py       # Database connection tests
│   │   ├── test_main.py           # Function endpoint tests
│   │   └── conftest.py            # Pytest fixtures
│   └── requirements-test.txt      # Test dependencies
├── test/
│   ├── pages/
│   │   ├── dreamscape_search_test.dart
│   │   └── dreams_management_test.dart
│   ├── services/
│   │   └── dream_service_test.dart
│   ├── models/
│   │   └── search_result_test.dart
│   └── widgets/
│       └── dream_form_test.dart
└── test_driver/
    └── integration_test.dart       # E2E tests
```

## Backend Testing (Python)

### Setup

1. Install test dependencies:
   ```bash
   cd functions
   pip install -r requirements-test.txt
   ```

2. Set up test database (optional):
   ```bash
   export TEST_DB_USER="test_user"
   export TEST_DB_PASS="test_pass"
   ```

### Writing Unit Tests

#### Test File Structure

```python
# tests/test_bm25.py
import pytest
from bm25 import tokenise, bm25_search_indexed

class TestTokenise:
    """Tests for tokenise function"""
    
    def test_tokenise_basic(self):
        """Test basic tokenization"""
        result = tokenise("Flying over mountains")
        assert result == ["flying", "mountains"]
    
    def test_tokenise_with_stopwords(self):
        """Test tokenization keeps stopwords when requested"""
        result = tokenise("the big dog", drop_stopwords=False)
        assert "the" in result
    
    def test_tokenise_empty(self):
        """Test tokenization of empty string"""
        result = tokenise("")
        assert result == []
```

### Test Fixtures

Create reusable test fixtures in `conftest.py`:

```python
# tests/conftest.py
import pytest
from unittest.mock import Mock, MagicMock

@pytest.fixture
def mock_db_connection():
    """Mock database connection"""
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value = cursor
    return conn, cursor

@pytest.fixture
def sample_dreams():
    """Sample dream data for testing"""
    return [
        ("uuid-1", "I was flying over mountains"),
        ("uuid-2", "Swimming in the ocean with dolphins"),
        ("uuid-3", "Running through a dark forest"),
    ]

@pytest.fixture
def mock_callable_request():
    """Mock Firebase callable request"""
    class MockRequest:
        def __init__(self, data):
            self.data = data
    return MockRequest
```

### Testing Functions

#### Test BM25 Search

```python
# tests/test_bm25.py
def test_tokenise():
    assert tokenise("Flying over mountains") == ["flying", "mountains"]
    assert tokenise("") == []
    assert tokenise("the and or") == []  # All stopwords

def test_bm25_search_indexed(mock_db_connection):
    conn, cursor = mock_db_connection
    
    # Mock query results
    cursor.fetchall.return_value = [
        ("uuid-1", "Flying over mountains", 2.5),
        ("uuid-2", "Mountain climbing dream", 1.8),
    ]
    
    result = bm25_search_indexed(
        conn,
        query="flying mountains",
        table="dreamscape",
        top_k=20
    )
    
    assert result["query"] == "flying mountains"
    assert len(result["results"]) == 2
    assert result["results"][0]["score"] == 2.5
```

#### Test Cloud Functions

```python
# tests/test_main.py
import pytest
from unittest.mock import patch, MagicMock
from main import bm25_search, add_dream, analyse_dream

def test_bm25_search_success(mock_callable_request):
    """Test successful search"""
    request = mock_callable_request({"query": "flying", "top_k": 10})
    
    with patch('main.get_connection') as mock_conn:
        with patch('main.bm25_search_indexed') as mock_search:
            mock_search.return_value = {
                "query": "flying",
                "results": [{"dream_id": "uuid-1", "score": 2.5}]
            }
            
            result = bm25_search(request)
            
            assert result["query"] == "flying"
            assert len(result["results"]) == 1

def test_bm25_search_empty_query(mock_callable_request):
    """Test search with empty query"""
    request = mock_callable_request({"query": "", "top_k": 10})
    result = bm25_search(request)
    
    assert "error" in result
    assert "required" in result["error"].lower()

def test_add_dream_success(mock_callable_request, mock_db_connection):
    """Test adding a dream"""
    request = mock_callable_request({"text": "I had a strange dream"})
    conn, cursor = mock_db_connection
    
    with patch('main.get_connection', return_value=conn):
        result = add_dream(request)
        
        assert result["success"] == True
        assert "dream_id" in result
        cursor.execute.assert_called_once()

def test_analyse_dream_not_found(mock_callable_request, mock_db_connection):
    """Test analysis of non-existent dream"""
    request = mock_callable_request({"dream_id": "invalid-uuid"})
    conn, cursor = mock_db_connection
    cursor.fetchone.return_value = None
    
    with patch('main.get_connection', return_value=conn):
        result = analyse_dream(request)
        
        assert "error" in result
        assert "not found" in result["error"].lower()
```

### Running Backend Tests

```bash
# Run all tests
cd functions
pytest tests/

# Run specific test file
pytest tests/test_bm25.py

# Run with verbose output
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html

# Run specific test
pytest tests/test_main.py::test_bm25_search_success
```

## Frontend Testing (Flutter)

### Setup

Flutter testing is built-in, no additional setup required:

```bash
flutter pub get
```

### Widget Tests

#### Test Page Widgets

```dart
// test/pages/dreamscape_search_test.dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:app/pages/dreamscape_search.dart';

void main() {
  group('DreamscapeSearch Widget Tests', () {
    testWidgets('displays search bar and logo', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(home: DreamscapeSearch()),
      );
      
      expect(find.text('dreamscape'), findsOneWidget);
      expect(find.byType(TextField), findsOneWidget);
      expect(find.byType(ElevatedButton), findsWidgets);
    });
    
    testWidgets('search button triggers search', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(home: DreamscapeSearch()),
      );
      
      // Enter search query
      await tester.enterText(
        find.byType(TextField),
        'flying mountains',
      );
      
      // Tap search button
      await tester.tap(find.text('Search'));
      await tester.pump();
      
      // Verify loading indicator appears
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });
  });
}
```

#### Test Custom Widgets

```dart
// test/widgets/dream_form_test.dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:app/widgets/dream_form.dart';

void main() {
  group('DreamForm Widget Tests', () {
    testWidgets('displays text field and submit button', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: DreamForm(
              onSubmit: (text) {},
            ),
          ),
        ),
      );
      
      expect(find.byType(TextField), findsOneWidget);
      expect(find.text('Submit'), findsOneWidget);
    });
    
    testWidgets('validates empty input', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: DreamForm(
              onSubmit: (text) {},
            ),
          ),
        ),
      );
      
      // Tap submit without entering text
      await tester.tap(find.text('Submit'));
      await tester.pump();
      
      // Verify validation error appears
      expect(find.text('Please enter dream text'), findsOneWidget);
    });
  });
}
```

### Unit Tests (Services & Models)

```dart
// test/services/dream_service_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:mockito/mockito.dart';
import 'package:mockito/annotations.dart';
import 'package:firebase_functions/firebase_functions.dart';
import 'package:app/services/dream_service.dart';

@GenerateMocks([HttpsCallable])
void main() {
  group('DreamService Tests', () {
    test('search returns list of results', () async {
      // Test implementation
    });
    
    test('addDream returns dream ID on success', () async {
      // Test implementation
    });
    
    test('analyseDream returns analysis text', () async {
      // Test implementation
    });
  });
}
```

```dart
// test/models/search_result_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:app/models/search_result.dart';

void main() {
  group('SearchResult Model Tests', () {
    test('creates from map correctly', () {
      final map = {
        'dream_id': 'uuid-123',
        'score': 2.5,
        'snippet': 'Dream snippet...',
      };
      
      final result = SearchResult.fromMap(map);
      
      expect(result.dreamId, equals('uuid-123'));
      expect(result.score, equals(2.5));
      expect(result.snippet, equals('Dream snippet...'));
    });
    
    test('converts to map correctly', () {
      final result = SearchResult(
        dreamId: 'uuid-123',
        score: 2.5,
        snippet: 'Dream snippet...',
      );
      
      final map = result.toMap();
      
      expect(map['dream_id'], equals('uuid-123'));
      expect(map['score'], equals(2.5));
      expect(map['snippet'], equals('Dream snippet...'));
    });
  });
}
```

### Running Flutter Tests

```bash
# Run all tests
flutter test

# Run specific test file
flutter test test/pages/dreamscape_search_test.dart

# Run with coverage
flutter test --coverage
genhtml coverage/lcov.info -o coverage/html

# Run in browser (for debugging)
flutter test --platform chrome
```

## Integration Testing

### End-to-End Tests

```dart
// test_driver/integration_test.dart
import 'package:flutter_driver/flutter_driver.dart';
import 'package:test/test.dart';

void main() {
  group('Dreamscape E2E Tests', () {
    late FlutterDriver driver;
    
    setUpAll(() async {
      driver = await FlutterDriver.connect();
    });
    
    tearDownAll(() async {
      await driver.close();
    });
    
    test('complete search flow', () async {
      // Navigate to search page
      final searchTab = find.byValueKey('search_tab');
      await driver.tap(searchTab);
      
      // Enter search query
      final searchField = find.byValueKey('search_field');
      await driver.tap(searchField);
      await driver.enterText('flying mountains');
      
      // Tap search button
      final searchButton = find.byValueKey('search_button');
      await driver.tap(searchButton);
      
      // Wait for results
      await driver.waitFor(find.byValueKey('search_results'));
      
      // Verify results appear
      final results = find.byValueKey('result_item');
      expect(await driver.getText(results), isNotEmpty);
    });
    
    test('complete CRUD flow', () async {
      // Navigate to dreams management
      final dreamsTab = find.byValueKey('dreams_tab');
      await driver.tap(dreamsTab);
      
      // Add new dream
      final addButton = find.byValueKey('add_dream_button');
      await driver.tap(addButton);
      
      final textField = find.byValueKey('dream_text_field');
      await driver.tap(textField);
      await driver.enterText('Test dream text');
      
      final submitButton = find.byValueKey('submit_button');
      await driver.tap(submitButton);
      
      // Verify dream appears in list
      await driver.waitFor(find.text('Test dream text'));
      
      // Edit dream
      final editButton = find.byValueKey('edit_button_0');
      await driver.tap(editButton);
      
      await driver.tap(textField);
      await driver.enterText('Updated dream text');
      await driver.tap(submitButton);
      
      // Verify update
      await driver.waitFor(find.text('Updated dream text'));
      
      // Delete dream
      final deleteButton = find.byValueKey('delete_button_0');
      await driver.tap(deleteButton);
      
      final confirmButton = find.byValueKey('confirm_delete');
      await driver.tap(confirmButton);
      
      // Verify deletion
      await driver.waitForAbsent(find.text('Updated dream text'));
    });
  });
}
```

### Running Integration Tests

```bash
# Run integration tests
flutter drive --target=test_driver/integration_test.dart
```

## Infrastructure Testing

### Database Setup Tests

```python
# infra/tests/test_setup_database.py
import pytest
from unittest.mock import patch, MagicMock
from setup_database import create_schema, verify_schema

def test_create_schema():
    """Test database schema creation"""
    # Test implementation
    pass

def test_verify_schema():
    """Test schema verification"""
    # Test implementation
    pass
```

### Import Tests

```python
# infra/tests/test_import_dreams.py
import pytest
from import_dreams import parse_csv, import_to_database

def test_parse_csv():
    """Test CSV parsing"""
    # Test implementation
    pass

def test_import_to_database():
    """Test dream import"""
    # Test implementation
    pass
```

## Test Coverage

### Measuring Coverage

#### Python (functions)

```bash
cd functions
pytest tests/ --cov=. --cov-report=html --cov-report=term

# View coverage report
open htmlcov/index.html
```

#### Flutter (app)

```bash
flutter test --coverage
genhtml coverage/lcov.info -o coverage/html
open coverage/html/index.html
```

### Coverage Goals

| Component | Target Coverage |
|-----------|----------------|
| Backend functions | ≥80% |
| BM25 search logic | ≥90% |
| Frontend services | ≥80% |
| UI widgets | ≥70% |
| Models | ≥90% |

## Running Tests

### Complete Test Suite

```bash
# Backend tests
cd functions
pytest tests/ -v --cov=. --cov-report=term

# Frontend tests
cd ..
flutter test --coverage

# Integration tests
flutter drive --target=test_driver/integration_test.dart
```

### Continuous Testing

Watch mode for development:

```bash
# Python (using pytest-watch)
cd functions
ptw tests/

# Flutter (using watch mode)
flutter test --watch
```

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.11'
      - run: |
          cd functions
          pip install -r requirements.txt
          pip install -r requirements-test.txt
          pytest tests/ --cov=. --cov-report=xml
      - uses: codecov/codecov-action@v2
  
  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: subosito/flutter-action@v2
      - run: |
          flutter pub get
          flutter test --coverage
      - uses: codecov/codecov-action@v2
```

## Best Practices

### General

1. **Write tests first** (TDD approach)
2. **Test behavior, not implementation**
3. **Use descriptive test names**
4. **Keep tests isolated and independent**
5. **Mock external dependencies**

### Python Testing

1. Use `pytest` fixtures for reusable setup
2. Mock database connections in unit tests
3. Use `pytest.parametrize` for testing multiple scenarios
4. Keep test functions focused on single behavior
5. Use descriptive assertions

### Flutter Testing

1. Use `testWidgets` for widget tests
2. Use `pumpWidget` and `pump` appropriately
3. Test user interactions (taps, scrolls, input)
4. Verify UI state changes
5. Use `find` helpers for locating widgets

### Integration Testing

1. Test complete user workflows
2. Use realistic test data
3. Test error scenarios
4. Verify state persistence
5. Test navigation flows

## Troubleshooting

### Common Issues

**Python tests fail with import errors:**
```bash
export PYTHONPATH="${PYTHONPATH}:${PWD}/functions"
```

**Flutter tests fail with Firebase errors:**
```dart
// Use setupFirebaseMocks() in test setUp
setUp(() {
  setupFirebaseCoreMocks();
});
```

**Integration tests timeout:**
- Increase timeout in test configuration
- Check network connectivity
- Verify Firebase emulator is running

## Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Flutter Testing Guide](https://flutter.dev/docs/testing)
- [Mockito Package](https://pub.dev/packages/mockito)
- [Firebase Testing](https://firebase.google.com/docs/functions/unit-testing)

## Version History

See [CHANGELOG.md](CHANGELOG.md) for testing infrastructure changes.
