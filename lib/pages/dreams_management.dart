import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../services/dream_service.dart';
import '../theme/colors.dart';
import '../widgets/dream_form.dart';
import '../widgets/liquid_glass_container.dart';

class DreamsManagement extends StatefulWidget {
  const DreamsManagement({super.key});

  @override
  State<DreamsManagement> createState() => _DreamsManagementState();
}

class _DreamsManagementState extends State<DreamsManagement> {
  List<Map<String, dynamic>> _dreams = [];
  bool _isLoading = true;
  String? _error;
  int _total = 0;
  int _offset = 0;
  final int _limit = 20;

  @override
  void initState() {
    super.initState();
    _loadDreams();
  }

  Future<void> _loadDreams() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final response = await DreamService.listDreams(
        limit: _limit,
        offset: _offset,
      );

      if (response['error'] != null) {
        setState(() {
          _error = response['error'].toString();
          _isLoading = false;
        });
        return;
      }

      setState(() {
        _dreams = List<Map<String, dynamic>>.from(response['dreams'] ?? []);
        _total = response['total'] ?? 0;
        _isLoading = false;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _addDream() async {
    final result = await showDialog<bool>(
      context: context,
      builder: (context) => DreamForm(
        title: 'Add New Dream',
        submitLabel: 'Add Dream',
        onSubmit: (text) async {
          final response = await DreamService.addDream(text);
          if (response['error'] != null) {
            throw Exception(response['error']);
          }
        },
      ),
    );

    if (result == true) {
      _loadDreams();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Dream added successfully')),
        );
      }
    }
  }

