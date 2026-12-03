class SearchResultSortOption {
  final String key;
  final String label;

  const SearchResultSortOption({required this.key, required this.label});
}

enum SearchResultSortOrder {
  descending('desc', '높은순'),
  ascending('asc', '낮은순');

  final String queryValue;
  final String label;

  const SearchResultSortOrder(this.queryValue, this.label);
}

const SearchResultSortOption kDefaultSearchResultSortOption =
    SearchResultSortOption(key: 'overall', label: '오버롤');

const List<SearchResultSortOption> kPrimarySearchResultSortOptions = [
  kDefaultSearchResultSortOption,
  SearchResultSortOption(key: 'price', label: '시세(BP)'),
  SearchResultSortOption(key: 'height', label: '키'),
  SearchResultSortOption(key: 'weight', label: '몸무게'),
  SearchResultSortOption(key: 'pay', label: '급여'),
];

const List<SearchResultSortOption> kAttributeSearchResultSortOptions = [
  SearchResultSortOption(key: 'pace', label: '속력'),
  SearchResultSortOption(key: 'acceleration', label: '가속력'),
  SearchResultSortOption(key: 'finishing', label: '골 결정력'),
  SearchResultSortOption(key: 'shot_power', label: '슛 파워'),
  SearchResultSortOption(key: 'long_shot', label: '중거리 슛'),
  SearchResultSortOption(key: 'positioning', label: '위치 선정'),
  SearchResultSortOption(key: 'volley', label: '발리슛'),
  SearchResultSortOption(key: 'penalty_kick', label: '페널티 킥'),
  SearchResultSortOption(key: 'short_pass', label: '짧은 패스'),
  SearchResultSortOption(key: 'vision', label: '시야'),
  SearchResultSortOption(key: 'crossing', label: '크로스'),
  SearchResultSortOption(key: 'long_pass', label: '긴 패스'),
  SearchResultSortOption(key: 'free_kick', label: '프리킥'),
  SearchResultSortOption(key: 'curve', label: '커브'),
  SearchResultSortOption(key: 'dribble', label: '드리블'),
  SearchResultSortOption(key: 'ball_control', label: '볼 컨트롤'),
  SearchResultSortOption(key: 'agility', label: '민첩성'),
  SearchResultSortOption(key: 'balance', label: '밸런스'),
  SearchResultSortOption(key: 'reactions', label: '반응 속도'),
  SearchResultSortOption(key: 'marking', label: '대인 수비'),
  SearchResultSortOption(key: 'tackle', label: '태클'),
  SearchResultSortOption(key: 'interception', label: '가로채기'),
  SearchResultSortOption(key: 'heading', label: '헤더'),
  SearchResultSortOption(key: 'sliding_tackle', label: '슬라이딩 태클'),
  SearchResultSortOption(key: 'strength', label: '몸싸움'),
  SearchResultSortOption(key: 'stamina', label: '스태미너'),
  SearchResultSortOption(key: 'aggression', label: '적극성'),
  SearchResultSortOption(key: 'jumping', label: '점프'),
  SearchResultSortOption(key: 'composure', label: '침착성'),
  SearchResultSortOption(key: 'gk_diving', label: 'GK 다이빙'),
  SearchResultSortOption(key: 'gk_handling', label: 'GK 핸들링'),
  SearchResultSortOption(key: 'gk_kick', label: 'GK 킥'),
  SearchResultSortOption(key: 'gk_reflexes', label: 'GK 반응속도'),
  SearchResultSortOption(key: 'gk_positioning', label: 'GK 위치선정'),
];

const List<SearchResultSortOption> kAllSearchResultSortOptions = [
  ...kPrimarySearchResultSortOptions,
  ...kAttributeSearchResultSortOptions,
];

SearchResultSortOption searchResultSortOptionByKey(String key) {
  return kAllSearchResultSortOptions.firstWhere(
    (option) => option.key == key,
    orElse: () => kDefaultSearchResultSortOption,
  );
}
