import '../models/player_search_model.dart';

/// 기본 덩어리. 서버가 덩어리 목록(class_sections)을 아직 안 줬거나, 목록에 없는 기본
/// 키에 클래스가 놓였을 때 이 제목·순서(선언 순서)·시리즈 띄우기로 그린다. 운영자가 콘솔에서
/// 만든 덩어리는 서버 목록으로만 온다.
enum ClassFilterGroup {
  icon('icon'),
  recent('recent'),
  award('award'),
  league('league'),
  competition('competition');

  const ClassFilterGroup(this.key);

  final String key;

  static ClassFilterGroup? tryKey(String? key) {
    for (final group in values) {
      if (group.key == key) return group;
    }
    return null;
  }

  /// 서버에 제목 행이 없을 때 쓰는 기본 제목.
  String defaultTitle({required bool isLegacy}) => switch (this) {
    icon => '아이콘',
    recent => isLegacy ? '이벤트 클래스' : '최근 출시',
    award => '시즌 어워드',
    league => '리그 · 라이브',
    competition => '대회 · 제휴',
  };

  /// 제목 뒤 옅은 보조 문구 기본값. null 이면 붙이지 않는다.
  String? get defaultNote => this == recent ? '최신순' : null;

  /// 같은 시리즈의 연도별 카드(26·25·24 TOTS)를 붙여 두고 시리즈 사이만 띄우는 덩어리.
  bool get clustersBySeries => this == award || this == league;
}

class ClassFilterSection {
  /// 서버 덩어리 키(기본 덩어리면 icon·recent 등, 콘솔이 만든 덩어리면 그 키).
  final String key;
  final bool isLegacy;

  /// 섹션 제목과 옅은 보조 문구. 운영자 콘솔 값이 있으면 그것, 없으면 기본값.
  final String title;
  final String? note;

  /// 시리즈 단위로 끊은 묶음. 시리즈로 끊지 않는 덩어리는 묶음 하나.
  final List<List<PlayerSeason>> clusters;

  const ClassFilterSection({
    required this.key,
    required this.isLegacy,
    required this.title,
    this.note,
    required this.clusters,
  });

  Iterable<PlayerSeason> get seasons => clusters.expand((cluster) => cluster);
}

class ClassFilterLayout {
  final List<ClassFilterSection> mainSections;

  /// 전체 검색 제외 · 직접 선택 시 포함 클래스. 덩어리·지난 클래스 여부와 상관없이 모은다.
  final List<PlayerSeason> optInSeasons;
  final List<ClassFilterSection> legacySections;

  const ClassFilterLayout({
    required this.mainSections,
    required this.optInSeasons,
    required this.legacySections,
  });

  int get legacyCount =>
      legacySections.fold(0, (sum, section) => sum + section.seasons.length);

  bool containsLegacySeason(Set<int> seasonIds) => legacySections.any(
    (section) => section.seasons.any((s) => seasonIds.contains(s.seasonId)),
  );

