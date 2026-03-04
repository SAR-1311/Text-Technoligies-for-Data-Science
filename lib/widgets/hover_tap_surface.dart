import 'package:flutter/material.dart';

class HoverTapSurface extends StatefulWidget {
  final Widget child;
  final VoidCallback? onTap;
  final BorderRadius borderRadius;
  final Color hoverColor;
  final double hoverScale;

  const HoverTapSurface({
    super.key,
    required this.child,
    required this.onTap,
    this.borderRadius = const BorderRadius.all(Radius.circular(12)),
    this.hoverColor = const Color(0x1AFFFFFF),
    this.hoverScale = 1.01,
  });

  @override
  State<HoverTapSurface> createState() => _HoverTapSurfaceState();
}

class _HoverTapSurfaceState extends State<HoverTapSurface> {
  bool _hovered = false;

  @override
  Widget build(BuildContext context) {
    final canTap = widget.onTap != null;

    return MouseRegion(
      cursor: canTap ? SystemMouseCursors.click : SystemMouseCursors.forbidden,
      onEnter: (_) => setState(() => _hovered = true),
      onExit: (_) => setState(() => _hovered = false),
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedScale(
          duration: const Duration(milliseconds: 140),
          curve: Curves.easeOut,
          scale: _hovered && canTap ? widget.hoverScale : 1.0,
          child: ClipRRect(
            borderRadius: widget.borderRadius,
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 140),
              curve: Curves.easeOut,
              color: _hovered && canTap
                  ? widget.hoverColor
                  : Colors.transparent,
              child: widget.child,
            ),
          ),
        ),
      ),
    );
  }
}
