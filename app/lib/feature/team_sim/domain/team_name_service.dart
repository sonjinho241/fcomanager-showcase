/// 이미 붙어 있는 `" (n)"` 꼬리표. 이름을 다시 매길 때 기준 이름을 뽑는 데 쓴다.
final RegExp _numberedSuffix = RegExp(r'^(.*?)\s*\((\d+)\)$');

/// [desired] 가 [existingNames] 와 겹치면 뒤에 `" (1)"`, `" (2)"` 를 붙여
/// 목록 안에서 유일한 팀 이름을 만든다.
///
/// 같은 이름의 팀이 여러 개면 목록에서 구분이 안 되므로, 저장 직전에 항상
/// 이 함수를 통과시킨다. 이미 `" (n)"` 이 붙은 이름을 다시 넣으면 꼬리표를
/// 겹쳐 달지 않고(`팀 (1) (1)`) 기준 이름의 다음 번호를 찾는다.
///
/// 비교는 앞뒤 공백만 무시한 정확 일치다. 수정 중인 팀 자신은 [existingNames]
/// 에서 빼고 넘겨야 이름을 바꾸지 않아도 번호가 늘지 않는다.
String uniqueTeamName(String desired, Iterable<String> existingNames) {
  final trimmed = desired.trim();
  final taken = {for (final name in existingNames) name.trim()};
  if (!taken.contains(trimmed)) return trimmed;

  final match = _numberedSuffix.firstMatch(trimmed);
  final base = match?.group(1)?.trim() ?? trimmed;
  final effectiveBase = base.isEmpty ? trimmed : base;

  for (var suffix = 1; ; suffix++) {
    final candidate = '$effectiveBase ($suffix)';
    if (!taken.contains(candidate)) return candidate;
  }
}
