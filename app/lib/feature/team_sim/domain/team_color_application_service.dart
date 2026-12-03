import '../../search/models/player_search_model.dart';
import '../../search/utils/team_color_logic.dart';
import '../models/sim_player.dart';
import 'team_color_pick_policy.dart';

class TeamColorBonusKey {
  final int teamColorId;
  final int tier;

  const TeamColorBonusKey({required this.teamColorId, required this.tier});

  @override
  bool operator ==(Object other) {
    return other is TeamColorBonusKey &&
        other.teamColorId == teamColorId &&
        other.tier == tier;
  }

  @override
  int get hashCode => Object.hash(teamColorId, tier);
}

class AppliedTeamColor {
  final PlayerTeamColor teamColor;
  final int tier;

  /// 이 컬러를 실제로 받는 선수들.
  final Set<int> playerIds;

  /// 단계를 결정하는(요구 인원과 비교되는) 인원 수.
  /// 소속/관계는 컬러를 공유하는 인원과 같지만, 강화 물결은 그 물결 *자격* 인원이라
  /// 실제 받는 인원([playerIds])보다 많을 수 있다(상위 물결로 빠진 선수 포함).
  final int gatingCount;

  const AppliedTeamColor({
    required this.teamColor,
    required this.tier,
    required this.playerIds,
    required this.gatingCount,
  });

  TeamColorBonusKey get bonusKey {
    return TeamColorBonusKey(teamColorId: teamColor.id, tier: tier);
  }
}

class TeamColorApplication {
  final List<AppliedTeamColor> colors;

  const TeamColorApplication({required this.colors});

  static const empty = TeamColorApplication(colors: []);

  Set<TeamColorBonusKey> get bonusKeys {
    return {for (final color in colors) color.bonusKey};
  }

  Map<int, List<TeamColorBonusKey>> get bonusKeysByPlayerId {
    final result = <int, List<TeamColorBonusKey>>{};
    for (final color in colors) {
      for (final playerId in color.playerIds) {
        result.putIfAbsent(playerId, () => []).add(color.bonusKey);
      }
    }
    return result;
  }
}

/// 컬러 조건은 채웠지만 같은 카테고리의 다른 컬러를 받는 선수.
///
/// 인원 조건을 채운 선수와 실제로 컬러를 받는 선수가 다를 수 있어, 시트에서
/// "왜 인원이 더 적은지"를 이 목록으로 설명한다.
class TeamColorEligibleOnlyPlayer {
  final int playerId;

  /// 이 선수가 대신 받는 컬러 이름. 알 수 없으면 null.
  final String? appliedColorName;

  /// 대신 받는 컬러의 단계. [appliedColorName] 이 null 이면 0.
  final int appliedTier;

  const TeamColorEligibleOnlyPlayer({
    required this.playerId,
    this.appliedColorName,
    this.appliedTier = 0,
  });

  @override
  bool operator ==(Object other) {
    return other is TeamColorEligibleOnlyPlayer &&
        other.playerId == playerId &&
        other.appliedColorName == appliedColorName &&
        other.appliedTier == appliedTier;
  }

  @override
  int get hashCode => Object.hash(playerId, appliedColorName, appliedTier);
}

/// 팀 전체에 실제로 적용 중인 팀컬러 한 줄(이름 + 단계 + 받는 선수).
class TeamAppliedColor {
  /// 효과(능력치 보너스)를 조회할 팀컬러 id. 알 수 없으면 0.
  final int teamColorId;

  final String name;
  final int tier;

  /// 이 컬러를 실제로 받는 선발 선수 id. 피치 슬롯 순서를 지킨다.
  final List<int> playerIds;

  /// 조건은 채웠지만 다른 컬러를 받는 선수들.
  final List<TeamColorEligibleOnlyPlayer> eligibleOnly;

  /// 이 단계가 요구하는 인원 수. 알 수 없으면 0.
  final int requiredCount;

  /// 단계를 결정한 인원 수(강화 물결은 자격 인원).
  final int gatingCount;

  const TeamAppliedColor({
    this.teamColorId = 0,
    required this.name,
    required this.tier,
    this.playerIds = const [],
    this.eligibleOnly = const [],
    this.requiredCount = 0,
    this.gatingCount = 0,
  });

  /// 이 컬러를 실제로 받는 선발 인원 수.
  int get playerCount => playerIds.length;

  @override
  bool operator ==(Object other) {
    return other is TeamAppliedColor &&
        other.teamColorId == teamColorId &&
        other.name == name &&
        other.tier == tier &&
        other.requiredCount == requiredCount &&
        other.gatingCount == gatingCount &&
        _listEquals(other.playerIds, playerIds) &&
        _listEquals(other.eligibleOnly, eligibleOnly);
  }

  @override
  int get hashCode => Object.hash(name, tier, playerIds.length);
}

