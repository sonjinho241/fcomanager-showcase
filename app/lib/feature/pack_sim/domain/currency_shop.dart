// lib/feature/pack_sim/domain/currency_shop.dart
//
// 이벤트 회차 공통: 회차 지갑(참여권·재화)과 교환소 규칙. 크리스탈 상점이 처음 쓰고
// SSS절구(빠칭코 SSS)·열쇠상점도 같은 지갑·교환소를 쓴다(10/19 계획).
//
// - 참여권은 [kTicketsPerOpen] 장 묶음으로만 판다. 개봉권 1장 = 참여권 10장(10/20 확정).
// - 안 쓴 참여권과 재화는 기기에 남는다(10/20 확정).
// - 교환 횟수는 세지 않는다. 재화만 있으면 몇 번이든 교환한다(10/20 확정).
// - 교환소에서 받은 상자는 개봉권을 쓰지 않는다. 개봉권은 상점에서 살 때만 쓴다.

import 'dart:math';

import '../models/pack_sim_tree.dart';
import '../models/sim_event.dart';

/// 개봉권 1장으로 사는 참여권 묶음 크기.
const int kTicketsPerOpen = 10;

class EventWallet {
  const EventWallet({
    this.tickets = 0,
    this.currency = 0,
    this.normalTickets = 0,
  });

  /// 아직 안 쓴 참여권(SSS절구는 스페셜권).
  final int tickets;

  /// 재화(크리스탈·프리미엄 코인 등).
  final int currency;

  /// SSS절구 일반권. 다른 회차는 0.
  final int normalTickets;

  /// 참여권 종류별 보유 수. [normal] 이면 일반권.
  int ticketsOf({bool normal = false}) => normal ? normalTickets : tickets;

  EventWallet addTickets(int n, {bool normal = false}) => normal
      ? _copy(normalTickets: normalTickets + n)
      : _copy(tickets: tickets + n);

  /// 참여권 [n] 장을 쓴다. 모자라면 null.
  EventWallet? useTickets(int n, {bool normal = false}) {
    final have = ticketsOf(normal: normal);
    if (n < 1 || n > have) return null;
    return normal ? _copy(normalTickets: have - n) : _copy(tickets: have - n);
  }

  EventWallet addCurrency(int n) => _copy(currency: currency + n);

  /// 지금 가진 재화로 몇 번 교환할 수 있는지.
  int affordable(ExchangeOffer offer) => currency ~/ offer.cost;

  /// [offer] 를 [n] 번 교환한다. 재화가 모자라면 null.
  EventWallet? exchange(ExchangeOffer offer, [int n = 1]) {
    if (n < 1 || affordable(offer) < n) return null;
    return _copy(currency: currency - offer.cost * n);
  }

  EventWallet _copy({int? tickets, int? currency, int? normalTickets}) =>
      EventWallet(
        tickets: tickets ?? this.tickets,
        currency: currency ?? this.currency,
        normalTickets: normalTickets ?? this.normalTickets,
      );
}

/// 확률표 행 중 회차 재화 행인지.
bool isCurrencyRow(SimRow row, EventCurrency currency) =>
    row.kind == SimRowKind.item && (row.label ?? '').contains(currency.match);

/// 뽑힌 행들에서 받은 재화 양.
int currencyOf(Iterable<SimRow> rows, EventCurrency currency) => rows
    .where((r) => isCurrencyRow(r, currency))
    .fold(0, (sum, r) => sum + r.quantity);

/// 표에 있는 재화 양들(작은 것부터, 중복 없이).
List<int> currencyAmounts(SimTable? table, EventCurrency currency) {
  final out = <int>{
    for (final r in table?.rows ?? const <SimRow>[])
      if (isCurrencyRow(r, currency)) r.quantity,
  }.toList()..sort();
  return out;
}

/// 판 둘레 칸 수(운영자가 칸 순서를 안 넣었을 때).
const int kDefaultRingLength = 14;

/// 둘레 칸의 배수. 운영자가 넣은 순서를 쓰고, 없으면 표의 재화 양을 돌려 가며 채운다.
List<int> ringTiles(List<int> configured, List<int> amounts) {
  if (configured.isNotEmpty) return configured;
  if (amounts.isEmpty) return const [];
  return [
    for (var i = 0; i < kDefaultRingLength; i++) amounts[i % amounts.length],
  ];
}

/// 판 칸마다 같은 확률로 하나를 고른다(칸 번호). 넥슨이 판 확률을 공개하지 않을 때의
/// 가정이고, 화면은 가정이라고 적는다(10/19 결정).
int drawEqualTile(List<int> ring, Random random) => random.nextInt(ring.length);

/// 뽑힌 양 [amount] 가 적힌 칸 중 하나. 판에 그 배수가 없으면 null(가운데 숫자로만 보여 준다).
int? landingTile(List<int> ring, int amount, Random random) {
  final hits = [
    for (var i = 0; i < ring.length; i++)
      if (ring[i] == amount) i,
  ];
  return hits.isEmpty ? null : hits[random.nextInt(hits.length)];
}

/// 둘레 칸 배치: [cols] 열짜리 사각형 테두리를 왼쪽 위에서 시계 방향으로 돈다.
/// 가운데(보유 개수)가 생기도록 줄은 3 이상이다.
class RingLayout {
  const RingLayout({
    required this.cols,
    required this.rows,
    required this.cells,
  });

  final int cols;
  final int rows;

  /// 칸 i 의 (줄, 열).
  final List<(int, int)> cells;

  factory RingLayout.of(int count, {int cols = 5}) {
    final rows = max(3, ((count - 2 * cols) / 2).ceil() + 2);
    final path = <(int, int)>[
      for (var c = 0; c < cols; c++) (0, c),
      for (var r = 1; r < rows - 1; r++) (r, cols - 1),
      for (var c = cols - 1; c >= 0; c--) (rows - 1, c),
      for (var r = rows - 2; r >= 1; r--) (r, 0),
    ];
    return RingLayout(cols: cols, rows: rows, cells: path.take(count).toList());
  }
}

/// 불빛이 [from] 칸에서 [to] 칸까지 [loops] 바퀴를 더 돌며 지나가는 칸 수.
int spinSteps(int from, int to, int count, {int loops = 2}) {
  if (count < 1) return 0;
  return loops * count + (to - from) % count;
}
