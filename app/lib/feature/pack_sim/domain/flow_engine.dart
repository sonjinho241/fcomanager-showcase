// lib/feature/pack_sim/domain/flow_engine.dart
//
// 범용 회차(flow) 엔진. 순수 함수만. 규칙은 models/flow_rules.dart.
//
// - 판(board): SSS절구 판(domain/sss_board.dart)과 같은 게임을 config 로 일반화했다. 판 크기·등급
//   구성은 자유이고, '4의 힌트'는 hint_every 번째 참여 전마다 hint_grade 이상 칸 하나를 알려 주며,
//   'C의 힌트'는 no_adjacent 등급이 이어진 번호에 놓이지 않는 규칙이다. 판을 다 열면 새 판을 깔고
//   clear_bonus 를 준다. 1회 이상 열었으면 직접 새로 깔 수 있다.
// - 확률표 뽑기(draw): 참여권 1장으로 표를 한 번 연다. 재화 행은 지갑에, 하위 상자 행은 보관함에.
//   부스트(열쇠상점)는 상자 1개에 게이지 1칸, 다 찬 뒤 연 상자에 배율을 차례로 건다.
// - 등급 사다리(ladder): 포인트 보유량으로 등급이 정해지고 등급마다 결과표가 다르다.
// - 지갑: 참여권·재화를 key → 개수로 들고, 교환 한도가 있는 줄만 교환 횟수를 센다.
// - script 게임: 규칙은 웹(rules.js)이 쓰고 여기서는 게임 상태 JSON 과 열린 턴만 보관한다
//   (턴 검사는 domain/script_turn.dart).

import 'dart:math';

import '../models/flow_rules.dart';
import '../models/pack_sim_tree.dart';
import 'pack_opener.dart';

// ---- 지갑 -------------------------------------------------------------------

/// 회차 하나의 기기 저장값: 지갑·교환 횟수·판·부스트 게이지·script 게임 상태.
class FlowState {
  const FlowState({
    this.balances = const {},
    this.exchanged = const {},
    this.boards = const {},
    this.gauges = const {},
    this.scripts = const {},
  });

  /// 참여권·재화 key → 개수. 0 은 담지 않는다.
  final Map<String, int> balances;

  /// 교환 줄 이름 → 교환한 횟수(한도가 있는 줄만).
  final Map<String, int> exchanged;

  /// 판 게임 key → 판 상태.
  final Map<String, FlowBoardState> boards;

  /// 뽑기 게임 key → 부스트 게이지.
  final Map<String, FlowGauge> gauges;

  /// script 게임 key → 웹 규칙 상태·열린 턴.
  final Map<String, FlowScriptState> scripts;

  int of(String key) => balances[key] ?? 0;

  bool get isEmpty =>
      balances.isEmpty &&
      exchanged.isEmpty &&
      boards.isEmpty &&
      gauges.isEmpty &&
      scripts.isEmpty;

  /// [amounts] 를 더한다.
  FlowState add(Map<String, int> amounts) {
    if (amounts.isEmpty) return this;
    final next = {...balances};
    for (final e in amounts.entries) {
      final v = (next[e.key] ?? 0) + e.value;
      if (v > 0) {
        next[e.key] = v;
      } else {
        next.remove(e.key);
      }
    }
    return _copy(balances: next);
  }

  /// [key] 를 [n] 개 쓴다. 모자라면 null.
  FlowState? use(String key, int n) {
    if (n < 1 || of(key) < n) return null;
    return add({key: -n});
  }

  FlowState withBoard(String game, FlowBoardState board) =>
      _copy(boards: {...boards, game: board});

  FlowState withGauge(String game, FlowGauge gauge) =>
      _copy(gauges: {...gauges, game: gauge});

  FlowState withScript(String game, FlowScriptState script) =>
      _copy(scripts: {...scripts, game: script});

  FlowScriptState script(String game) =>
      scripts[game] ?? const FlowScriptState();

  /// [offer] 를 지금 몇 번 더 교환할 수 있는지(재화·한도 중 작은 쪽).
  int affordable(FlowOffer offer) {
    final byCost = of(offer.costKey) ~/ offer.cost;
    final limit = offer.limit;
    if (limit == null) return byCost;
    return min(byCost, max(0, limit - (exchanged[offer.label] ?? 0)));
  }

