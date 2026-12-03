import '../models/sim_player.dart';

/// 한 선수가 직접 고른 팀컬러(소속/관계). null 이면 자동이다.
///
/// 강화컬러는 고르지 않는다. 게임에서도 물결은 강화단계로 정해져 선택지가 없다.
class PlayerColorPicks {
  final int? affiliationColorId;
  final int? relationshipColorId;

  const PlayerColorPicks({this.affiliationColorId, this.relationshipColorId});

  static const none = PlayerColorPicks();

  bool get isEmpty => affiliationColorId == null && relationshipColorId == null;

  /// [kindLabel] 종류에서 직접 고른 컬러 id. 고른 게 없으면 null.
  int? pickedIdFor(String kindLabel) {
    switch (kindLabel) {
      case affiliationKindLabel:
        return affiliationColorId;
      case relationshipKindLabel:
        return relationshipColorId;
      default:
        return null;
    }
  }

  PlayerColorPicks copyWith({
    int? affiliationColorId,
    bool clearAffiliation = false,
    int? relationshipColorId,
    bool clearRelationship = false,
  }) {
    return PlayerColorPicks(
      affiliationColorId: clearAffiliation
          ? null
          : (affiliationColorId ?? this.affiliationColorId),
      relationshipColorId: clearRelationship
          ? null
          : (relationshipColorId ?? this.relationshipColorId),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is PlayerColorPicks &&
        other.affiliationColorId == affiliationColorId &&
        other.relationshipColorId == relationshipColorId;
  }

  @override
  int get hashCode => Object.hash(affiliationColorId, relationshipColorId);
}

const enhancementKindLabel = '강화컬러';
const affiliationKindLabel = '소속컬러';
const relationshipKindLabel = '관계컬러';

/// 한 카테고리에서 하나만 골라야 하는 종류들. 그 밖의 종류는 손대지 않는다.
const exclusiveTeamColorKinds = {
  enhancementKindLabel,
  affiliationKindLabel,
  relationshipKindLabel,
};

/// 선택 판정에 필요한 후보 한 줄.
class TeamColorCandidate {
  final int teamColorId;

  /// 강화컬러 / 소속컬러 / 관계컬러 / 팀컬러.
  final String kindLabel;

  /// 이 컬러가 선수 능력치를 올려 주는 총합. 자동 선택의 기준이다.
  final int statIncreaseScore;
  final int tier;

  const TeamColorCandidate({
    required this.teamColorId,
    required this.kindLabel,
    required this.statIncreaseScore,
    required this.tier,
  });
}

/// 실제 적용될 후보의 인덱스를 고른다.
///
/// 카테고리마다 하나씩만 켜지며, 직접 고른 컬러가 그 카테고리 후보에 있으면
/// 그것을, 없으면 능력치를 가장 많이 올리는 것을 켠다. 고른 컬러가 인원 조건을
/// 잃어 후보에서 빠졌을 때 화면이 비지 않고 자동으로 돌아가게 하기 위해서다.
Set<int> selectActiveTeamColorIndexes({
  required List<TeamColorCandidate> candidates,
  PlayerColorPicks picks = PlayerColorPicks.none,
}) {
  final active = <int>{};
  final groups = <String, List<int>>{};
  for (var i = 0; i < candidates.length; i++) {
    groups.putIfAbsent(candidates[i].kindLabel, () => []).add(i);
  }

  groups.forEach((kind, indexes) {
    if (!exclusiveTeamColorKinds.contains(kind)) {
      active.addAll(indexes); // 알 수 없는 종류는 그대로 둔다(희귀).
      return;
    }

    final pickedId = picks.pickedIdFor(kind);
    if (pickedId != null) {
      final pickedIndex = indexes.firstWhere(
        (i) => candidates[i].teamColorId == pickedId,
        orElse: () => -1,
      );
      if (pickedIndex >= 0) {
        active.add(pickedIndex);
        return;
      }
    }

    int? bestIndex;
    var bestScore = -1;
    var bestTier = -1;
    for (final i in indexes) {
      final score = candidates[i].statIncreaseScore;
      final tier = candidates[i].tier;
      if (score > bestScore || (score == bestScore && tier > bestTier)) {
        bestScore = score;
        bestTier = tier;
        bestIndex = i;
      }
    }
    if (bestIndex != null) active.add(bestIndex);
  });

  return active;
}

/// 선수 목록에서 선수 id → 직접 고른 컬러 표를 만든다.
Map<int, PlayerColorPicks> playerColorPicksByIdOf(Iterable<SimPlayer> players) {
  final result = <int, PlayerColorPicks>{};
  for (final player in players) {
    if (player.pickedAffiliationColorId == null &&
        player.pickedRelationshipColorId == null) {
      continue;
    }
    result[player.id] = PlayerColorPicks(
      affiliationColorId: player.pickedAffiliationColorId,
      relationshipColorId: player.pickedRelationshipColorId,
    );
  }
  return result;
}
