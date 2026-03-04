#!/bin/bash

# Build the Flutter web app
flutter build web --target=lib/main.dart

# Deploy to Firebase Hosting
firebase deploy --only hosting