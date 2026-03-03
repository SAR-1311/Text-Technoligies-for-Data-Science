#!/bin/bash

# Build the Flutter web app
flutter build web

# Deploy to Firebase Hosting
firebase deploy --only hosting