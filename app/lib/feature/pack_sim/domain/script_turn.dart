// lib/feature/pack_sim/domain/script_turn.dart
//
// script 게임 턴(2026-10-26, docs/web-skin-script-plan.md). 순수 Dart.
//
// 규칙은 웹 스킨의 rules.js 가 쓰고, 앱은 규칙을 모르는 채로 아래만 지킨다.
// - 시작(turn_begin): 비용을 빼고 턴을 연다. 열린 턴이 있으면 turn_open — 웹은 그 턴을 같은 action 으로
//   다시 돌려 끝내야 한다(다시 굴리기 불가).
// - 난수(turn_roll): 순번 [index] 의 난수를 만들어 턴에 기록한다. 이미 있는 순번이면 기록값을 준다.
//   난수는 Dart 의 Random 에서만 나온다. 확률표(table)는 drawTable 로 연다.
// - 끝(turn_commit): 추가 비용·지급·상자·고를 보상·새 상태를 config 범위(grant_max·box_max·sns)로
//   검사한 뒤 한 번에 적는다. 그 턴에 확률표에서 나온 재화·상자는 상한에 더해 준다.
// - 취소(turn_abort): 난수를 쓰기 전에만 비용을 되돌린다.

import 'dart:convert';
import 'dart:math';

import '../models/flow_rules.dart';
import 'flow_engine.dart';

/// 웹이 보내는 action·상태의 크기 상한(UTF-8 바이트).
const int kScriptActionMaxBytes = 1024;
const int kScriptStateMaxBytes = 16 * 1024;

/// 고를 보상 하나의 상자 후보 상한(보상 고르기 시트와 같다).
const int kScriptPickMaxSns = 8;

/// 턴 오류 코드(웹 reply 의 error 와 같다).
abstract final class ScriptError {
  static const turnOpen = 'turn_open';
  static const noTurn = 'no_turn';
  static const noTicket = 'no_ticket';
  static const tooManyRolls = 'too_many_rolls';
  static const badSpec = 'bad_spec';
  static const badCommit = 'bad_commit';
  static const rolled = 'rolled';
  static const notAffordable = 'not_affordable';
  static const badRequest = 'bad_request';
}

int jsonBytes(Object? value) => utf8.encode(jsonEncode(value)).length;

/// 단계 결과: 바뀐 지갑 [state](안 바뀌었으면 null), 오류 [error], 웹에 돌려줄 값 [value].
class ScriptStep<T> {
  const ScriptStep.ok(this.state, this.value) : error = null, reason = null;
  const ScriptStep.fail(this.error, {this.value, this.reason}) : state = null;

  final FlowState? state;
  final String? error;

  /// 거부 사유(개발 로그용, 웹 reply 의 reason).
  final String? reason;
  final T? value;

  bool get ok => error == null;
}

// ---- 난수 spec ----------------------------------------------------------------

sealed class ScriptSpec {
  const ScriptSpec();
}

/// 0..[n]-1 균등.
class ScriptInt extends ScriptSpec {
  const ScriptInt(this.n);
  final int n;
}

/// 가중치 인덱스.
class ScriptWeights extends ScriptSpec {
  const ScriptWeights(this.weights);
  final List<double> weights;
}

/// 0..[n]-1 순열.
class ScriptShuffle extends ScriptSpec {
  const ScriptShuffle(this.n);
  final int n;
}

/// 공식 확률표 한 번.
class ScriptTable extends ScriptSpec {
  const ScriptTable(this.sn);
  final int sn;
}

int? _int(Object? v) =>
    v is int ? v : (v is double && v == v.roundToDouble() ? v.toInt() : null);

