/// 2단 레이아웃에서 우측 상세 패널이 보여줄 선수.
///
/// 강화 단계까지 함께 들고 있어야 목록에서 고른 상태 그대로 상세가 열린다.
class SelectedPlayer {
  const SelectedPlayer({required this.playerId, required this.enhancement});

  final int playerId;
  final int enhancement;

  @override
  bool operator ==(Object other) =>
      other is SelectedPlayer &&
      other.playerId == playerId &&
      other.enhancement == enhancement;

  @override
  int get hashCode => Object.hash(playerId, enhancement);
}
