import '../../search/models/player_search_model.dart';

/// 켜진 소속컬러에 딸린 관계컬러 한 줄.
class RelationColorCandidate {
  final PlayerTeamColor teamColor;

  /// 선발 중 이 관계컬러를 가진 선수. 선발 순서를 따른다.
  final List<int> starterPlayerIds;

  /// 켜지는 데 필요한 인원(1단계 기준). 관계컬러는 대부분 단계가 하나다.
  final int requiredCount;

  const RelationColorCandidate({
    required this.teamColor,
    required this.starterPlayerIds,
    required this.requiredCount,
  });

  /// 선발 중 이 관계컬러를 가진 인원.
  int get starterCount => starterPlayerIds.length;

  bool get applied => starterCount >= requiredCount;
}

/// 시트의 묶음 하나. [club] 이 null 이면 시즌 관계컬러 묶음이다.
class RelationColorGroup {
  final PlayerTeamColor? club;

  /// [club] 의 현재 단계. 시즌 묶음은 0.
  final int clubTier;

  final List<RelationColorCandidate> candidates;

  const RelationColorGroup({
    required this.club,
    required this.clubTier,
    required this.candidates,
  });

  bool get isSeason => club == null;
}

/// 켜진 소속컬러 하나. [buildRelationColorGroups] 의 입력이다.
typedef ActiveClubColor = ({PlayerTeamColor teamColor, int tier});

/// "25-26 레알 마드리드", "2026 프랑스"처럼 시즌 표기 + 소속 이름인 관계컬러.
final RegExp _seasonPrefix = RegExp(r'^(\d{2}-\d{2}|\d{4}) (.+)$');

bool _isSeasonRelation(PlayerTeamColor relation, PlayerTeamColor club) {
  final match = _seasonPrefix.firstMatch(relation.name);
  return match != null && match.group(2) == club.name;
}

/// 켜진 소속컬러마다 그 소속의 관계컬러를 모은다.
///
/// [teamColorIdsByStarter] 는 선발 선수 ID → 그 선수의 팀컬러 ID 이고, 넣은
/// 순서가 후보의 [RelationColorCandidate.starterPlayerIds] 순서가 된다.
///
/// - 소속 묶음은 [activeClubs] 순서를 따르고, 시즌 관계컬러는 성격이 달라
///   소속과 관계없이 맨 아래 한 묶음으로 모은다.
/// - 묶음 안에서는 선발에 멤버가 있는 것(요구 인원에 가까운 순) → 0명 → 이미
///   켜진 것 순이다. 켜진 것은 바로 앞 시트에서 이미 보았기 때문이다.
/// - 보너스가 없는 껍데기 관계컬러(`max_tier` 0)와 요구 인원을 모르는 컬러는 뺀다.
List<RelationColorGroup> buildRelationColorGroups({
  required List<ActiveClubColor> activeClubs,
  required Iterable<PlayerTeamColor> catalog,
  required Map<int, Iterable<int>> teamColorIdsByStarter,
}) {
  if (activeClubs.isEmpty) return const [];

  final startersByColorId = <int, List<int>>{};
  for (final entry in teamColorIdsByStarter.entries) {
    for (final id in entry.value.toSet()) {
      startersByColorId.putIfAbsent(id, () => []).add(entry.key);
    }
  }

  final relationsByClubId = <int, List<PlayerTeamColor>>{};
  for (final teamColor in catalog) {
    if (teamColor.relatedClubIds.isEmpty) continue;
    if (teamColor.maxTier <= 0) continue;
    if (_requiredCountOf(teamColor) <= 0) continue;
    for (final clubId in teamColor.relatedClubIds) {
      relationsByClubId.putIfAbsent(clubId, () => []).add(teamColor);
    }
  }

  RelationColorCandidate candidateOf(PlayerTeamColor teamColor) {
    return RelationColorCandidate(
      teamColor: teamColor,
      starterPlayerIds: startersByColorId[teamColor.id] ?? const [],
      requiredCount: _requiredCountOf(teamColor),
    );
  }

  final groups = <RelationColorGroup>[];
  final seasonById = <int, RelationColorCandidate>{};
  for (final club in activeClubs) {
    final combos = <RelationColorCandidate>[];
    for (final relation in relationsByClubId[club.teamColor.id] ?? const []) {
      if (_isSeasonRelation(relation, club.teamColor)) {
        seasonById[relation.id] = candidateOf(relation);
      } else {
        combos.add(candidateOf(relation));
      }
    }
    if (combos.isEmpty) continue;
    groups.add(
      RelationColorGroup(
        club: club.teamColor,
        clubTier: club.tier,
        candidates: _sorted(combos),
      ),
    );
  }

  if (seasonById.isNotEmpty) {
    groups.add(
      RelationColorGroup(
        club: null,
        clubTier: 0,
        candidates: _sorted(seasonById.values.toList()),
      ),
    );
  }
  return groups;
}

/// 묶음에 나오는 관계컬러 수(여러 소속에 걸친 컬러는 한 번만 센다).
int relationCandidateCount(List<RelationColorGroup> groups) {
  return {
    for (final group in groups)
      for (final candidate in group.candidates) candidate.teamColor.id,
  }.length;
}

/// 관계컬러가 켜질 때의 단계. 관계컬러는 단계가 하나라 요구 인원표의 가장
/// 낮은 단계가 곧 그 단계다. 표가 비었으면 0.
int relationActivationTier(PlayerTeamColor teamColor) {
  final requirements = teamColor.tierRequirements;
  if (requirements.isEmpty) return 0;
  return requirements.keys.reduce((a, b) => a < b ? a : b);
}

int _requiredCountOf(PlayerTeamColor teamColor) {
  final tier = relationActivationTier(teamColor);
  if (tier == 0) return 0;
  return teamColor.tierRequirements[tier] ?? 0;
}

int _rank(RelationColorCandidate candidate) {
  if (candidate.applied) return 2;
  return candidate.starterCount > 0 ? 0 : 1;
}

List<RelationColorCandidate> _sorted(List<RelationColorCandidate> candidates) {
  return candidates..sort((a, b) {
    final byRank = _rank(a).compareTo(_rank(b));
    if (byRank != 0) return byRank;
    final missingA = a.requiredCount - a.starterCount;
    final missingB = b.requiredCount - b.starterCount;
    if (missingA != missingB) return missingA.compareTo(missingB);
    if (a.starterCount != b.starterCount) {
      return b.starterCount.compareTo(a.starterCount);
    }
    return a.teamColor.name.compareTo(b.teamColor.name);
  });
}
