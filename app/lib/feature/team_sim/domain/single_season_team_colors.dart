import 'package:fco_manager/feature/search/models/player_search_model.dart';

/// 팀 로고로 고를 수 있는 단일 시즌 팀컬러(TOTS·ICON·Warriors of Glory 등).
///
/// 넥슨은 이들을 구단과 같은 소속컬러(`club`)로 분류하지만 `clubs` 표에는 없다.
/// 그래서 리그 → 팀 고르개로는 닿지 않는다. 소속컬러 가운데 구단·국가 이름이
/// 아니고, 엠블럼이 있고, 이름이 영문인 것을 고른다. 한글 이름은 해체된
/// 구단(상주 상무 등)이나 국가라 시즌 팀이 아니다(2026-10-27 메타데이터 실측).
///
/// 최근에 나온 시즌이 위로 오도록 id 역순으로 둔다.
List<PlayerTeamColor> singleSeasonTeamColors(PlayerSearchMetadata metadata) {
  final clubNames = {for (final club in metadata.clubs) club.name};
  final nationNames = {for (final nation in metadata.nations) nation.name};
  final colors = [
    for (final color in metadata.teamColors)
      if (color.teamColorType == 'club' &&
          color.iconUrl != null &&
          !clubNames.contains(color.name) &&
          !nationNames.contains(color.name) &&
          !_hangul.hasMatch(color.name))
        color,
  ];
  colors.sort((a, b) => b.id.compareTo(a.id));
  return colors;
}

final _hangul = RegExp('[가-힣]');
