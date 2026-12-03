import '../models/player_search_model.dart';

enum SearchResultPreviewType {
  newTrait('new_trait', '신규 특성'),
  pay('pay', '급여'),
  overall('overall', '오버롤'),
  pace('pace', '속력'),
  acceleration('acceleration', '가속력'),
  finishing('finishing', '골 결정력'),
  shotPower('shot_power', '슛 파워'),
  longShot('long_shot', '중거리 슛'),
  positioning('positioning', '위치 선정'),
  volley('volley', '발리슛'),
  penaltyKick('penalty_kick', '페널티 킥'),
  shortPass('short_pass', '짧은 패스'),
  vision('vision', '시야'),
  crossing('crossing', '크로스'),
  longPass('long_pass', '긴 패스'),
  freeKick('free_kick', '프리킥'),
  curve('curve', '커브'),
  dribble('dribble', '드리블'),
  ballControl('ball_control', '볼 컨트롤'),
  agility('agility', '민첩성'),
  balance('balance', '밸런스'),
  reactions('reactions', '반응 속도'),
  marking('marking', '대인 수비'),
  tackle('tackle', '태클'),
  interception('interception', '가로채기'),
  heading('heading', '헤더'),
  slidingTackle('sliding_tackle', '슬라이딩 태클'),
  strength('strength', '몸싸움'),
  stamina('stamina', '스태미너'),
  aggression('aggression', '적극성'),
  jumping('jumping', '점프'),
  composure('composure', '침착성'),
  gkDiving('gk_diving', 'GK 다이빙'),
  gkHandling('gk_handling', 'GK 핸들링'),
  gkKick('gk_kick', 'GK 킥'),
  gkReflexes('gk_reflexes', 'GK 반응속도'),
  gkPositioning('gk_positioning', 'GK 위치선정'),
  height('height', '키'),
  weight('weight', '몸무게'),
  foot('foot', '주발·약발');

  final String key;
  final String label;

  const SearchResultPreviewType(this.key, this.label);
}

extension SearchResultPreviewTypeLabels on SearchResultPreviewType {
  String get shortLabel {
    switch (this) {
      case SearchResultPreviewType.newTrait:
        return '신특';
      case SearchResultPreviewType.pay:
        return '급여';
      case SearchResultPreviewType.overall:
        return '오버롤';
      case SearchResultPreviewType.pace:
        return '속력';
      case SearchResultPreviewType.acceleration:
        return '가속';
      case SearchResultPreviewType.finishing:
        return '골결';
      case SearchResultPreviewType.shotPower:
        return '슛파워';
      case SearchResultPreviewType.longShot:
        return '중거리';
      case SearchResultPreviewType.positioning:
        return '위치';
      case SearchResultPreviewType.volley:
        return '발리';
      case SearchResultPreviewType.penaltyKick:
        return 'PK';
      case SearchResultPreviewType.shortPass:
        return '짧패';
      case SearchResultPreviewType.vision:
        return '시야';
      case SearchResultPreviewType.crossing:
        return '크로스';
      case SearchResultPreviewType.longPass:
        return '긴패';
      case SearchResultPreviewType.freeKick:
        return '프킥';
      case SearchResultPreviewType.curve:
        return '커브';
      case SearchResultPreviewType.dribble:
        return '드리블';
      case SearchResultPreviewType.ballControl:
        return '볼컨';
      case SearchResultPreviewType.agility:
        return '민첩';
      case SearchResultPreviewType.balance:
        return '밸런스';
      case SearchResultPreviewType.reactions:
        return '반속';
      case SearchResultPreviewType.marking:
        return '대인';
      case SearchResultPreviewType.tackle:
        return '태클';
      case SearchResultPreviewType.interception:
        return '가로채기';
      case SearchResultPreviewType.heading:
        return '헤더';
      case SearchResultPreviewType.slidingTackle:
        return '슬태클';
      case SearchResultPreviewType.strength:
        return '몸싸움';
      case SearchResultPreviewType.stamina:
        return '스태';
      case SearchResultPreviewType.aggression:
        return '적극';
      case SearchResultPreviewType.jumping:
        return '점프';
      case SearchResultPreviewType.composure:
        return '침착';
      case SearchResultPreviewType.gkDiving:
        return 'GK다이빙';
      case SearchResultPreviewType.gkHandling:
        return 'GK핸들';
      case SearchResultPreviewType.gkKick:
        return 'GK킥';
      case SearchResultPreviewType.gkReflexes:
        return 'GK반응';
      case SearchResultPreviewType.gkPositioning:
        return 'GK위치';
      case SearchResultPreviewType.height:
        return '키';
      case SearchResultPreviewType.weight:
        return '몸무게';
      case SearchResultPreviewType.foot:
        return '발';
    }
  }

