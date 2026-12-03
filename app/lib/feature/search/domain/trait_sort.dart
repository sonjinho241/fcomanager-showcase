import '../models/player_search_model.dart';

/// 특성 선택 목록의 정렬 규칙.
///
/// 아래 목록은 사용자가 자주 찾는 순서대로 손으로 배열한 것이다(공격형 → 일반 →
/// 선호 → GK). 목록에 없는 특성 = 크롤러가 새로 가져왔거나 이름이 바뀐 특성이므로
/// 맨 아래에 묻히지 않도록 **맨 위로** 올린다.

const List<String> kPreferredTraitOrder = [
  "라인 브레이커",
  "트릭스터",
  "크로스 포쳐",
  "아크로바틱 피니셔",
  "스피드 스터",
  "타이탄",
  "2개의 심장",
  "레이저 슈터",
  "커맨더",
  "체이서",
  "파이터",
  "프레데터",
  "와일드 태클러",
  "블로커",
  "GK 데드아이",
  "GK 빠른 반응",
  "GK 공중볼 장악",

  "예리한 감아차기",
  "파워 헤더",
  "아웃사이드 슈팅/크로스",
  "패스 마스터",
  "승부욕",
  "화려한 개인기",
  "화려한 걷어내기",
  "주발 선호",
  "강철몸",
  "유리몸",
  "장거리 스로잉",
  "초 장거리 스로인",
  "트러블 메이커",
  "선호 포지션 고집",

  "개인 플레이 선호",
  " 긴 패스 선호",
  "스피드 드리블러",
  "테크니컬 드리블러",
  "슬라이딩 태클 선호",
  "얼리 크로스 선호",
  "중거리 슛 선호",
  "칩 슛 선호",
  "파울 유도 선호",
  "플레이 메이커",

  "GK 침착한 1:1 수비",
  "스위퍼 키퍼",
  "GK 멀리 던지기",
  "GK 능숙한 펀칭",
  "GK 적극적 크로스 수비",
  "GK 소극적 크로스 수비",
  "GK 공격 가담",
];

String _normalizeTraitName(String name) => name.replaceAll(RegExp(r'\s+'), '');

int _orderIndexOf(String name) => kPreferredTraitOrder.indexWhere(
  (candidate) => _normalizeTraitName(candidate) == _normalizeTraitName(name),
);

/// 손으로 정한 순서대로 정렬하되, 목록에 없는 신규 특성을 맨 위로 올린다.
List<PlayerTrait> sortTraits(List<PlayerTrait> traits) {
  final sorted = List<PlayerTrait>.of(traits);
  sorted.sort((a, b) {
    final aIndex = _orderIndexOf(a.name);
    final bIndex = _orderIndexOf(b.name);
    // 둘 다 신규면 이름순으로 둔다.
    if (aIndex < 0 && bIndex < 0) return a.name.compareTo(b.name);
    // 한쪽만 신규면 신규가 위로 온다.
    if (aIndex < 0 || bIndex < 0) return aIndex < 0 ? -1 : 1;
    return aIndex.compareTo(bIndex);
  });
  return sorted;
}