bool _listEquals<T>(List<T> a, List<T> b) {
  if (a.length != b.length) return false;
  for (var i = 0; i < a.length; i++) {
    if (a[i] != b[i]) return false;
  }
  return true;
}

/// 종류별로 묶은 "지금 이 팀에 적용 중인" 팀컬러.
/// 피치 왼쪽 아래 팀컬러 칩이 이 값을 그대로 보여준다.
class TeamAppliedColors {
  final List<TeamAppliedColor> enhancement;
  final List<TeamAppliedColor> affiliation;
  final List<TeamAppliedColor> relationship;

  const TeamAppliedColors({
    required this.enhancement,
    required this.affiliation,
    required this.relationship,
  });

  static const empty = TeamAppliedColors(
    enhancement: [],
    affiliation: [],
    relationship: [],
  );

  bool get isEmpty =>
      enhancement.isEmpty && affiliation.isEmpty && relationship.isEmpty;
}

/// 팀컬러 종류 라벨. 강화/소속/관계 외에는 분류를 알 수 없는 컬러다.
String teamColorKindLabel(PlayerTeamColor teamColor) {
  if (isEnhancementWaveTeamColor(teamColor)) return enhancementKindLabel;
  if (isAffiliationTeamColor(teamColor)) return affiliationKindLabel;
  if (isRelationshipTeamColor(teamColor)) return relationshipKindLabel;
  return '팀컬러';
}

/// 실제 적용되는 (컬러, 단계, 인원) 목록을 종류별로 묶고 위계 순으로 정렬한다.
TeamAppliedColors summarizeAppliedTeamColors(
  Iterable<({PlayerTeamColor teamColor, TeamAppliedColor applied})> applied,
) {
  final byKind = <String, List<TeamAppliedColor>>{};
  for (final entry in applied) {
    byKind
        .putIfAbsent(teamColorKindLabel(entry.teamColor), () => [])
        .add(entry.applied);
  }

  // 강화컬러는 단계가 아니라 물결 등급(동<은<금<백금)이 위계라 그 순서로 정렬한다.
  byKind['강화컬러']?.sort(
    (a, b) => enhancementWaveNamesInOrder
        .indexOf(b.name)
        .compareTo(enhancementWaveNamesInOrder.indexOf(a.name)),
  );
  for (final kind in const ['소속컬러', '관계컬러', '팀컬러']) {
    byKind[kind]?.sort((a, b) {
      if (a.tier != b.tier) return b.tier.compareTo(a.tier);
      if (a.playerCount != b.playerCount) {
        return b.playerCount.compareTo(a.playerCount);
      }
      return a.name.compareTo(b.name);
    });
  }

  return TeamAppliedColors(
    enhancement: byKind['강화컬러'] ?? const [],
    affiliation: byKind['소속컬러'] ?? const [],
    // 종류를 알 수 없는 컬러는 인원 조건이 붙는 관계컬러 쪽에 함께 보여준다.
    relationship: [...?byKind['관계컬러'], ...?byKind['팀컬러']],
  );
}

class TeamColorApplicationService {
  const TeamColorApplicationService();

  TeamColorApplication resolve({
    required Iterable<SimPlayer> starters,
    required List<PlayerTeamColor> enhancementTeamColorCatalog,
  }) {
    final starterList = starters.toList(growable: false);
    if (starterList.isEmpty) return TeamColorApplication.empty;

    final applied = <AppliedTeamColor>[
      ..._resolveSquadCountColors(starterList),
      ..._resolveEnhancementColors(starterList, enhancementTeamColorCatalog),
    ];
    return TeamColorApplication(colors: applied);
  }

  List<AppliedTeamColor> _resolveSquadCountColors(List<SimPlayer> starters) {
    final playersByColorId = <int, Set<int>>{};
    final colorsById = <int, PlayerTeamColor>{};

    for (final player in starters) {
      final seenForPlayer = <int>{};
      for (final teamColor in player.teamColors) {
        if (isEnhancementWaveTeamColor(teamColor)) continue;
        if (!seenForPlayer.add(teamColor.id)) continue;

        playersByColorId
            .putIfAbsent(teamColor.id, () => <int>{})
            .add(player.id);
        colorsById[teamColor.id] = teamColor;
      }
    }

    final applied = <AppliedTeamColor>[];
    for (final entry in playersByColorId.entries) {
      final teamColor = colorsById[entry.key];
      if (teamColor == null) continue;

      final tier = _highestTierForCount(teamColor, entry.value.length);
      if (tier <= 0) continue;

      applied.add(
        AppliedTeamColor(
          teamColor: teamColor,
          tier: tier,
          playerIds: Set<int>.unmodifiable(entry.value),
          gatingCount: entry.value.length,
        ),
      );
    }
    return applied;
  }