  /// [offer] 를 [n] 번 교환한다(재화를 빼고 give 를 더한다, 상자는 부르는 쪽이 받는다). 안 되면 null.
  FlowState? exchange(FlowOffer offer, [int n = 1]) {
    if (n < 1 || affordable(offer) < n) return null;
    var next = use(offer.costKey, offer.cost * n)!;
    next = next.add({for (final e in offer.give.entries) e.key: e.value * n});
    if (offer.limit != null) {
      next = next._copy(
        exchanged: {
          ...exchanged,
          offer.label: (exchanged[offer.label] ?? 0) + n,
        },
      );
    }
    return next;
  }

  /// 구매 횟수를 [exchanged] 에 함께 적는 열쇠(교환 줄 이름과 겹치지 않게 앞에 붙인다).
  static String packKey(FlowTicket ticket, FlowTicketPack pack) =>
      '참여권:${ticket.key}:${pack.label}';

  /// [pack] 을 몇 번 더 살 수 있는지. 한도가 없으면 null.
  int? packsLeft(FlowTicket ticket, FlowTicketPack pack) {
    final limit = pack.limit;
    if (limit == null) return null;
    return max(0, limit - (exchanged[packKey(ticket, pack)] ?? 0));
  }

  /// 참여권 상품 [pack] 을 [n] 번 산다(개봉권은 부르는 쪽이 n 장 뺀다). 한도를 넘으면 null.
  FlowState? buyPack(FlowTicket ticket, FlowTicketPack pack, [int n = 1]) {
    if (n < 1) return null;
    final left = packsLeft(ticket, pack);
    if (left != null && left < n) return null;
    var next = add(ticketGrant(ticket, pack.count * n));
    if (pack.limit != null) {
      final key = packKey(ticket, pack);
      next = next._copy(
        exchanged: {...exchanged, key: (exchanged[key] ?? 0) + n},
      );
    }
    return next;
  }

  FlowState _copy({
    Map<String, int>? balances,
    Map<String, int>? exchanged,
    Map<String, FlowBoardState>? boards,
    Map<String, FlowGauge>? gauges,
    Map<String, FlowScriptState>? scripts,
  }) => FlowState(
    balances: balances ?? this.balances,
    exchanged: exchanged ?? this.exchanged,
    boards: boards ?? this.boards,
    gauges: gauges ?? this.gauges,
    scripts: scripts ?? this.scripts,
  );
}

/// script 게임 하나의 저장값. [state] 는 웹 규칙이 정한 JSON(없으면 웹이 init 으로 만든다),
/// [turn] 은 끝나지 않은 턴, [turns] 는 지금까지 연 턴 수(턴 번호를 매긴다).
class FlowScriptState {
  const FlowScriptState({this.state, this.turn, this.turns = 0});

  final Object? state;
  final FlowTurn? turn;
  final int turns;
}

/// 열린 턴: 시작에 뺀 [cost], 웹이 보낸 [action], 지금까지 만든 난수 [rolls](JSON 값).
/// 난수는 만들 때마다 저장되어 같은 턴을 다시 돌리면 같은 값을 준다.
class FlowTurn {
  const FlowTurn({
    required this.id,
    this.action,
    this.cost = const {},
    this.rolls = const [],
  });

  final int id;
  final Object? action;
  final Map<String, int> cost;
  final List<Object?> rolls;
}

/// 참여권 [ticket] 을 개봉권 [opens] 장어치 산다: 참여권 opens × perOpen 장 + 장마다 구매 보너스.
Map<String, int> ticketPurchase(FlowTicket ticket, int opens) =>
    ticketGrant(ticket, opens * ticket.perOpen);

/// 참여권 [ticket] [count] 장 + 장마다 구매 보너스.
Map<String, int> ticketGrant(FlowTicket ticket, int count) {
  return {
    ticket.key: count,
    for (final e in ticket.bonus.entries) e.key: e.value * count,
  };
}

/// 참여할 때마다 굴리는 덤. 당첨된 것만.
List<FlowExtra> rollExtras(List<FlowExtra> extras, Random random) => [
  for (final x in extras)
    if (random.nextDouble() < x.chance) x,
];

// ---- 판 ---------------------------------------------------------------------

