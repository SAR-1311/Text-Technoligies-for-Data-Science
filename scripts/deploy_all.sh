#!/bin/bash

# Deploy to Firebase Functions
firebase deploy --only functions

# Build the Flutter web app
flutter build web --target=lib/main.dart

# Deploy to Firebase Hosting
firebase deploy --only hosting