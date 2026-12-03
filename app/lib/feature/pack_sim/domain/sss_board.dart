// lib/feature/pack_sim/domain/sss_board.dart
//
// SSS절구(빠칭코 SSS) 판 규칙. 순수 함수만.
//
// 게임 화면 그대로(2026-10 토끼 가족의 SSS 절구 실측):
// - 판은 번호 칸 [SssBoard.boardSize] 개이고, 판을 깔 때 칸마다 등급이 정해져 가려진다(배치는
//   [BoardState.seed] 로 고정). 참여권 1장으로 사용자가 고른 칸 하나를 연다(추첨 버튼이 아니다).
// - C의 힌트: C 칸은 이어진 번호에 놓이지 않는다(1과 49는 이어진 것으로 보지 않는다). 그래서 연 C 칸의
//   양옆 번호는 B 이상이다.
// - 4의 힌트: 4·8·…·48번째 참여 전에 A 이상 칸 하나를 알려 준다(A 아래 등급이 있는 판만).
// - 칸을 전부 열면 판을 새로 깐다. 스페셜판은 이때 스페셜권 1장을 준다(화면이 처리).
//   1회 이상 열었으면 언제든 직접 새로 깔 수 있다.
// - 당첨 칸의 보상 상자가 여럿이면 하나를 고른다. 스페셜판 칸은 상자 대신 코인을 받을 수 있다.

import 'dart:math';

import '../models/sim_event.dart';

/// 칸 하나의 보상 선택: 상자 [sn] 또는 코인 [coin] 개. 둘 중 하나만 있다.
class BoardPick {
  const BoardPick.box(int this.sn) : coin = null;
  const BoardPick.coin(int this.coin) : sn = null;

  final int? sn;
  final int? coin;

  @override
  bool operator ==(Object other) =>
      other is BoardPick && other.sn == sn && other.coin == coin;

  @override
  int get hashCode => Object.hash(sn, coin);
}

/// 칸 [cell] 에서 고를 수 있는 보상. 상자들(표 순서) 다음에 코인.
List<BoardPick> picksOf(BoardCell cell) => [
  for (final sn in cell.choiceSns) BoardPick.box(sn),
  if (cell.coin case final coin?) BoardPick.coin(coin),
];

/// 고를 것이 있는 칸인지(상자가 여럿이거나 코인을 받을 수 있다).
bool needsChoice(BoardCell cell) => picksOf(cell).length > 1;

/// 등급 라벨의 첫 낱말("S 상자" → "S").
String _tier(String grade) => grade.split(' ').first;

/// A 이상 등급인지(4의 힌트가 가리키는 칸).
bool isAOrAbove(String grade) =>
    const {'SSS', 'SS', 'S', 'A'}.contains(_tier(grade));

bool _isC(String grade) => _tier(grade) == 'C';

/// 4의 힌트가 있는 판인지(A 아래 등급이 있다).
bool hasHints(SssBoard board) => board.cells.any((c) => !isAOrAbove(c.grade));

/// 판 배치: 자리 → 등급 번호. [seed] 로 늘 같은 배치를 낸다. C 칸은 이어진 번호에 두지 않는다.
List<int> boardLayout(SssBoard board, int seed) {
  final random = Random(seed);
  final size = board.boardSize;
  final layout = List<int>.filled(size, -1);
  final c = board.cells.indexWhere((cell) => _isC(cell.grade));
  if (c >= 0) {
    // k 개를 이웃 없이 고르기: size-k+1 자리에서 k 개를 고른 뒤 i 번째에 i 를 더한다.
    final k = board.cells[c].count;
    final slots = List.generate(size - k + 1, (i) => i)..shuffle(random);
    final picked = slots.take(k).toList()..sort();
    for (var i = 0; i < picked.length; i++) {
      layout[picked[i] + i] = c;
    }
  }
  final rest = <int>[
    for (var g = 0; g < board.cells.length; g++)
      if (g != c) ...List.filled(board.cells[g].count, g),
  ]..shuffle(random);
  var r = 0;
  for (var i = 0; i < size; i++) {
    if (layout[i] < 0) layout[i] = rest[r++];
  }
  return layout;
}

/// 판 하나의 지금 상태: 배치 시드, 연 칸(연 순서), 지금 걸린 4의 힌트 칸.
class BoardState {
  const BoardState({required this.seed, this.opened = const [], this.hint});

  /// 판을 깔 때의 배치 시드. 처음 판은 회차·판에서 정해진 값이라 저장 전에도 같은 배치다.
  final int seed;

  /// 연 자리(연 순서대로).
  final List<int> opened;