  String? get attributeLabel {
    switch (this) {
      case SearchResultPreviewType.pace:
        return '속력';
      case SearchResultPreviewType.acceleration:
        return '가속력';
      case SearchResultPreviewType.finishing:
        return '골 결정력';
      case SearchResultPreviewType.shotPower:
        return '슛 파워';
      case SearchResultPreviewType.longShot:
        return '중거리 슛';
      case SearchResultPreviewType.positioning:
        return '위치 선정';
      case SearchResultPreviewType.volley:
        return '발리슛';
      case SearchResultPreviewType.penaltyKick:
        return '페널티 킥';
      case SearchResultPreviewType.shortPass:
        return '짧은 패스';
      case SearchResultPreviewType.vision:
        return '시야';
      case SearchResultPreviewType.crossing:
        return '크로스';
      case SearchResultPreviewType.longPass:
        return '긴 패스';
      case SearchResultPreviewType.freeKick:
        return '프리킥';
      case SearchResultPreviewType.curve:
        return '커브';
      case SearchResultPreviewType.dribble:
        return '드리블';
      case SearchResultPreviewType.ballControl:
        return '볼 컨트롤';
      case SearchResultPreviewType.agility:
        return '민첩성';
      case SearchResultPreviewType.balance:
        return '밸런스';
      case SearchResultPreviewType.reactions:
        return '반응 속도';
      case SearchResultPreviewType.marking:
        return '대인 수비';
      case SearchResultPreviewType.tackle:
        return '태클';
      case SearchResultPreviewType.interception:
        return '가로채기';
      case SearchResultPreviewType.heading:
        return '헤더';
      case SearchResultPreviewType.slidingTackle:
        return '슬라이딩 태클';
      case SearchResultPreviewType.strength:
        return '몸싸움';
      case SearchResultPreviewType.stamina:
        return '스태미너';
      case SearchResultPreviewType.aggression:
        return '적극성';
      case SearchResultPreviewType.jumping:
        return '점프';
      case SearchResultPreviewType.composure:
        return '침착성';
      case SearchResultPreviewType.gkDiving:
        return 'GK 다이빙';
      case SearchResultPreviewType.gkHandling:
        return 'GK 핸들링';
      case SearchResultPreviewType.gkKick:
        return 'GK 킥';
      case SearchResultPreviewType.gkReflexes:
        return 'GK 반응속도';
      case SearchResultPreviewType.gkPositioning:
        return 'GK 위치선정';
      case SearchResultPreviewType.newTrait:
      case SearchResultPreviewType.pay:
      case SearchResultPreviewType.overall:
      case SearchResultPreviewType.height:
      case SearchResultPreviewType.weight:
      case SearchResultPreviewType.foot:
        return null;
    }
  }
}

const List<SearchResultPreviewType> kSearchResultPreviewTypes =
    SearchResultPreviewType.values;

/// 검색 결과 카드가 한 줄로 보여주는 신체 정보. 없는 값은 건너뛰고, 셋 다
/// 없으면 빈 문자열이라 줄 자체를 세우지 않는다.
String playerBodySummary({int? height, int? weight, String? bodyType}) {
  final trimmedBodyType = bodyType?.trim();
  return [
    if (height != null) '${height}cm',
    if (weight != null) '${weight}kg',
    if (trimmedBodyType != null && trimmedBodyType.isNotEmpty) trimmedBodyType,
  ].join(' · ');
}

