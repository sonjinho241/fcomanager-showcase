import '../models/sim_player.dart';

/// 구단가치를 어느 범위로 셀지.
///
/// 앱 전체에 하나만 두고 기억한다(팀마다 따로 두지 않는다). 기본은 [starters].
enum TeamValueScope {
  /// 피치에 올라간 선발만.
  starters,

  /// 선발 + 교체 + 후보.
  all,
}

/// 한 팀의 구단가치. 선발만 센 값과 전부 센 값을 함께 들고 다닌다.
class TeamValueTotals {
  /// 선발 11명(채워진 슬롯)의 시세 합.
  final int starters;

  /// 선발 + 교체 + 후보 전부의 시세 합.
  final int all;

  /// 선발 중 시세를 하나라도 받아왔는지. 하나도 못 받으면 합이 0 이라
  /// 예전 값을 지우지 않기 위해 구분한다.
  final bool hasStarterPrice;

  const TeamValueTotals({
    required this.starters,
    required this.all,
    required this.hasStarterPrice,
  });

  static const empty = TeamValueTotals(
    starters: 0,
    all: 0,
    hasStarterPrice: false,
  );

  int forScope(TeamValueScope scope) =>
      scope == TeamValueScope.starters ? starters : all;
}

/// 시세표([priceOf])로 선발/전체 구단가치를 센다.
///
/// 시세를 못 받은 선수는 그냥 빠진다(합계가 0 이 되지 않도록).
TeamValueTotals sumTeamValue({
  required List<SimPlayer> starters,
  required List<SimPlayer> others,
  required int? Function(SimPlayer player) priceOf,
}) {
  var starterTotal = 0;
  var otherTotal = 0;
  var hasStarterPrice = false;

  for (final player in starters) {
    final price = priceOf(player);
    if (price == null) continue;
    starterTotal += price;
    hasStarterPrice = true;
  }
  for (final player in others) {
    final price = priceOf(player);
    if (price == null) continue;
    otherTotal += price;
  }

  return TeamValueTotals(
    starters: starterTotal,
    all: starterTotal + otherTotal,
    hasStarterPrice: hasStarterPrice,
  );
}