  /// 4의 힌트로 알려 준 A 이상 칸. 없으면 null.
  final int? hint;

  /// 칸마다 등급(가려진 것 포함).
  List<int> layout(SssBoard board) => boardLayout(board, seed);

  /// 자리마다 연 칸이면 그 등급 번호, 아직이면 null.
  List<int?> spots(SssBoard board) {
    final layout = this.layout(board);
    final open = opened.toSet();
    return [
      for (var i = 0; i < layout.length; i++)
        open.contains(i) ? layout[i] : null,
    ];
  }

  /// 한 칸이라도 열었다(직접 새로 깔 수 있다).
  bool get played => opened.isNotEmpty;

  /// 아직 안 연 칸 수.
  int left(SssBoard board) => board.boardSize - opened.length;

  /// 등급별 남은 칸 수.
  List<int> remaining(SssBoard board) {
    final layout = this.layout(board);
    final out = [for (final c in board.cells) c.count];
    for (final i in opened) {
      out[layout[i]]--;
    }
    return out;
  }

  /// 다음 4의 힌트까지 남은 참여 수. 지금 힌트가 걸려 있으면 0.
  int untilHint() => hint != null ? 0 : 3 - opened.length % 4;

  /// C의 힌트: 연 C 칸과 이어진 안 연 번호(B 이상이 확실한 칸).
  Set<int> bOrAbove(SssBoard board) {
    final layout = this.layout(board);
    final open = opened.toSet();
    return {
      for (final i in opened)
        if (_isC(board.cells[layout[i]].grade))
          for (final j in [i - 1, i + 1])
            if (j >= 0 && j < layout.length && !open.contains(j)) j,
    };
  }

  /// 운영자가 판 구성을 바꿔 저장값과 안 맞으면 처음 판.
  BoardState fit(SssBoard board, int firstSeed) {
    final ok =
        opened.length < board.boardSize &&
        opened.toSet().length == opened.length &&
        opened.every((i) => i >= 0 && i < board.boardSize) &&
        (hint == null || (hint! >= 0 && hint! < board.boardSize));
    return ok ? this : BoardState(seed: firstSeed);
  }
}

/// 칸 하나를 연 결과. [cleared] 면 이 칸으로 판을 다 열어 새 판을 깔았다.
class BoardDraw {
  const BoardDraw({
    required this.grade,
    required this.spot,
    required this.cleared,
  });

  final int grade;
  final int spot;
  final bool cleared;
}

/// 사용자가 고른 안 연 칸 [spot] 을 연다. 마지막 칸이면 새 판을 깐다. 이미 연 칸이면 null.
/// 다음 참여가 4의 배수번째면 A 이상 칸 하나를 힌트로 건다.
({BoardState state, BoardDraw draw})? openAt(
  BoardState state,
  SssBoard board,
  int spot,
  Random random,
) {
  if (spot < 0 || spot >= board.boardSize || state.opened.contains(spot)) {
    return null;
  }
  final layout = state.layout(board);
  final grade = layout[spot];
  final opened = [...state.opened, spot];
  if (opened.length == board.boardSize) {
    return (
      state: BoardState(seed: random.nextInt(1 << 31)),
      draw: BoardDraw(grade: grade, spot: spot, cleared: true),
    );
  }
  int? hint;
  if (hasHints(board) && opened.length % 4 == 3) {
    final open = opened.toSet();
    final candidates = [
      for (var i = 0; i < layout.length; i++)
        if (!open.contains(i) && isAOrAbove(board.cells[layout[i]].grade)) i,
    ];
    if (candidates.isNotEmpty) {
      hint = candidates[random.nextInt(candidates.length)];
    }
  }
  return (
    state: BoardState(seed: state.seed, opened: opened, hint: hint),
    draw: BoardDraw(grade: grade, spot: spot, cleared: false),
  );
}

/// 보상 선택 빠른 설정(게임 화면과 같다): 칸마다 묻기 / 전부 아이템 / 전부 코인.
enum RewardMode { ask, item, coin }

/// [mode] 로 정해지는 보상. 칸마다 물어야 하면 null.
BoardPick? quickPick(BoardCell cell, RewardMode mode) {
  if (!needsChoice(cell)) return picksOf(cell).first;
  return switch (mode) {
    RewardMode.ask => null,
    RewardMode.item => BoardPick.box(cell.choiceSns.first),
    RewardMode.coin => switch (cell.coin) {
      final coin? => BoardPick.coin(coin),
      null => null,
    },
  };
}

/// 판 열 수: 정사각형에 가깝게, 4~8열.
int boardColumns(int size) => sqrt(size).ceil().clamp(4, 8);
