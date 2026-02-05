import 'package:flutter/material.dart';

/// Dreamscape color palette
/// Purple gradient theme inspired by dreams and mystique
class DreamscapeColors {
  DreamscapeColors._();

  // Core gradient colors
  static const Color darkAmethyst = Color(0xFF231942);
  static const Color dustyGrape = Color(0xFF5E548E);
  static const Color amethystSmoke = Color(0xFF9F86C0);
  static const Color lilac = Color(0xFFBE95C4);
  static const Color pinkOrchid = Color(0xFFE0B1CB);

  // Derived colors for UI elements
  static const Color background = Color(0xFFFAFAFA);
  static const Color cardBackground = Colors.white;
  static const Color textPrimary = Color(0xFF1A1A1A);
  static const Color textSecondary = Color(0xFF757575);
  static const Color border = Color(0xFFE0E0E0);

  /// Creates a linear gradient using the dreamscape colors
  static LinearGradient get logoGradient => const LinearGradient(
        colors: [
          darkAmethyst,
          dustyGrape,
          amethystSmoke,
          lilac,
          pinkOrchid,
        ],
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
      );

  /// Alternative horizontal gradient
  static LinearGradient get horizontalGradient => const LinearGradient(
        colors: [
          darkAmethyst,
          dustyGrape,
          amethystSmoke,
          lilac,
          pinkOrchid,
        ],
        begin: Alignment.centerLeft,
        end: Alignment.centerRight,
      );
}
