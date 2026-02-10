import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../services/dream_service.dart';
import '../widgets/dream_form.dart';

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
      final response = await DreamService.listDreams(limit: _limit, offset: _offset);

      if (response['error'] != null) {
        setState(() {
          _error = response['error'];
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
          final response = await DreamService.updateDream(dream['dream_id'], text);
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
      builder: (context) => AlertDialog(
        title: const Text('Delete Dream'),
        content: const Text('Are you sure you want to delete this dream? This action cannot be undone.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            style: TextButton.styleFrom(foregroundColor: Colors.red),
            child: const Text('Delete'),
          ),
        ],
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
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error: $e')),
        );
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
      backgroundColor: Colors.white,
      appBar: AppBar(
        backgroundColor: Colors.white,
        elevation: 0,
        title: Text(
          'Dreams Management',
          style: GoogleFonts.poppins(
            fontSize: 20,
            fontWeight: FontWeight.w600,
            color: Colors.black87,
          ),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _loadDreams,
            tooltip: 'Refresh',
          ),
        ],
      ),
      body: _buildBody(),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _addDream,
        icon: const Icon(Icons.add),
        label: const Text('Add Dream'),
        backgroundColor: const Color(0xFF4285F4),
      ),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF4285F4)),
        ),
      );
    }

    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline, size: 64, color: Colors.grey.shade400),
              const SizedBox(height: 16),
              Text(
                'Something went wrong',
                style: TextStyle(fontSize: 18, color: Colors.grey.shade700),
              ),
              const SizedBox(height: 8),
              Text(
                _error!,
                style: TextStyle(fontSize: 14, color: Colors.grey.shade500),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 24),
              ElevatedButton(
                onPressed: _loadDreams,
                child: const Text('Try Again'),
              ),
            ],
          ),
        ),
      );
    }

    if (_dreams.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.nights_stay, size: 64, color: Colors.grey.shade400),
              const SizedBox(height: 16),
              Text(
                'No dreams yet',
                style: TextStyle(fontSize: 18, color: Colors.grey.shade700),
              ),
              const SizedBox(height: 8),
              Text(
                'Add your first dream to get started',
                style: TextStyle(fontSize: 14, color: Colors.grey.shade500),
              ),
            ],
          ),
        ),
      );
    }

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '$_total dreams total',
                style: TextStyle(fontSize: 14, color: Colors.grey.shade600),
              ),
              _buildPagination(),
            ],
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: ListView.separated(
            padding: const EdgeInsets.only(bottom: 80),
            itemCount: _dreams.length,
            separatorBuilder: (_, __) => const Divider(height: 1),
            itemBuilder: (context, index) => _buildDreamItem(_dreams[index]),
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
          icon: const Icon(Icons.chevron_left),
          onPressed: currentPage > 0 ? () => _goToPage(currentPage - 1) : null,
        ),
        Text(
          'Page ${currentPage + 1} of $totalPages',
          style: TextStyle(fontSize: 14, color: Colors.grey.shade600),
        ),
        IconButton(
          icon: const Icon(Icons.chevron_right),
          onPressed: currentPage < totalPages - 1 ? () => _goToPage(currentPage + 1) : null,
        ),
      ],
    );
  }

  Widget _buildDreamItem(Map<String, dynamic> dream) {
    final snippet = dream['snippet'] ?? dream['text'] ?? '';
    final dreamId = dream['dream_id'] ?? '';

    return ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      leading: Container(
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          color: const Color(0xFFF1F3F4),
          borderRadius: BorderRadius.circular(20),
        ),
        child: const Icon(
          Icons.nights_stay,
          size: 20,
          color: Color(0xFF4285F4),
        ),
      ),
      title: Text(
        snippet,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        style: const TextStyle(fontSize: 14),
      ),
      subtitle: Text(
        'ID: ${dreamId.length > 8 ? dreamId.substring(0, 8) : dreamId}...',
        style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
      ),
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          IconButton(
            icon: const Icon(Icons.edit, size: 20),
            onPressed: () => _editDream(dream),
            tooltip: 'Edit',
          ),
          IconButton(
            icon: Icon(Icons.delete, size: 20, color: Colors.red.shade400),
            onPressed: () => _deleteDream(dream),
            tooltip: 'Delete',
          ),
        ],
      ),
      onTap: () => _showDreamDetail(dream),
    );
  }

  void _showDreamDetail(Map<String, dynamic> dream) {
    showDialog(
      context: context,
      builder: (context) => Dialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        child: Container(
          constraints: const BoxConstraints(maxWidth: 600, maxHeight: 500),
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.nights_stay, color: Color(0xFF4285F4)),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Dream Details',
                      style: GoogleFonts.poppins(
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
              const Divider(),
              const SizedBox(height: 16),
              Text(
                'Dream ID: ${dream['dream_id']}',
                style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
              ),
              const SizedBox(height: 16),
              Flexible(
                child: SingleChildScrollView(
                  child: SelectableText(
                    dream['text'] ?? '',
                    style: const TextStyle(fontSize: 16, height: 1.6),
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
                    icon: const Icon(Icons.edit, size: 18),
                    label: const Text('Edit'),
                  ),
                  const SizedBox(width: 8),
                  TextButton.icon(
                    onPressed: () {
                      Navigator.of(context).pop();
                      _deleteDream(dream);
                    },
                    icon: const Icon(Icons.delete, size: 18),
                    label: const Text('Delete'),
                    style: TextButton.styleFrom(foregroundColor: Colors.red),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
