import '../models/player_search_model.dart';
import '../models/price_model.dart';

/// 선수 디테일 미리보기 카드에 세우는 값들의 계산 규칙.
/// 화면에 넣기 전 단계의 순수 함수만 둔다.

/// 시세 썸네일이 보여주는 구간. 시세 시트가 처음 여는 기간(1개월)과 같은 값이라
/// 카드에서 본 모양이 시트에서 그대로 이어진다.
const int kSparklinePeriodDays = 30;

/// 스파크라인에 그릴 가격 목록. 최근 [days]개(하루 한 점)만 남긴다.
/// 점이 두 개 미만이면 선이 되지 않는다.
List<int> sparklinePrices(
  List<PricePoint> history, {
  int days = kSparklinePeriodDays,
}) {
  if (history.length < 2) return const [];

  final recent = history.length > days
      ? history.sublist(history.length - days)
      : history;
  return [for (final point in recent) point.price];
}

/// 클럽 경력 카드에 세우는 가장 최근 팀. 경력 목록은 최신이 맨 앞이다.
/// 이미 은퇴했거나 연도가 닫혀 있어도 마지막으로 뛴 팀을 그대로 보여준다.
String? latestClubName(List<PlayerClubCareer> career) {
  if (career.isEmpty) return null;

  final club = career.first.club.trim();
  return club.isEmpty ? null : club;
}
