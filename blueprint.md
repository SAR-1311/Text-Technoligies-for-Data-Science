
# Project Blueprint

## Overview

This document outlines the plan, style, design, and features of the Dreamscape search application.

## Current Implementation

### Style and Design

*   **Theme:** The application uses Material 3 design principles with a theme that supports both light and dark modes, managed by the `provider` package.
*   **Color Scheme:** The color scheme is generated from a seed color (currently `Colors.deepPurple`).
*   **Typography:** The app uses custom fonts from the `google_fonts` package, with `Oswald` for display text and `Roboto` for other text styles.

### Features

*   **Theme Toggle:** Users can switch between light and dark themes.

## Current Task: Implement Dreamscape Search UI

### Plan

1.  **Add Dependencies:** Add the `google_fonts` and `provider` packages to `pubspec.yaml`.
2.  **Modify UI:** Replace the default Flutter home page with a new UI that mimics a search engine home page.
    *   Display the text "dreamscape" prominently.
    *   Include a search input field.
    *   Add "Search" and "I'm Feeling Lucky" buttons.
3.  **Styling:** Apply styles to the UI elements to create a clean and modern look, reminiscent of Google's home page.