/// 기본(자세히) 카드가 이미 줄로 보여주는 값들.
///
/// 같은 값을 미리보기 칸에도 두면 한 카드에 두 번 나온다. 간단히 모드에서만
/// 미리보기로 고를 수 있게 하고, 자세히로 돌아오면 [kPreviewTypeFallback] 로
/// 되돌린다.
///
/// 급여는 여기 들어가지 않는다. 자세히 카드도 배지를 직접 달지만, 미리보기
/// 칸으로 고르면 카드 쪽 배지를 접어 중복을 막는다. 그래서 자세히 모드에서도
/// 후보로 남는다.
const List<SearchResultPreviewType> kTileBodyPreviewTypes = [
  SearchResultPreviewType.height,
  SearchResultPreviewType.weight,
];

/// 자세히로 돌아왔을 때 카드가 이미 쥔 값을 대신할 미리보기.
const SearchResultPreviewType kPreviewTypeFallback =
    SearchResultPreviewType.overall;

/// 대신할 값을 고르는 순서. 두 칸이 같은 값으로 몰리면 같은 열이 두 번 서므로,
/// 다른 칸이 이미 쓰고 있는 값은 건너뛰고 다음 후보로 넘어간다.
const List<SearchResultPreviewType> kPreviewTypeFallbacks = [
  kPreviewTypeFallback,
  SearchResultPreviewType.foot,
  SearchResultPreviewType.newTrait,
];

/// 카드가 신체 정보를 직접 보여주는 모드에서 [type] 을 그대로 쓸 수 있는지.
///
/// [avoid] 는 같은 카드의 다른 미리보기 칸이 이미 확정한 값이다. 대신할 값을
/// 고를 때만 참고한다.
SearchResultPreviewType resolvePreviewType(
  SearchResultPreviewType type, {
  required bool compactTile,
  SearchResultPreviewType? avoid,
}) {
  if (compactTile) return type;
  if (!kTileBodyPreviewTypes.contains(type)) return type;

  for (final fallback in kPreviewTypeFallbacks) {
    if (fallback != avoid) return fallback;
  }
  return kPreviewTypeFallback;
}

const List<SearchResultPreviewType> kDefaultSearchResultPreviewTypes = [
  SearchResultPreviewType.newTrait,
  SearchResultPreviewType.foot,
];

String searchResultPreviewLabelSummary(
  Iterable<SearchResultPreviewType> previews,
) {
  return previews.map((preview) => preview.label).join(' · ');
}

// 현재 서버 응답에는 특성 세대/배경색 메타가 없으므로, 황금 배경 신규 특성을
// 이름 목록으로 중앙화한다. 나중에 서버가 플래그를 내려주면 이 파일만 교체한다.
const List<String> kNewTraitPreviewOrder = [
  '라인 브레이커',
  '트릭스터',
  '크로스 포쳐',
  '아크로바틱 피니셔',
  '스피드 스터',
  '타이탄',
  '2개의 심장',
  '레이저 슈터',
  '커맨더',
  '체이서',
  '파이터',
  '프레데터',
  '와일드 태클러',
  '블로커',
  'GK 데드아이',
  'GK 빠른 반응',
  'GK 공중볼 장악',
];

String _normalizedTraitName(String name) => name.replaceAll(RegExp(r'\s+'), '');

int _newTraitOrderIndex(PlayerTrait trait) {
  final normalized = _normalizedTraitName(trait.name);
  return kNewTraitPreviewOrder.indexWhere(
    (name) => _normalizedTraitName(name) == normalized,
  );
}

bool isNewTraitPreviewCandidate(PlayerTrait trait) {
  return _newTraitOrderIndex(trait) >= 0;
}

/// [traits] 중 신규 특성만 골라 [kNewTraitPreviewOrder] 순서로 돌려준다.
List<PlayerTrait> newTraitsInOrder(List<PlayerTrait> traits) {
  final newTraits = traits.where(isNewTraitPreviewCandidate).toList()
    ..sort((a, b) => _newTraitOrderIndex(a).compareTo(_newTraitOrderIndex(b)));
  return List<PlayerTrait>.unmodifiable(newTraits);
}

List<PlayerTrait> newTraitPreviewsForSearchResult(
  List<PlayerTrait> traits, {
  int limit = 1,
}) {
  if (limit <= 0) return const [];
  return newTraitsInOrder(traits).take(limit).toList(growable: false);
}