  /// 서버가 개편 배치를 하나도 내려주지 않으면(배포 전 서버) null → 기존 줄 배치를 쓴다.
  ///
  /// 덩어리 순서·제목·시리즈 띄우기는 서버 덩어리 목록([sectionDefs]) 순서를 따른다. 목록에
  /// 없는 기본 키에 놓인 클래스는 기본 덩어리를 만들어 그 영역 끝에 기본 순서로 붙이고,
  /// 목록에도 기본 키에도 없는 키(지워진 덩어리 등)는 같은 영역의 recent 덩어리로, 미배치
  /// 신규 시즌은 주요 영역의 최근 출시로 보낸다.
  static ClassFilterLayout? build(
    List<PlayerSeason> allSeasons, {
    required bool Function(PlayerSeason season) isOptIn,
    List<PlayerClassSection> sectionDefs = const [],
  }) {
    // 선수가 아직 0명인 시즌(출시 당일 크롤 전)은 눌러도 결과가 없으므로 숨긴다.
    final seasons = allSeasons.where((s) => !s.hasNoPlayers).toList();
    if (!seasons.any((s) => s.displayGroup != null)) return null;

    String sectionId(String key, bool isLegacy) =>
        '${isLegacy ? 'legacy' : 'main'}:$key';
    final defs = <String, PlayerClassSection>{
      for (final def in [
        ...sectionDefs,
      ]..sort((a, b) => a.position.compareTo(b.position)))
        if (def.title.trim().isNotEmpty)
          sectionId(def.groupKey, def.isLegacy): def,
    };

    final optIn = <PlayerSeason>[];
    final bySection = <String, List<PlayerSeason>>{};
    for (final season in seasons) {
      if (isOptIn(season)) {
        optIn.add(season);
        continue;
      }
      var key = season.displayGroup ?? ClassFilterGroup.recent.key;
      final isLegacy = season.isLegacy == true;
      final known =
          defs.containsKey(sectionId(key, isLegacy)) ||
          ClassFilterGroup.tryKey(key) != null;
      if (!known) key = ClassFilterGroup.recent.key;
      bySection.putIfAbsent(sectionId(key, isLegacy), () => []).add(season);
    }

    // 덩어리 안: 순서값 → 최신(큰 season_id). 미배치 신규 시즌은 순서 0이라 맨 앞.
    int bySeasonOrder(PlayerSeason a, PlayerSeason b) {
      final byPosition = (a.groupPosition ?? 0).compareTo(b.groupPosition ?? 0);
      if (byPosition != 0) return byPosition;
      return b.seasonId.compareTo(a.seasonId);
    }

    optIn.sort((a, b) {
      final byLegacy = (a.isLegacy == true ? 1 : 0).compareTo(
        b.isLegacy == true ? 1 : 0,
      );
      return byLegacy != 0 ? byLegacy : bySeasonOrder(a, b);
    });

    List<ClassFilterSection> sections(bool isLegacy) {
      final ids = [
        for (final def in defs.values)
          if (def.isLegacy == isLegacy) sectionId(def.groupKey, isLegacy),
        for (final group in ClassFilterGroup.values)
          if (!defs.containsKey(sectionId(group.key, isLegacy)))
            sectionId(group.key, isLegacy),
      ];
      return [
        for (final id in ids)
          if (bySection[id] case final list? when list.isNotEmpty)
            _section(id, isLegacy, defs[id], list..sort(bySeasonOrder)),
      ];
    }

    return ClassFilterLayout(
      mainSections: sections(false),
      optInSeasons: optIn,
      legacySections: sections(true),
    );
  }

  static ClassFilterSection _section(
    String id,
    bool isLegacy,
    PlayerClassSection? def,
    List<PlayerSeason> seasons,
  ) {
    final key = id.substring(id.indexOf(':') + 1);
    final builtin = ClassFilterGroup.tryKey(key);
    final seriesGap = def?.seriesGap ?? builtin?.clustersBySeries ?? false;
    return ClassFilterSection(
      key: key,
      isLegacy: isLegacy,
      title:
          def?.title.trim() ?? builtin?.defaultTitle(isLegacy: isLegacy) ?? key,
      // 콘솔에서 저장한 덩어리는 보조 문구도 그 값(비우면 생략)을 따른다.
      note: def != null ? _blankToNull(def.note) : builtin?.defaultNote,
      clusters: seriesGap ? clusterBySeries(seasons) : [seasons],
    );
  }

  static String? _blankToNull(String? value) {
    final trimmed = value?.trim();
    return trimmed == null || trimmed.isEmpty ? null : trimmed;
  }

  /// 이웃한 카드의 시리즈 키가 바뀌는 곳에서 끊는다. 순서는 바꾸지 않는다.
  static List<List<PlayerSeason>> clusterBySeries(List<PlayerSeason> seasons) {
    final clusters = <List<PlayerSeason>>[];
    String? previousKey;
    for (final season in seasons) {
      final key = seriesKey(season.className);
      if (clusters.isEmpty || key != previousKey) clusters.add([]);
      clusters.last.add(season);
      previousKey = key;
    }
    return clusters;
  }

  /// "26 TOTS (Team of the Season)" → "TOTS". 앞 연도와 괄호 설명을 떼고, PL 의
  /// 옛 A·S 표기(19 PLA·19 PLS)는 한 시리즈로 본다.
  static String seriesKey(String className) {
    final key = className
        .split('(')
        .first
        .replaceFirst(RegExp(r'^\d+\s*'), '')
        .replaceAll(RegExp(r'[^A-Za-z0-9]'), '')
        .toUpperCase();
    return RegExp(r'^PL[AS]$').hasMatch(key) ? 'PL' : key;
  }
}