/// 판 배치: 자리 → 등급 번호. [seed] 로 늘 같은 배치. no_adjacent 등급은 이어진 번호에 두지 않는다.
List<int> flowLayout(FlowBoardGame game, int seed) {
  final random = Random(seed);
  final size = game.size;
  final layout = List<int>.filled(size, -1);
  final apart = game.noAdjacent;
  if (apart != null) {
    // k 개를 이웃 없이 고르기: size-k+1 자리에서 k 개를 고른 뒤 i 번째에 i 를 더한다.
    final k = min(game.cells[apart].count, (size + 1) ~/ 2);
    final slots = List.generate(size - k + 1, (i) => i)..shuffle(random);
    final picked = slots.take(k).toList()..sort();
    for (var i = 0; i < picked.length; i++) {
      layout[picked[i] + i] = apart;
    }
  }
  final placed = layout.where((g) => g == apart).length;
  final rest = <int>[
    for (var g = 0; g < game.cells.length; g++)
      if (g != apart)
        ...List.filled(game.cells[g].count, g)
      else
        ...List.filled(game.cells[g].count - placed, g),
  ]..shuffle(random);
  var r = 0;
  for (var i = 0; i < size; i++) {
    if (layout[i] < 0) layout[i] = rest[r++];
  }
  return layout;
}

/// 힌트가 있는 판인지(hint_grade 아래 등급이 있다).
bool flowHasHints(FlowBoardGame game) =>
    game.hintEvery != null && game.hintGrade! < game.cells.length - 1;

class FlowBoardState {
  const FlowBoardState({required this.seed, this.opened = const [], this.hint});

  final int seed;

  /// 연 자리(연 순서대로).
  final List<int> opened;

  /// 힌트로 알려 준 칸(hint_grade 이상). 없으면 null.
  final int? hint;

  List<int> layout(FlowBoardGame game) => flowLayout(game, seed);

  /// 자리마다 연 칸이면 그 등급 번호, 아직이면 null.
  List<int?> spots(FlowBoardGame game) {
    final layout = this.layout(game);
    final open = opened.toSet();
    return [
      for (var i = 0; i < layout.length; i++)
        open.contains(i) ? layout[i] : null,
    ];
  }

  bool get played => opened.isNotEmpty;

  int left(FlowBoardGame game) => game.size - opened.length;

  /// 등급별 남은 칸 수.
  List<int> remaining(FlowBoardGame game) {
    final layout = this.layout(game);
    final out = [for (final c in game.cells) c.count];
    for (final i in opened) {
      out[layout[i]]--;
    }
    return out;
  }

  /// 다음 힌트까지 남은 참여 수. 지금 힌트가 걸려 있으면 0. 힌트 없는 판은 null.
  int? untilHint(FlowBoardGame game) {
    if (!flowHasHints(game)) return null;
    if (hint != null) return 0;
    final every = game.hintEvery!;
    return every - 1 - opened.length % every;
  }

  /// 연 no_adjacent 칸과 이어진 안 연 번호(그 등급이 아닌 게 확실한 칸).
  Set<int> notApart(FlowBoardGame game) {
    final apart = game.noAdjacent;
    if (apart == null) return const {};
    final layout = this.layout(game);
    final open = opened.toSet();
    return {
      for (final i in opened)
        if (layout[i] == apart)
          for (final j in [i - 1, i + 1])
            if (j >= 0 && j < layout.length && !open.contains(j)) j,
    };
  }

  /// 운영자가 판 구성을 바꿔 저장값과 안 맞으면 처음 판.
  FlowBoardState fit(FlowBoardGame game, int firstSeed) {
    final size = game.size;
    final ok =
        opened.length < size &&
        opened.toSet().length == opened.length &&
        opened.every((i) => i >= 0 && i < size) &&
        (hint == null || (hint! >= 0 && hint! < size));
    return ok ? this : FlowBoardState(seed: firstSeed);
  }
}

/// 칸 하나를 연 결과. [cleared] 면 이 칸으로 판을 다 열어 새 판을 깔았다.
class FlowBoardDraw {
  const FlowBoardDraw({
    required this.grade,
    required this.spot,
    required this.cleared,
  });

  final int grade;
  final int spot;
  final bool cleared;
}

/// 안 연 칸 [spot] 을 연다. 마지막 칸이면 새 판을 깐다. 이미 연 칸이면 null.
({FlowBoardState state, FlowBoardDraw draw})? openFlowCell(
  FlowBoardState state,
  FlowBoardGame game,
  int spot,
  Random random,
) {
  final size = game.size;
  if (spot < 0 || spot >= size || state.opened.contains(spot)) return null;
  final layout = state.layout(game);
  final grade = layout[spot];
  final opened = [...state.opened, spot];
  if (opened.length == size) {
    return (
      state: FlowBoardState(seed: random.nextInt(1 << 31)),
      draw: FlowBoardDraw(grade: grade, spot: spot, cleared: true),
    );
  }
  int? hint;
  if (flowHasHints(game) &&
      opened.length % game.hintEvery! == game.hintEvery! - 1) {
    final open = opened.toSet();
    final candidates = [
      for (var i = 0; i < size; i++)
        if (!open.contains(i) && layout[i] <= game.hintGrade!) i,
    ];
    if (candidates.isNotEmpty) {
      hint = candidates[random.nextInt(candidates.length)];
    }
  }
  return (
    state: FlowBoardState(seed: state.seed, opened: opened, hint: hint),
    draw: FlowBoardDraw(grade: grade, spot: spot, cleared: false),
  );
}

