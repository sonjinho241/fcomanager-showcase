/// Maximum salary allowed for the starting lineup.
const int kSalaryCap = 315;

/// 선발(피치)에 배치할 수 있는 최대 선수 수.
const int kStarterCapacity = 11;

/// 팀 시뮬은 모든 선수의 적응도를 최대(5)로 가정해 오버롤을 계산한다.
/// (적응도 5 = 전 능력치 +4)
const int kSimAdaptation = 5;

/// 강화단계의 최댓값. 강화는 1~13 단계다.
const int kMaxEnhancement = 13;

/// 교체(벤치)에 둘 수 있는 최대 선수 수.
const int kBenchCapacity = 7;

/// 후보에 둘 수 있는 최대 선수 수.
const int kReserveCapacity = 20;

/// 만들 수 있는 팀의 최대 개수.
///
/// 저장 용량 때문이 아니라 목록 화면과 계정 동기화가 감당할 수 있는 선이다.
/// 서버(`squads/policy.py` 의 `MAX_SQUADS_PER_USER`)와 같은 값이어야 한다.
///
/// 상한은 **새로 만들 때만** 적용한다. 상한이 생기기 전에 이미 더 많이 만들어 둔
/// 기기에서 팀을 지우지는 않는다.
const int kMaxTeams = 20;

/// 신규 특성을 추가로 넣을 수 있는 강화단계.
///
/// 게임 규칙상 8강부터 특성이 하나 더 붙는다. 이 앱은 그 한 칸만 다루고,
/// 5강·11강에서 생기는 특성은 사용자에게 맡긴다.
const int kAddedTraitEnhancement = 8;
