class DreamSearchParams {
  final String mode;
  final int batchSize;
  final int lengthMinChars;
  final int? lengthMaxChars;
  final double alpha;
  final int lexK;
  final int vecK;
  final String nsfwFilter;
  final int rrf_k;

  const DreamSearchParams({
    required this.mode,
    required this.batchSize,
    required this.lengthMinChars,
    required this.lengthMaxChars,
    required this.alpha,
    required this.lexK,
    required this.vecK,
    required this.nsfwFilter,
    required this.rrf_k,
  });

  factory DreamSearchParams.defaults() {
    return const DreamSearchParams(
      mode: 'rerank',
      batchSize: 20,
      lengthMinChars: 20,
      lengthMaxChars: null,
      alpha: 0.2,
      lexK: 100,
      vecK: 50,

      nsfwFilter: 'all',
      rrf_k: 30,
    );
  }

  DreamSearchParams copyWith({
    String? mode,
    int? batchSize,
    int? lengthMinChars,
    int? lengthMaxChars,
    bool clearLengthMax = false,
    double? alpha,
    int? lexK,
    int? vecK,
    String? nsfwFilter,
    int? rrf_k,
  }) {
    return DreamSearchParams(
      mode: mode ?? this.mode,
      batchSize: batchSize ?? this.batchSize,
      lengthMinChars: lengthMinChars ?? this.lengthMinChars,
      lengthMaxChars: clearLengthMax
          ? null
          : (lengthMaxChars ?? this.lengthMaxChars),
      alpha: alpha ?? this.alpha,
      lexK: lexK ?? this.lexK,
      vecK: vecK ?? this.vecK,
      nsfwFilter: nsfwFilter ?? this.nsfwFilter,
      rrf_k: rrf_k ?? this.rrf_k,
    );
  }

  static DreamSearchParams withModeDefaults(
    String mode, {
    required DreamSearchParams base,
  }) {
    switch (mode) {
      case 'hybrid':
        return base.copyWith(
          mode: mode,
          alpha: 0.7,
          lexK: 80,
          vecK: 30,
          lengthMinChars: 50,
        );
      case 'rrf':
        return base.copyWith(
          mode: mode,
          alpha: 0.7,
          lexK: 80,
          vecK: 30,
          rrf_k: 60,
          lengthMinChars: 50,
        );
      case 'rerank':
        return base.copyWith(
          mode: mode,
          alpha: 0.2,
          lexK: 100,
          lengthMinChars: 10,
        );
      case 'vector':
        return base.copyWith(mode: mode, vecK: 50, lengthMinChars: 50);
      case 'indexed':
        return base.copyWith(mode: mode, lexK: 50, lengthMinChars: 50);
      default:
        return base.copyWith(
          mode: mode,
          alpha: 0.7,
          lexK: 100,
          vecK: 20,
          rrf_k: 60,
          lengthMinChars: 50,
        );
    }
  }

  Map<String, dynamic> toMap() {
    final data = <String, dynamic>{
      'mode': mode,
      'batch_size': batchSize,
      // Legacy alias for backwards compatibility.
      'top_k': batchSize,
      'length_min_chars': lengthMinChars,
      'alpha': alpha,
      'lex_k': lexK,
      'vec_k': vecK,
      'nsfw_filter': nsfwFilter,
      "rrf_k": rrf_k,
    };

    if (lengthMaxChars != null) {
      data['length_max_chars'] = lengthMaxChars;
    }

    return data;
  }
}
