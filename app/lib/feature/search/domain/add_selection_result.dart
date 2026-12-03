import '../models/player_add_selection.dart';

/// 추가하기로 넘길 때 모든 선수가 들어가는 강화단계.
const int kAddSelectionEnhancement = 1;

/// 검색 결과에서 체크한 행(선수+강화단계)을 실제로 넘길 선수 목록으로 바꾼다.
///
/// 같은 선수(id)의 여러 강화 행을 체크했어도 한 장만 남기고, 강화단계는
/// 모두 [kAddSelectionEnhancement] 로 통일한다. 순서는 처음 체크한 순서를 따른다.
List<PlayerAddSelection> collapseAddSelections(List<PlayerAddSelection> rows) {
  final seen = <int>{};
  return [
    for (final row in rows)
      if (seen.add(row.item.id))
        PlayerAddSelection(
          item: row.item,
          enhancement: kAddSelectionEnhancement,
        ),
  ];
}

/// 체크한 행 중 실제로 들어갈 선수 수(같은 선수는 한 명으로 센다).
int countAddSelectionPlayers(List<PlayerAddSelection> rows) {
  return {for (final row in rows) row.item.id}.length;
}
