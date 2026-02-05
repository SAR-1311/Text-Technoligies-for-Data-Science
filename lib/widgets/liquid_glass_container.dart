import 'dart:ui';
import 'package:flutter/material.dart';
import '../theme/colors.dart';

/// Creates an Apple-style liquid glass frosted panel
class LiquidGlassContainer extends StatelessWidget {
  final Widget child;
  final double blur;
  final Color? backgroundColor;
  final BorderRadius? borderRadius;
  final Border? border;
  final EdgeInsetsGeometry? padding;
  final double? width;
  final double? height;
  final List<BoxShadow>? boxShadow;

  const LiquidGlassContainer({
    super.key,
    required this.child,
    this.blur = 20.0,
    this.backgroundColor,
    this.borderRadius,
    this.border,
    this.padding,
    this.width,
    this.height,
    this.boxShadow,
  });

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: borderRadius ?? BorderRadius.circular(20),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: blur, sigmaY: blur),
        child: Container(
          width: width,
          height: height,
          padding: padding,
          decoration: BoxDecoration(
            color: backgroundColor ?? DreamscapeColors.glassMedium,
            borderRadius: borderRadius ?? BorderRadius.circular(20),
            border: border ?? Border.all(
              color: DreamscapeColors.borderSubtle,
              width: 1,
            ),
            boxShadow: boxShadow ?? [
              BoxShadow(
                color: DreamscapeColors.shadowDark,
                blurRadius: 24,
                offset: const Offset(0, 8),
              ),
              BoxShadow(
                color: DreamscapeColors.glowPink,
                blurRadius: 32,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          child: child,
        ),
      ),
    );
  }
}
