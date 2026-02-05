#!/bin/bash
# Centralized Test Runner for Dreamscape
# Runs all tests: pytest (unit), pytest (integration/REST API), and flutter tests

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Counters
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

echo "============================================================"
echo "DREAMSCAPE TEST SUITE"
echo "============================================================"
echo ""

# Function to print section headers
print_section() {
    echo ""
    echo -e "${BLUE}============================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}============================================================${NC}"
    echo ""
}

# Function to print success
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

# Function to print error
print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Function to print warning
print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

#--------------------------------------------------------------
# 1. BACKEND UNIT TESTS (pytest)
#--------------------------------------------------------------
print_section "1. Backend Unit Tests (pytest)"

cd functions

if [ ! -d "tests" ]; then
    print_error "No tests directory found in functions/"
    exit 1
fi

echo "Running pytest unit tests..."
if pytest tests/ -v --tb=short --color=yes 2>&1 | tee ../test_results_pytest.log; then
    # Extract test count from pytest output
    PYTEST_PASSED=$(grep -o "[0-9]* passed" ../test_results_pytest.log | grep -o "[0-9]*" || echo "0")
    PYTEST_FAILED=$(grep -o "[0-9]* failed" ../test_results_pytest.log | grep -o "[0-9]*" || echo "0")
    
    TOTAL_TESTS=$((TOTAL_TESTS + PYTEST_PASSED + PYTEST_FAILED))
    PASSED_TESTS=$((PASSED_TESTS + PYTEST_PASSED))
    FAILED_TESTS=$((FAILED_TESTS + PYTEST_FAILED))
    
    if [ "$PYTEST_FAILED" -eq "0" ]; then
        print_success "Backend unit tests: $PYTEST_PASSED passed"
    else
        print_error "Backend unit tests: $PYTEST_PASSED passed, $PYTEST_FAILED failed"
    fi
else
    print_error "Backend unit tests failed"
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

cd ..

#--------------------------------------------------------------
# 2. FLUTTER TESTS
#--------------------------------------------------------------
print_section "2. Flutter Tests"

if [ ! -d "test" ]; then
    print_warning "No test directory found for Flutter"
else
    echo "Running Flutter tests..."
    if flutter test --color 2>&1 | tee test_results_flutter.log; then
        # Extract test count from Flutter output
        FLUTTER_PASSED=$(grep -o "All tests passed" test_results_flutter.log | wc -l || echo "0")
        FLUTTER_COUNT=$(grep -o "+[0-9]*:" test_results_flutter.log | tail -1 | grep -o "[0-9]*" || echo "0")
        
        if [ "$FLUTTER_COUNT" -gt "0" ]; then
            TOTAL_TESTS=$((TOTAL_TESTS + FLUTTER_COUNT))
            PASSED_TESTS=$((PASSED_TESTS + FLUTTER_COUNT))
            print_success "Flutter tests: $FLUTTER_COUNT passed"
        else
            print_warning "No Flutter tests found or run"
        fi
    else
        print_error "Flutter tests failed"
        FAILED_TESTS=$((FAILED_TESTS + 1))
    fi
fi

#--------------------------------------------------------------
# 3. REST API INTEGRATION TESTS (optional)
#--------------------------------------------------------------
print_section "3. REST API Integration Tests (optional)"

if [ -d "test_py" ] && [ -f "test_py/test_rest_api.py" ]; then
    echo "Checking if functions are deployed..."
    
    # Check if we should run integration tests
    if [ "$RUN_INTEGRATION_TESTS" = "true" ] || [ "$1" = "--integration" ]; then
        echo "Running REST API integration tests..."
        
        # Export Firebase project ID if not set
        export FIREBASE_PROJECT_ID=${FIREBASE_PROJECT_ID:-dreamscape-f5bcc}
        
        if pytest test_py/test_rest_api.py -v --tb=short -m integration 2>&1 | tee test_results_integration.log; then
            INTEGRATION_PASSED=$(grep -o "[0-9]* passed" test_results_integration.log | grep -o "[0-9]*" || echo "0")
            INTEGRATION_FAILED=$(grep -o "[0-9]* failed" test_results_integration.log | grep -o "[0-9]*" || echo "0")
            
            TOTAL_TESTS=$((TOTAL_TESTS + INTEGRATION_PASSED + INTEGRATION_FAILED))
            PASSED_TESTS=$((PASSED_TESTS + INTEGRATION_PASSED))
            FAILED_TESTS=$((FAILED_TESTS + INTEGRATION_FAILED))
            
            if [ "$INTEGRATION_FAILED" -eq "0" ]; then
                print_success "Integration tests: $INTEGRATION_PASSED passed"
            else
                print_error "Integration tests: $INTEGRATION_PASSED passed, $INTEGRATION_FAILED failed"
            fi
        else
            print_error "Integration tests failed"
            FAILED_TESTS=$((FAILED_TESTS + 1))
        fi
    else
        print_warning "Skipping integration tests (use --integration flag or set RUN_INTEGRATION_TESTS=true)"
        echo "These tests require deployed Firebase Functions."
    fi
else
    print_warning "No integration tests found in test_py/"
fi

#--------------------------------------------------------------
# SUMMARY
#--------------------------------------------------------------
print_section "TEST SUMMARY"

echo "Total tests run: $TOTAL_TESTS"
echo -e "${GREEN}Passed: $PASSED_TESTS${NC}"
if [ "$FAILED_TESTS" -gt "0" ]; then
    echo -e "${RED}Failed: $FAILED_TESTS${NC}"
else
    echo -e "${GREEN}Failed: $FAILED_TESTS${NC}"
fi

echo ""
if [ "$FAILED_TESTS" -eq "0" ]; then
    print_success "ALL TESTS PASSED! 🎉"
    echo ""
    exit 0
else
    print_error "SOME TESTS FAILED"
    echo ""
    echo "Check the following log files for details:"
    echo "  - test_results_pytest.log (backend unit tests)"
    echo "  - test_results_flutter.log (Flutter tests)"
    if [ -f "test_results_integration.log" ]; then
        echo "  - test_results_integration.log (REST API tests)"
    fi
    echo ""
    exit 1
fi