/// spec JSON 하나를 해석한다. 모양·범위가 틀리면 null.
ScriptSpec? parseScriptSpec(Object? json, FlowScriptGame game) {
  if (json is! Map || json.length != 1) return null;
  final MapEntry(:key, :value) = json.entries.single;
  switch (key) {
    case 'int':
      final n = _int(value);
      return n != null && n >= 2 && n <= 10000 ? ScriptInt(n) : null;
    case 'weights':
      if (value is! List || value.length < 2 || value.length > 64) return null;
      final weights = <double>[];
      for (final w in value) {
        if (w is! num || !w.isFinite || w <= 0) return null;
        weights.add(w.toDouble());
      }
      return ScriptWeights(weights);
    case 'shuffle':
      final n = _int(value);
      return n != null && n >= 2 && n <= 200 ? ScriptShuffle(n) : null;
    case 'table':
      final sn = _int(value);
      return sn != null && game.tables.contains(sn) ? ScriptTable(sn) : null;
  }
  return null;
}

/// 확률표 한 번의 결과 JSON: {currencies: {key: n}, boxes: [sn], others: [이름]}.
typedef ScriptTableDraw = Map<String, Object?> Function(int sn);

Object _roll(ScriptSpec spec, Random random, ScriptTableDraw table) {
  switch (spec) {
    case ScriptInt(:final n):
      return random.nextInt(n);
    case ScriptWeights(:final weights):
      final total = weights.fold<double>(0, (s, w) => s + w);
      var x = random.nextDouble() * total;
      for (var i = 0; i < weights.length; i++) {
        x -= weights[i];
        if (x < 0) return i;
      }
      return weights.length - 1;
    case ScriptShuffle(:final n):
      return List.generate(n, (i) => i)..shuffle(random);
    case ScriptTable(:final sn):
      return table(sn);
  }
}

// ---- 턴 -----------------------------------------------------------------------

Set<String> _owned(FlowRules rules) => {
  for (final t in rules.tickets) t.key,
  for (final c in rules.currencies) c.key,
};

/// 웹이 보낸 key → 개수 묶음. 모양이 틀리면 null(빈 값은 빈 맵).
Map<String, int>? scriptAmounts(Object? raw) {
  if (raw == null) return const {};
  if (raw is! Map) return null;
  final out = <String, int>{};
  for (final e in raw.entries) {
    final n = _int(e.value);
    if (e.key is! String || n == null || n < 1 || n > 1000000) return null;
    out[e.key as String] = n;
  }
  return out;
}

/// 턴을 연다. [cost] 가 null 이면 참여권 1장. 열린 턴이 있으면 turn_open(value 는 그 턴).
ScriptStep<FlowTurn> beginTurn(
  FlowState state,
  FlowRules rules,
  FlowScriptGame game,
  Object? action,
  Map<String, int>? cost,
) {
  final script = state.script(game.key);
  if (script.turn case final open?) {
    return ScriptStep.fail(ScriptError.turnOpen, value: open);
  }
  if (jsonBytes(action) > kScriptActionMaxBytes) {
    return const ScriptStep.fail(ScriptError.badRequest, reason: 'action');
  }
  final price = cost ?? {game.ticket: 1};
  final owned = _owned(rules);
  if (!price.keys.every(owned.contains)) {
    return const ScriptStep.fail(ScriptError.badRequest, reason: 'cost');
  }
  var next = state;
  for (final e in price.entries) {
    final used = next.use(e.key, e.value);
    if (used == null) {
      return ScriptStep.fail(ScriptError.noTicket, reason: e.key);
    }
    next = used;
  }
  final turn = FlowTurn(id: script.turns + 1, action: action, cost: price);
  return ScriptStep.ok(
    next.withScript(
      game.key,
      FlowScriptState(state: script.state, turn: turn, turns: turn.id),
    ),
    turn,
  );
}

