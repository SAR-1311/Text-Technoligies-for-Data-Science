import 'dart:ui';
import 'package:flutter/material.dart';

/// Dreamscape color palette - Liquid Glass Dark Mode
/// Purple gradient theme for translucent, layered surfaces
class DreamscapeColors {
  DreamscapeColors._();

  // Core color palette (no gradients, clean blocks)
  static const Color darkAmethyst = Color(0xFF231942);    // Deep purple - backgrounds
  static const Color dustyGrape = Color(0xFF5E548E);      // Medium purple - blurred panels
  static const Color amethystSmoke = Color(0xFF9F86C0);   // Light purple - glass highlights
  static const Color lilac = Color(0xFFBE95C4);           // Lighter purple - accents
  static const Color pinkOrchid = Color(0xFFE0B1CB);      // Pink-purple - primary accents, logo

  // UI element colors for dark mode
  static const Color background = Color(0xFF0F0B1A);      // Very dark purple, almost black
  static const Color surfaceDark = Color(0xFF1A1332);     // Dark surface
  static const Color surfaceMedium = Color(0xFF231942);   // Medium surface (darkAmethyst)
  
  // Text colors for readability on dark background
  static const Color textPrimary = Color(0xFFF5F5F5);     // Almost white
  static const Color textSecondary = Color(0xFFBEBEBE);   // Light gray
  static const Color textTertiary = Color(0xFF9F86C0);    // Amethyst smoke for hints
  
  // Glass effect colors
  static const Color glassDark = Color(0x40231942);       // Translucent dark amethyst
  static const Color glassMedium = Color(0x605E548E);     // Translucent dusty grape
  static const Color glassLight = Color(0x409F86C0);      // Translucent amethyst smoke
  
  // Border and divider colors
  static const Color borderSubtle = Color(0x30BE95C4);    // Very subtle lilac
  static const Color borderAccent = Color(0x60E0B1CB);    // Semi-transparent pink orchid
  
  // Shadow colors
  static const Color shadowDark = Color(0x40000000);      // Soft dark shadow
  static const Color glowPink = Color(0x30E0B1CB);        // Soft pink glow
}

