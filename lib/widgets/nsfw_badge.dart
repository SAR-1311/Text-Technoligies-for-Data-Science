import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class NsfwBadge extends StatelessWidget {
  final double size;

  const NsfwBadge({super.key, this.size = 24});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: const BoxDecoration(
        color: Color(0xFFD32F2F),
        shape: BoxShape.circle,
      ),
      alignment: Alignment.center,
      child: Text(
        '18+',
        style: GoogleFonts.inter(
          color: Colors.white,
          fontWeight: FontWeight.w700,
          fontSize: size * 0.36,
          letterSpacing: -0.2,
        ),
      ),
    );
  }
}