/// 턴 [turnId] 의 [index] 번째 난수. 이미 만든 순번이면 기록값을 준다(state 는 null).
ScriptStep<Object?> rollTurn(
  FlowState state,
  FlowScriptGame game,
  int turnId,
  int index,
  ScriptSpec spec,
  Random random,
  ScriptTableDraw table,
) {
  final script = state.script(game.key);
  final turn = script.turn;
  if (turn == null || turn.id != turnId) {
    return const ScriptStep.fail(ScriptError.noTurn);
  }
  if (index >= 0 && index < turn.rolls.length) {
    return ScriptStep.ok(null, turn.rolls[index]);
  }
  if (index != turn.rolls.length) {
    return const ScriptStep.fail(ScriptError.badRequest, reason: 'index');
  }
  if (turn.rolls.length >= game.maxRolls) {
    return const ScriptStep.fail(ScriptError.tooManyRolls);
  }
  final value = _roll(spec, random, table);
  final next = FlowTurn(
    id: turn.id,
    action: turn.action,
    cost: turn.cost,
    rolls: [...turn.rolls, value],
  );
  return ScriptStep.ok(
    state.withScript(
      game.key,
      FlowScriptState(state: script.state, turn: next, turns: script.turns),
    ),
    value,
  );
}

/// 보상 고르기 시트로 받을 보상 하나: 상자 [sns] 중 하나, 또는 재화 [coinKey] [coin] 개.
class ScriptPick {
  const ScriptPick({
    required this.label,
    required this.sns,
    this.coinKey,
    this.coin,
  });

  final String label;
  final List<int> sns;
  final String? coinKey;
  final int? coin;

  /// 보상 시트가 받는 칸 모양.
  FlowCell get cell => FlowCell(
    grade: label,
    count: 1,
    choiceSns: sns,
    coinKey: coinKey,
    coin: coin,
  );
}

/// 웹이 보낸 턴 끝.
class ScriptCommit {
  const ScriptCommit({
    required this.turn,
    required this.state,
    this.spend = const {},
    this.grant = const {},
    this.boxes = const [],
    this.pick,
  });

  final int turn;
  final Object? state;
  final Map<String, int> spend;
  final Map<String, int> grant;
  final List<int> boxes;
  final ScriptPick? pick;

  /// JSON 모양만 본다(범위는 [commitTurn]). 틀리면 null.
  static ScriptCommit? fromJson(Map json) {
    final turn = _int(json['turn']);
    final spend = scriptAmounts(json['spend']);
    final grant = scriptAmounts(json['grant']);
    final rawBoxes = json['boxes'] ?? const [];
    if (turn == null || spend == null || grant == null || rawBoxes is! List) {
      return null;
    }
    final boxes = <int>[];
    for (final b in rawBoxes) {
      final sn = _int(b);
      if (sn == null || sn < 1) return null;
      boxes.add(sn);
    }
    ScriptPick? pick;
    if (json['pick'] case final Map p) {
      final label = p['label'];
      final sns = p['sns'];
      final coin = scriptAmounts(p['coin']);
      if (label is! String ||
          label.trim().isEmpty ||
          label.length > 30 ||
          sns is! List ||
          coin == null ||
          coin.length > 1) {
        return null;
      }
      final ints = [for (final v in sns) ?_int(v)];
      if (ints.length != sns.length) return null;
      pick = ScriptPick(
        label: label.trim(),
        sns: ints,
        coinKey: coin.keys.firstOrNull,
        coin: coin.values.firstOrNull,
      );
    } else if (json['pick'] != null) {
      return null;
    }
    return ScriptCommit(
      turn: turn,
      state: json['state'],
      spend: spend,
      grant: grant,
      boxes: boxes,
      pick: pick,
    );
  }
}

/// 턴 끝에 실제로 준 것(상자는 부르는 쪽이 보관함에 넣는다).
class ScriptGrant {
  const ScriptGrant({
    this.spent = const {},
    this.grant = const {},
    this.boxes = const [],
    this.pick,
  });

  final Map<String, int> spent;
  final Map<String, int> grant;
  final List<int> boxes;
  final ScriptPick? pick;
}