  Future<void> _editDream(Map<String, dynamic> dream) async {
    final result = await showDialog<bool>(
      context: context,
      builder: (context) => DreamForm(
        title: 'Edit Dream',
        submitLabel: 'Save Changes',
        initialText: dream['text'],
        onSubmit: (text) async {
          final response = await DreamService.updateDream(
            dream['dream_id'],
            text,
          );
          if (response['error'] != null) {
            throw Exception(response['error']);
          }
        },
      ),
    );

    if (result == true) {
      _loadDreams();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Dream updated successfully')),
        );
      }
    }
  }

  Future<void> _deleteDream(Map<String, dynamic> dream) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.transparent,
        insetPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 24),
        child: LiquidGlassContainer(
          backgroundColor: DreamscapeColors.surfaceDark,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: DreamscapeColors.borderSubtle),
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Delete Dream',
                style: GoogleFonts.inter(
                  fontSize: 18,
                  fontWeight: FontWeight.w600,
                  color: DreamscapeColors.textPrimary,
                ),
              ),
              const SizedBox(height: 12),
              Text(
                'Are you sure you want to delete this dream? This action cannot be undone.',
                style: GoogleFonts.inter(
                  fontSize: 14,
                  color: DreamscapeColors.textSecondary,
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 20),
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  TextButton(
                    onPressed: () => Navigator.of(context).pop(false),
                    child: Text(
                      'Cancel',
                      style: GoogleFonts.inter(
                        color: DreamscapeColors.textSecondary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  TextButton(
                    onPressed: () => Navigator.of(context).pop(true),
                    style: TextButton.styleFrom(
                      foregroundColor: Colors.red.shade300,
                    ),
                    child: const Text('Delete'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    if (confirmed != true) return;

    try {
      final response = await DreamService.deleteDream(dream['dream_id']);

      if (response['error'] != null) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text('Error: ${response['error']}')),
          );
        }
        return;
      }

      _loadDreams();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Dream deleted successfully')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Error: $e')));
      }
    }
  }

  void _goToPage(int page) {
    setState(() {
      _offset = page * _limit;
    });
    _loadDreams();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              DreamscapeColors.background,
              DreamscapeColors.surfaceDark,
              DreamscapeColors.surfaceMedium.withValues(alpha: 0.4),
            ],
          ),
        ),
        child: SafeArea(
          child: Column(
            children: [
              _buildHeader(),
              Expanded(child: _buildBody()),
            ],
          ),
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _addDream,
        icon: const Icon(Icons.add),
        label: const Text('Add Dream'),
        backgroundColor: DreamscapeColors.pinkOrchid,
        foregroundColor: DreamscapeColors.surfaceDark,
      ),
    );
  }

  Widget _buildHeader() {
    return LiquidGlassContainer(
      blur: 18,
      backgroundColor: DreamscapeColors.glassDark,
      borderRadius: BorderRadius.zero,
      border: Border(bottom: BorderSide(color: DreamscapeColors.borderSubtle)),
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
      child: Row(
        children: [
          Text(
            'Dreams Management',
            style: GoogleFonts.playfairDisplay(
              fontSize: 28,
              color: DreamscapeColors.pinkOrchid,
              fontWeight: FontWeight.w700,
            ),
          ),
          const Spacer(),
          IconButton(
            icon: Icon(Icons.refresh, color: DreamscapeColors.textPrimary),
            onPressed: _loadDreams,
            tooltip: 'Refresh',
          ),
        ],
      ),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation<Color>(
            DreamscapeColors.pinkOrchid,
          ),
        ),
      );
    }

    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: LiquidGlassContainer(
            backgroundColor: DreamscapeColors.glassMedium,
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  Icons.error_outline,
                  size: 56,
                  color: DreamscapeColors.amethystSmoke,
                ),
                const SizedBox(height: 14),
                Text(
                  'Something went wrong',
                  style: GoogleFonts.inter(
                    fontSize: 18,
                    color: DreamscapeColors.textPrimary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  _error!,
                  textAlign: TextAlign.center,
                  style: GoogleFonts.inter(
                    fontSize: 14,
                    color: DreamscapeColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 16),
                ElevatedButton(
                  onPressed: _loadDreams,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: DreamscapeColors.pinkOrchid,
                    foregroundColor: DreamscapeColors.surfaceDark,
                  ),
                  child: const Text('Try Again'),
                ),
              ],
            ),
          ),
        ),
      );
    }

    if (_dreams.isEmpty) {
      return Center(
        child: LiquidGlassContainer(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.nights_stay,
                size: 56,
                color: DreamscapeColors.amethystSmoke,
              ),
              const SizedBox(height: 12),
              Text(
                'No dreams yet',
                style: GoogleFonts.inter(
                  fontSize: 18,
                  color: DreamscapeColors.textPrimary,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Add your first dream to get started.',
                style: GoogleFonts.inter(
                  fontSize: 14,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      );
    }

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '$_total dreams total',
                style: GoogleFonts.inter(
                  fontSize: 13,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
              _buildPagination(),
            ],
          ),
        ),
        Divider(height: 1, thickness: 1, color: DreamscapeColors.borderSubtle),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 100),
            itemCount: _dreams.length,
            itemBuilder: (context, index) => Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: _buildDreamItem(_dreams[index]),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildPagination() {
    final currentPage = _offset ~/ _limit;
    final totalPages = (_total / _limit).ceil();

    if (totalPages <= 1) return const SizedBox.shrink();

    return Row(
      children: [
        IconButton(
          icon: Icon(Icons.chevron_left, color: DreamscapeColors.textPrimary),
          onPressed: currentPage > 0 ? () => _goToPage(currentPage - 1) : null,
        ),
        Text(
          'Page ${currentPage + 1} of $totalPages',
          style: GoogleFonts.inter(
            fontSize: 13,
            color: DreamscapeColors.textSecondary,
          ),
        ),
        IconButton(
          icon: Icon(Icons.chevron_right, color: DreamscapeColors.textPrimary),
          onPressed: currentPage < totalPages - 1
              ? () => _goToPage(currentPage + 1)
              : null,
        ),
      ],
    );
  }

  Widget _buildDreamItem(Map<String, dynamic> dream) {
    final snippet = dream['snippet'] ?? dream['text'] ?? '';
    final dreamId = dream['dream_id'] ?? '';

    return LiquidGlassContainer(
      backgroundColor: DreamscapeColors.glassMedium,
      borderRadius: BorderRadius.circular(20),
      padding: const EdgeInsets.all(16),
      child: InkWell(
        onTap: () => _showDreamDetail(dream),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: DreamscapeColors.pinkOrchid.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: DreamscapeColors.borderAccent),
              ),
              child: Icon(
                Icons.nights_stay,
                size: 18,
                color: DreamscapeColors.pinkOrchid,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    snippet,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: GoogleFonts.inter(
                      fontSize: 14,
                      color: DreamscapeColors.textPrimary,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'ID: ${dreamId.length > 8 ? dreamId.substring(0, 8) : dreamId}...',
                    style: GoogleFonts.inter(
                      fontSize: 12,
                      color: DreamscapeColors.textSecondary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            IconButton(
              icon: Icon(Icons.edit, size: 20, color: DreamscapeColors.lilac),
              onPressed: () => _editDream(dream),
              tooltip: 'Edit',
            ),
            IconButton(
              icon: Icon(Icons.delete, size: 20, color: Colors.red.shade300),
              onPressed: () => _deleteDream(dream),
              tooltip: 'Delete',
            ),
          ],
        ),
      ),
    );
  }

  void _showDreamDetail(Map<String, dynamic> dream) {
    showDialog(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.transparent,
        child: LiquidGlassContainer(
          backgroundColor: DreamscapeColors.surfaceDark,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: DreamscapeColors.borderSubtle),
          child: Container(
            constraints: const BoxConstraints(maxWidth: 700, maxHeight: 560),
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(Icons.nights_stay, color: DreamscapeColors.pinkOrchid),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Dream Details',
                        style: GoogleFonts.playfairDisplay(
                          fontSize: 24,
                          fontWeight: FontWeight.w700,
                          color: DreamscapeColors.pinkOrchid,
                        ),
                      ),
                    ),
                    IconButton(
                      icon: Icon(
                        Icons.close,
                        color: DreamscapeColors.textPrimary,
                      ),
                      onPressed: () => Navigator.of(context).pop(),
                    ),
                  ],
                ),
                Divider(color: DreamscapeColors.borderSubtle),
                const SizedBox(height: 12),
                Text(
                  'Dream ID: ${dream['dream_id']}',
                  style: GoogleFonts.inter(
                    fontSize: 12,
                    color: DreamscapeColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 14),
                Flexible(
                  child: SingleChildScrollView(
                    child: SelectableText(
                      dream['text'] ?? '',
                      style: GoogleFonts.inter(
                        fontSize: 15,
                        height: 1.65,
                        color: DreamscapeColors.textPrimary,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                Row(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    TextButton.icon(
                      onPressed: () {
                        Navigator.of(context).pop();
                        _editDream(dream);
                      },
                      icon: Icon(
                        Icons.edit,
                        size: 18,
                        color: DreamscapeColors.lilac,
                      ),
                      label: Text(
                        'Edit',
                        style: GoogleFonts.inter(color: DreamscapeColors.lilac),
                      ),
                    ),
                    const SizedBox(width: 8),
                    TextButton.icon(
                      onPressed: () {
                        Navigator.of(context).pop();
                        _deleteDream(dream);
                      },
                      icon: Icon(
                        Icons.delete,
                        size: 18,
                        color: Colors.red.shade300,
                      ),
                      label: Text(
                        'Delete',
                        style: GoogleFonts.inter(color: Colors.red.shade300),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
