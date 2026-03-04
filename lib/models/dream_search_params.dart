class DreamSearchParams {
  final String mode;
  final int topK;
  final int lengthMinChars;
  final int? lengthMaxChars;
  final double alpha;
  final int lexK;
  final int vecK;
  final String nsfwFilter;

  const DreamSearchParams({
    required this.mode,
    required this.topK,
    required this.lengthMinChars,
    required this.lengthMaxChars,
    required this.alpha,
    required this.lexK,
    required this.vecK,
    required this.nsfwFilter,
  });

  factory DreamSearchParams.defaults() {
    return const DreamSearchParams(
      mode: 'indexed',
      topK: 20,
      lengthMinChars: 0,
      lengthMaxChars: null,
      alpha: 0.8,
      lexK: 50,
      vecK: 50,
      nsfwFilter: 'all',
    );
  }

  DreamSearchParams copyWith({
    String? mode,
    int? topK,
    int? lengthMinChars,
    int? lengthMaxChars,
    bool clearLengthMax = false,
    double? alpha,
    int? lexK,
    int? vecK,
    String? nsfwFilter,
  }) {
    return DreamSearchParams(
      mode: mode ?? this.mode,
      topK: topK ?? this.topK,
      lengthMinChars: lengthMinChars ?? this.lengthMinChars,
      lengthMaxChars: clearLengthMax
          ? null
          : (lengthMaxChars ?? this.lengthMaxChars),
      alpha: alpha ?? this.alpha,
      lexK: lexK ?? this.lexK,
      vecK: vecK ?? this.vecK,
      nsfwFilter: nsfwFilter ?? this.nsfwFilter,
    );
  }

  Map<String, dynamic> toMap() {
    final data = <String, dynamic>{
      'mode': mode,
      'top_k': topK,
      'length_min_chars': lengthMinChars,
      'alpha': alpha,
      'lex_k': lexK,
      'vec_k': vecK,
      'nsfw_filter': nsfwFilter,
    };

    if (lengthMaxChars != null) {
      data['length_max_chars'] = lengthMaxChars;
    }

    return data;
  }
}