/// 연속 참여에서 열 칸: 힌트 칸이 있으면 그 칸, 아니면 안 연 칸 중 아무거나.
int autoSpot(FlowBoardState state, FlowBoardGame game, Random random) {
  final hint = state.hint;
  if (hint != null && !state.opened.contains(hint)) return hint;
  final open = state.opened.toSet();
  final closed = [
    for (var i = 0; i < game.size; i++)
      if (!open.contains(i)) i,
  ];
  return closed[random.nextInt(closed.length)];
}

// ---- 확률표 뽑기 --------------------------------------------------------------

class FlowGauge {
  const FlowGauge({this.filled = 0, this.next = 0});

  /// 찬 칸 수.
  final int filled;

  /// 다음에 걸 배율 차례.
  final int next;
}

class FlowDrawResult {
  const FlowDrawResult({
    required this.currencies,
    required this.boxes,
    required this.gauge,
    this.multiplier = 1,
    this.tile,
    this.others = const [],
  });

  /// 받은 재화(부스트 반영).
  final Map<String, int> currencies;

  /// 받은 하위 상자 sn(개수만큼).
  final List<int> boxes;
  final FlowGauge? gauge;
  final int multiplier;

  /// 표 미공개(ring 가정)일 때 뽑힌 칸.
  final int? tile;

  /// 재화·상자가 아닌 행(이름).
  final List<String> others;
}

/// 표 [table] 행 하나가 받는 재화 key. 아니면 null.
String? currencyKeyOf(SimRow row, List<FlowCurrency> currencies) {
  if (row.kind != SimRowKind.item) return null;
  final label = row.label ?? '';
  for (final c in currencies) {
    if (c.match != null && label.contains(c.match!)) return c.key;
  }
  return null;
}

/// 확률표 [sn] 을 한 번 연 결과를 재화·상자·그 밖의 행으로 나눈다.
({Map<String, int> currencies, List<int> boxes, List<String> others}) drawTable(
  int sn,
  List<FlowCurrency> currencies,
  PackOpener opener,
) {
  final got = <String, int>{};
  final boxes = <int>[];
  final others = <String>[];
  for (final row in opener.drawRows(sn)) {
    final key = currencyKeyOf(row, currencies);
    if (key != null) {
      got[key] = (got[key] ?? 0) + row.quantity;
    } else if (row.kind == SimRowKind.subPack && row.sub != null) {
      boxes.addAll(List.filled(row.quantity, row.sub!));
    } else {
      others.add(row.label ?? opener.tree.tables[sn]?.title ?? '아이템');
    }
  }
  return (currencies: got, boxes: boxes, others: others);
}

/// 참여권 1장으로 한 번 뽑는다. [gauge] 는 지금 부스트 게이지(없으면 0부터).
FlowDrawResult drawFlow(
  FlowDrawGame game,
  List<FlowCurrency> currencies,
  PackOpener? opener,
  FlowGauge? gauge,
  Random random,
) {
  final got = <String, int>{};
  final boxes = <int>[];
  final others = <String>[];
  int? tile;
  if (game.sn case final sn? when opener != null) {
    final table = drawTable(sn, currencies, opener);
    got.addAll(table.currencies);
    boxes.addAll(table.boxes);
    others.addAll(table.others);
  } else if (game.ring.isNotEmpty && game.currency != null) {
    tile = random.nextInt(game.ring.length);
    got[game.currency!] = game.ring[tile];
  }
  final boost = game.boost;
  final currency = game.currency;
  if (boost == null || currency == null) {
    return FlowDrawResult(
      currencies: got,
      boxes: boxes,
      gauge: null,
      tile: tile,
      others: others,
    );
  }
  final now = gauge ?? const FlowGauge();
  if (now.filled < boost.gaugeSize) {
    return FlowDrawResult(
      currencies: got,
      boxes: boxes,
      gauge: FlowGauge(filled: now.filled + 1, next: now.next),
      tile: tile,
      others: others,
    );
  }
  final base = got[currency] ?? 0;
  final multiplier = boost.cycle[now.next % boost.cycle.length];
  final rare = boost.rareAmounts.contains(base);
  return FlowDrawResult(
    currencies: {...got, if (base > 0) currency: base * multiplier},
    boxes: boxes,
    gauge: FlowGauge(
      filled: rare ? boost.resetAfterRare : boost.resetAfterNormal,
      next: (now.next + 1) % boost.cycle.length,
    ),
    multiplier: multiplier,
    tile: tile,
    others: others,
  );
}