  /// 강화컬러(물결) 적용. 소속컬러와 같은 "인원 사다리"를 따르되 두 가지 특수 규칙:
  ///
  /// 1. 한 선수는 자기 강화로 자격이 되는 모든 물결(동≤은≤금≤백금)에 카운트된다.
  ///    (11강 선수는 백금뿐 아니라 금/은/동 인원에도 포함)
  /// 2. 각 물결의 활성 단계는 그 물결 자격 인원 수로 정해지고, 선수는 자격 있는 물결 중
  ///    가장 높은 **활성** 물결 하나를 받는다. 상위가 인원 미달이면 한 단계 낮은 물결로 내려간다.
  ///    (예: 11강이라도 백금 인원이 안 차면 금빛을 받음)
  List<AppliedTeamColor> _resolveEnhancementColors(
    List<SimPlayer> starters,
    List<PlayerTeamColor> catalog,
  ) {
    if (catalog.isEmpty) return const [];

    // 랭크(0=동,1=은,2=금,3=백금) → 컬러. 일부 물결이 누락돼도 어긋나지 않게 이름으로 매핑.
    final byName = {for (final color in catalog) color.name: color};
    final waveByRank = [
      for (final name in enhancementWaveNamesInOrder) byName[name],
    ];

    // 각 물결에 자격이 되는 선발 인원(누적: 상위 자격이면 하위에도 포함).
    final eligible = [for (var i = 0; i < waveByRank.length; i++) <int>{}];
    for (final player in starters) {
      final maxRank = maxEnhancementWaveIndex(player.enhancement);
      for (var rank = 0; rank <= maxRank && rank < waveByRank.length; rank++) {
        eligible[rank].add(player.id);
      }
    }

    // 각 물결의 활성 단계(인원수 기준).
    final activeTier = [
      for (var rank = 0; rank < waveByRank.length; rank++)
        waveByRank[rank] == null
            ? 0
            : _highestTierForCount(waveByRank[rank]!, eligible[rank].length),
    ];

    // 선수마다 자격 있는 물결 중 가장 높은 활성 물결 하나에 배정(없으면 한 단계씩 낮춤).
    final playerIdsByRank = <int, Set<int>>{};
    for (final player in starters) {
      var rank = maxEnhancementWaveIndex(player.enhancement);
      if (rank >= waveByRank.length) rank = waveByRank.length - 1;
      for (; rank >= 0; rank--) {
        if (waveByRank[rank] != null && activeTier[rank] > 0) {
          playerIdsByRank.putIfAbsent(rank, () => <int>{}).add(player.id);
          break;
        }
      }
    }

    return [
      for (final entry in playerIdsByRank.entries)
        AppliedTeamColor(
          teamColor: waveByRank[entry.key]!,
          tier: activeTier[entry.key],
          playerIds: Set<int>.unmodifiable(entry.value),
          // 단계 게이팅은 '받는 인원'이 아니라 그 물결 '자격 인원' 기준.
          gatingCount: eligible[entry.key].length,
        ),
    ];
  }

  /// 해당 컬러의 [tier] 단계가 요구하는 선발 인원 수. (검토용 표시)
  /// 소속/관계 컬러의 인원 게이팅을 화면에서 검증할 수 있게 노출한다.
  int requiredPlayersForTier(PlayerTeamColor teamColor, int tier) {
    return teamColor.tierRequirements[tier] ?? 0;
  }

  /// 인원 [playerCount] 로 켤 수 있는 가장 높은 단계. 켤 수 없으면 0.
  ///
  /// 요구 인원(`tier_requirements`)이 없는 컬러는 **적용하지 않는다**. 예전에는
  /// 3/6/8/11 같은 기본 사다리로 대신 채웠지만, 요구 인원이 비어 있는 컬러는
  /// 실제로 두 부류뿐이라 그 추정이 항상 틀린 쪽으로 작동했다:
  ///
  /// - `단일팀`/`단일국가`: 모든 선수가 들고 있어 인원수 게이팅이 무의미하다.
  ///   추정 사다리를 쓰면 클럽이 뒤섞인 스쿼드도 11명만 채우면 4단계가 켜지고,
  ///   전 능력치 +4라 점수 싸움에서 진짜 소속 컬러(예: 레알 마드리드)를 밀어냈다.
  /// - 보너스가 없는 껍데기 관계 컬러(`max_tier` 0): 켜도 올려 주는 능력치가 없다.
  ///
  /// [maxTier] 는 실제 보너스가 있는 최고 단계라, 0이면 데이터 없음으로 본다.
  int _highestTierForCount(PlayerTeamColor teamColor, int playerCount) {
    final requirements = teamColor.tierRequirements;
    if (requirements.isEmpty || teamColor.maxTier <= 0) return 0;

    var selectedTier = 0;
    for (final entry in requirements.entries) {
      if (entry.key <= teamColor.maxTier &&
          entry.value <= playerCount &&
          entry.key > selectedTier) {
        selectedTier = entry.key;
      }
    }
    return selectedTier;
  }
}