/// 이 턴의 확률표 결과 합: 재화와 상자.
({Map<String, int> currencies, List<int> boxes}) _tableAllowance(
  FlowTurn turn,
) {
  final currencies = <String, int>{};
  final boxes = <int>[];
  for (final roll in turn.rolls) {
    if (roll is! Map) continue;
    if (roll['currencies'] case final Map c) {
      for (final e in c.entries) {
        if (e.key is String && e.value is num) {
          currencies[e.key as String] =
              (currencies[e.key] ?? 0) + (e.value as num).toInt();
        }
      }
    }
    if (roll['boxes'] case final List b) {
      boxes.addAll([for (final sn in b) ?_int(sn)]);
    }
  }
  return (currencies: currencies, boxes: boxes);
}

/// 턴을 끝낸다: config 범위를 검사하고 추가 비용 → 지급 → 상태 순으로 적는다.
ScriptStep<ScriptGrant> commitTurn(
  FlowState state,
  FlowRules rules,
  FlowScriptGame game,
  ScriptCommit commit,
) {
  ScriptStep<ScriptGrant> bad(String reason) =>
      ScriptStep.fail(ScriptError.badCommit, reason: reason);
  final script = state.script(game.key);
  final turn = script.turn;
  if (turn == null || turn.id != commit.turn) {
    return const ScriptStep.fail(ScriptError.noTurn);
  }
  if (jsonBytes(commit.state) > kScriptStateMaxBytes) return bad('state');
  final owned = _owned(rules);
  final table = _tableAllowance(turn);

  if (!commit.spend.keys.every(owned.contains)) return bad('spend');
  for (final e in commit.grant.entries) {
    final cap = (game.grantMax[e.key] ?? 0) + (table.currencies[e.key] ?? 0);
    if (!owned.contains(e.key) || e.value > cap) return bad('grant ${e.key}');
  }
  final fromTable = [...table.boxes];
  for (final sn in commit.boxes) {
    if (!fromTable.remove(sn) && !game.sns.contains(sn)) return bad('box $sn');
  }
  if (commit.boxes.length > game.boxMax + table.boxes.length) {
    return bad('box_max');
  }
  if (commit.pick case final pick?) {
    // 상자 없이 재화만이면 고를 게 없다 — grant 로 준다.
    if (pick.sns.isEmpty) return bad('pick');
    if (pick.sns.length > kScriptPickMaxSns ||
        !pick.sns.every(game.sns.contains)) {
      return bad('pick sns');
    }
    if (pick.coinKey case final key?) {
      if (!rules.currencies.any((c) => c.key == key) ||
          pick.coin! > (game.grantMax[key] ?? 0)) {
        return bad('pick coin');
      }
    }
  }

  var next = state;
  for (final e in commit.spend.entries) {
    final used = next.use(e.key, e.value);
    if (used == null) {
      return ScriptStep.fail(ScriptError.notAffordable, reason: e.key);
    }
    next = used;
  }
  next = next
      .add(commit.grant)
      .withScript(
        game.key,
        FlowScriptState(state: commit.state, turns: script.turns),
      );
  return ScriptStep.ok(
    next,
    ScriptGrant(
      spent: commit.spend,
      grant: commit.grant,
      boxes: commit.boxes,
      pick: commit.pick,
    ),
  );
}

/// 난수를 쓰기 전의 턴을 취소하고 비용을 되돌린다.
ScriptStep<void> abortTurn(FlowState state, FlowScriptGame game, int turnId) {
  final script = state.script(game.key);
  final turn = script.turn;
  if (turn == null || turn.id != turnId) {
    return const ScriptStep.fail(ScriptError.noTurn);
  }
  if (turn.rolls.isNotEmpty) return const ScriptStep.fail(ScriptError.rolled);
  return ScriptStep.ok(
    state
        .add(turn.cost)
        .withScript(
          game.key,
          FlowScriptState(state: script.state, turns: script.turns),
        ),
    null,
  );
}
