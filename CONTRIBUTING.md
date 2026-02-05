# Contributing to Dreamscape

## Development Setup

### Prerequisites

1. **Flutter SDK** (latest stable)
   ```bash
   flutter --version
   ```

2. **Python 3.11+**
   ```bash
   python3 --version
   ```

3. **Google Cloud SDK**
   ```bash
   gcloud --version
   gcloud auth login
   gcloud auth application-default login
   ```

4. **Firebase CLI**
   ```bash
   npm install -g firebase-tools
   firebase login
   ```

### Initial Setup

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd app
   ```

2. Install Flutter dependencies:
   ```bash
   flutter pub get
   ```

3. Install Python dependencies for functions:
   ```bash
   cd functions
   pip install -r requirements.txt
   cd ..
   ```

4. Install Python dependencies for infrastructure:
   ```bash
   cd infra
   pip install -r requirements.txt
   cd ..
   ```

5. Set up database credentials:
   ```bash
   export DB_USER="your_username"
   export DB_PASS="your_password"
   ```

6. Initialize infrastructure:
   ```bash
   cd infra
   python clean_start.py --all
   ```

## Project Structure

```
app/
├── lib/                      # Flutter application
│   ├── main.dart            # App entry point
│   ├── pages/               # UI screens
│   ├── services/            # API clients
│   ├── models/              # Data models
│   └── widgets/             # Reusable components
├── functions/               # Firebase Cloud Functions
│   ├── main.py             # Function endpoints
│   ├── bm25.py             # Search implementation
│   └── db_utils.py         # Database utilities
├── infra/                  # Infrastructure scripts
│   ├── clean_start.py      # Master setup
│   ├── setup_database.py   # Database schema
│   └── import_dreams.py    # Data import
├── test/                   # Flutter tests
└── functions/tests/        # Python function tests
```

## Development Workflow

### Flutter Development

1. Run the app locally:
   ```bash
   flutter run -d chrome
   ```

2. Hot reload changes:
   - Press `r` in the terminal
   - Or save files (with hot reload enabled)

3. Analyze code:
   ```bash
   flutter analyze
   ```

4. Format code:
   ```bash
   dart format lib/
   ```

5. Run tests:
   ```bash
   flutter test
   ```

### Firebase Functions Development

1. Navigate to functions directory:
   ```bash
   cd functions
   ```

2. Run local emulator:
   ```bash
   firebase emulators:start
   ```

3. Run unit tests:
   ```bash
   pytest tests/
   ```

4. Deploy to Firebase:
   ```bash
   firebase deploy --only functions
   ```

### Database Management

1. Reset database schema:
   ```bash
   cd infra
   python setup_database.py --drop
   ```

2. Re-import dreams:
   ```bash
   python import_dreams.py --clear
   ```

3. Full clean start:
   ```bash
   python clean_start.py --all
   ```

4. Verify setup:
   ```bash
   python clean_start.py --verify
   ```

## Coding Standards

### Dart/Flutter

- Follow the [Dart Style Guide](https://dart.dev/guides/language/effective-dart/style)
- Use `const` constructors where possible
- Prefer composition over inheritance
- Keep widgets focused and single-purpose
- Use meaningful variable names
- Add documentation comments for public APIs

Example:
```dart
/// Searches for dreams matching the given query.
/// 
/// Returns a list of [SearchResult] objects ranked by relevance.
/// Throws [Exception] if the search fails.
Future<List<SearchResult>> search(String query) async {
  // Implementation
}
```

### Python

- Follow [PEP 8](https://pep8.org/) style guide
- Use type hints for function signatures
- Keep functions focused and single-purpose
- Add docstrings for all functions
- Use descriptive variable names

Example:
```python
def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """
    Lowercase, alphanumeric tokeniser.
    
    Args:
        text: Input text to tokenize
        drop_stopwords: Whether to remove common stopwords
        
    Returns:
        List of tokens (lowercase, alphanumeric only)
    """
    # Implementation
```

## Testing

### Writing Tests

1. **Unit Tests**: Test individual functions in isolation
2. **Widget Tests**: Test Flutter widgets
3. **Integration Tests**: Test complete user flows

### Running Tests

```bash
# Flutter tests
flutter test

# Python tests
cd functions
pytest tests/ -v

# With coverage
pytest tests/ --cov=. --cov-report=html
```

See [TESTING.md](TESTING.md) for comprehensive testing guide.

## Pull Request Process

1. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Make your changes following coding standards

3. Run tests and ensure they pass:
   ```bash
   flutter test
   cd functions && pytest tests/
   ```

4. Format code:
   ```bash
   dart format lib/
   black functions/  # Python formatting
   ```

5. Commit with descriptive messages:
   ```bash
   git commit -m "feat: add dream analysis feature"
   ```

   Commit message format:
   - `feat:` New feature
   - `fix:` Bug fix
   - `docs:` Documentation changes
   - `test:` Test additions/changes
   - `refactor:` Code refactoring
   - `chore:` Maintenance tasks

6. Push to your fork and create a pull request

7. Ensure CI passes and address review comments

## Common Tasks

### Adding a New Firebase Function

1. Add function to `functions/main.py`:
   ```python
   @https_fn.on_call(
       region="europe-west3",
       secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
   )
   def my_new_function(req: https_fn.CallableRequest):
       # Implementation
       pass
   ```

2. Add unit tests in `functions/tests/test_main.py`

3. Update `lib/services/dream_service.dart` to call it

4. Deploy:
   ```bash
   firebase deploy --only functions
   ```

### Adding a New Flutter Page

1. Create page file in `lib/pages/my_page.dart`

2. Add route in `lib/main.dart`

3. Add widget tests in `test/pages/my_page_test.dart`

4. Run tests:
   ```bash
   flutter test
   ```

### Modifying Database Schema

1. Update `infra/setup_database.py`

2. Run setup:
   ```bash
   cd infra
   python setup_database.py --drop
   ```

3. Update models in `lib/models/`

4. Update Firebase functions as needed

## Troubleshooting

### Flutter Issues

**Hot reload not working:**
```bash
flutter clean
flutter pub get
flutter run -d chrome
```

**Dependency conflicts:**
```bash
flutter pub upgrade
```

### Firebase Function Issues

**Connection timeout:**
- Check `gcloud auth application-default login`
- Verify Cloud SQL instance is running
- Check firewall rules

**Deployment fails:**
```bash
firebase logout
firebase login
firebase use dreamscape-f5bcc
```

**Local emulator not starting:**
```bash
firebase emulators:kill
firebase emulators:start
```

### Database Issues

**Connection refused:**
- Ensure Cloud SQL instance is running
- Check your IP is whitelisted
- Verify credentials in environment variables

**Import fails:**
- Verify CSV file exists at `data/dreams.csv`
- Check CSV format (columns: `dreamId`, `text`)
- Run `--db-only` first to ensure schema exists

## Getting Help

- Check existing [documentation](README.md)
- Review [API reference](API.md)
- Read [testing guide](TESTING.md)
- Open an issue for bugs or feature requests
- Join the development discussion

## License

Private project. See repository for license information.