// ---- 등급 사다리 --------------------------------------------------------------

/// 포인트 [points] 의 등급 번호(가장 높은, min_points 이하인 등급).
int tierIndex(FlowLadderGame game, int points) {
  var out = 0;
  for (var i = 0; i < game.tiers.length; i++) {
    if (points >= game.tiers[i].minPoints) out = i;
  }
  return out;
}

/// 등급 [tier] 결과표에서 가중치로 하나를 뽑는다.
FlowOutcome pickOutcome(FlowTier tier, Random random) {
  final total = tier.outcomes.fold<double>(0, (sum, o) => sum + o.weight);
  var x = random.nextDouble() * total;
  for (final o in tier.outcomes) {
    x -= o.weight;
    if (x < 0) return o;
  }
  return tier.outcomes.last;
}

/// 결과표 각 줄의 확률(가중치 합으로 나눈 값).
List<double> outcomeOdds(FlowTier tier) {
  final total = tier.outcomes.fold<double>(0, (sum, o) => sum + o.weight);
  return [for (final o in tier.outcomes) o.weight / total];
}

// ---- 판 화면 묶음 ------------------------------------------------------------

/// 칸 등급의 묶음 이름: 'S 상자'·'S BP' → 'S'. 남은 보상 줄과 등급색은 묶음으로 센다.
String gradeGroup(String grade) => grade.trim().split(' ').first;

/// 판의 등급 묶음 하나: 이름, 묶음에 든 칸 번호들(위 등급부터).
class FlowGradeGroup {
  const FlowGradeGroup({required this.name, required this.cells});

  final String name;
  final List<int> cells;
}

/// [game] 칸을 등급 묶음으로 모은다(처음 나온 순서).
List<FlowGradeGroup> gradeGroups(FlowBoardGame game) {
  final order = <String>[];
  final cells = <String, List<int>>{};
  for (var i = 0; i < game.cells.length; i++) {
    final name = gradeGroup(game.cells[i].grade);
    if (!cells.containsKey(name)) order.add(name);
    (cells[name] ??= []).add(i);
  }
  return [for (final n in order) FlowGradeGroup(name: n, cells: cells[n]!)];
}

/// 'N번 참여할 때마다 보상'(넥슨 럭키 7). config 에 따로 적지 않고 부품 조합에서 알아본다:
/// 판 참여권을 살 때 장마다 1개씩 받는 재화(확률표에서 받지 않고 칸 코인도 아님)를
/// 교환소에서 같은 개수 [every] 로 상자와 바꾸면 그 재화가 참여 스탬프다(2026-11-06 붕어빵 속 SSS).
class FlowLucky {
  const FlowLucky({
    required this.key,
    required this.every,
    required this.offers,
    this.grade,
  });

  /// 스탬프 재화 key.
  final String key;
  final int every;

  /// 스탬프 [every] 개로 받는 상자들(하나를 고른다).
  final List<FlowOffer> offers;

  /// 그 상자가 든 칸의 등급 묶음('S'). 칸에 없는 상자면 null.
  final String? grade;
}

FlowLucky? luckyOf(FlowRules rules, FlowBoardGame game) {
  final ticket = rules.ticket(game.ticket);
  if (ticket == null) return null;
  for (final c in rules.currencies) {
    if (c.match != null || ticket.bonus[c.key] != 1) continue;
    if (game.cells.any((cell) => cell.coinKey == c.key)) continue;
    final offers = [
      for (final o in rules.exchange)
        if (o.costKey == c.key) o,
    ];
    if (offers.isEmpty || offers.any((o) => o.sn == null)) continue;
    final every = offers.first.cost;
    if (every < 2 || every > 12 || offers.any((o) => o.cost != every)) {
      continue;
    }
    final grades = {
      for (final o in offers)
        for (final cell in game.cells)
          if (cell.choiceSns.contains(o.sn)) gradeGroup(cell.grade),
    };
    return FlowLucky(
      key: c.key,
      every: every,
      offers: offers,
      grade: grades.length == 1 ? grades.single : null,
    );
  }
  return null;
}
