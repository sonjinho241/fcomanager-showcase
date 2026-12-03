// lib/feature/pack_sim/domain/pack_opening.dart
//
// 같은 상자 n개(1~10)를 한 단계 연 결과를 개봉 화면이 쓰는 모양으로 묶는다(10/15 확정).
//
// - 메인(headline): 선수·BP 카드 중 가치(1장 기준)가 가장 큰 것. 같으면 선수 카드.
//   선수·BP 가 없으면 넥슨 확률표 순서에서 가장 앞인 상자(headBox). 상자도 없으면 물건.
// - 등급(tier): 메인 카드의 BP 로 정한다. 연출 길이·색이 여기서 갈린다. 상자는 일반.
// - 결과 목록(lines): 메인을 포함한 전부. 같은 것은 ×N 으로 합친다.
//   상자·물건이 위(넥슨 순서), 선수·BP 카드가 아래(가치순, 값 모르는 카드는 뒤에 순위순).
//   선수는 강화 단계까지 같아야 합친다. 기댓값 정렬은 쓰지 않는다.

import 'pack_opener.dart';

/// 개봉 등급. 경계는 카드 1장의 BP(앱 시세 기준).
enum PullTier { normal, good, great, jackpot }

const int _eok = 100000000;

/// BP → 등급. 값을 모르면(순위만 있는 카드·물건) 일반.
PullTier tierOf(int? bp) {
  if (bp == null || bp < _eok) return PullTier.normal;
  if (bp < 10 * _eok) return PullTier.good;
  if (bp < 100 * _eok) return PullTier.great;
  return PullTier.jackpot;
}

String tierLabel(PullTier tier) => switch (tier) {
  PullTier.normal => '일반',
  PullTier.good => '좋음',
  PullTier.great => '대박',
  PullTier.jackpot => '초대박',
};

/// 결과 한 줄의 부류.
enum ResultKind { box, goods, card, bp }

/// 결과 목록 한 줄. 같은 것을 합친 개수와 1장 가치를 갖는다.
class ResultLine {
  const ResultLine({
    required this.kind,
    required this.title,
    required this.subtitle,
    required this.count,
    this.unitBp,
    this.pull,
    this.item,
  });

  final ResultKind kind;
  final String title;
  final String subtitle;

  /// 합친 개수(×N).
  final int count;

  /// 1장(1개) 가치(BP). 상자·물건·시세 없는 카드는 null.
  final int? unitBp;

  /// 선수·BP 카드면 그 결과(썸네일·카드 면용).
  final PackPull? pull;

  /// 상자면 그 아이템(보관함에 들어간 것).
  final PackItem? item;

  ResultLine _plus(int n) => ResultLine(
    kind: kind,
    title: title,
    subtitle: subtitle,
    count: count + n,
    unitBp: unitBp,
    pull: pull,
    item: item,
  );
}

class PackOpening {
  PackOpening(
    this.pulls, {
    this.items = const [],
    Map<String, int> order = const {},
  }) : headline = _pickHeadline(pulls, hasItems: items.isNotEmpty),
       lines = resultLines(pulls, items, order);

  /// 바로 나온 선수·BP 카드·물건.
  final List<PackPull> pulls;

  /// 이번에 나온, 아직 안 연 상자(보관함으로 간다).
  final List<PackItem> items;

  /// 무대에서 뒤집을 한 장. 선수·BP 가 없고 상자가 나왔으면 null(→ [headBox]).
  final PackPull? headline;

  /// 메인이 상자일 때 그 줄(넥슨 순서 맨 앞 상자와 개수).
  ResultLine? get headBox => headline == null
      ? lines.where((l) => l.kind == ResultKind.box).firstOrNull
      : null;

  /// 메인을 포함한 결과 전부.
  final List<ResultLine> lines;

  PullTier get tier => tierOf(_unitBp(headline));

  /// 이번에 나온 BP 카드 금액 합.
  int get bpTotal => bpTotalOf(pulls);

  bool get isEmpty => pulls.isEmpty && items.isEmpty;

  static PackPull? _pickHeadline(
    List<PackPull> pulls, {
    required bool hasItems,
  }) {
    PackPull? best;
    for (final p in pulls) {
      if (p.kind == PullKind.item) continue;
      if (best == null || _beats(p, best)) best = p;
    }
    if (best != null || hasItems) return best;
    // 물건만 나왔으면 첫 물건.
    return pulls.firstOrNull;
  }

  /// 가치가 큰 쪽. 같으면 선수 카드가 BP 카드보다 먼저.
  static bool _beats(PackPull a, PackPull b) {
    final av = _unitBp(a) ?? -1;
    final bv = _unitBp(b) ?? -1;
    if (av != bv) return av > bv;
    return a.kind != PullKind.bp && b.kind == PullKind.bp;
  }
}

/// 1장 가치. BP 카드는 금액, 선수 카드는 시세.
int? _unitBp(PackPull? p) => switch (p?.kind) {
  PullKind.bp => p!.bp,
  PullKind.card || PullKind.rankedCard => p!.price,
  _ => null,
};

/// BP 카드 금액 합. 선수 카드는 저마다 값이 달라 따로 보이지만 BP 는 모이면 그냥 BP 라 합친다.
int bpTotalOf(Iterable<PackPull> pulls) {
  var sum = 0;
  for (final p in pulls) {
    if (p.kind == PullKind.bp) sum += (p.bp ?? 0) * p.quantity;
  }
  return sum;
}

/// 결과를 합쳐 줄로 세운다. [order] 는 연 상자의 넥슨 확률표 행 순서.
List<ResultLine> resultLines(
  List<PackPull> pulls,
  List<PackItem> items,
  Map<String, int> order,
) {
  final byKey = <String, ResultLine>{};
  final keys = <String>[];
  void add(String key, ResultLine line, int n) {
    final prev = byKey[key];
    if (prev == null) {
      keys.add(key);
      byKey[key] = line;
    } else {
      byKey[key] = prev._plus(n);
    }
  }

  for (final item in items) {
    add(
      boxKey(item.sn),
      ResultLine(
        kind: ResultKind.box,
        title: item.title,
        subtitle: '보관함에 담겼습니다',
        count: 1,
        item: item,
      ),
      1,
    );
  }
  for (final p in pulls) {
    switch (p.kind) {
      case PullKind.item:
        add(
          goodsKey(p.label),
          ResultLine(
            kind: ResultKind.goods,
            title: p.label ?? '아이템',
            subtitle: p.source,
            count: p.quantity,
            pull: p,
          ),
          p.quantity,
        );
      case PullKind.bp:
        add(
          'bp:${p.bp}',
          ResultLine(
            kind: ResultKind.bp,
            title: 'BP 카드',
            // 금액만 보이면 된다. 어느 BP 카드 상자에서 나왔는지는 적지 않는다.
            subtitle: '',
            count: p.quantity,
            unitBp: p.bp,
            pull: p,
          ),
          p.quantity,
        );
      case PullKind.card || PullKind.rankedCard || PullKind.unrankedTop:
        add(
          _cardKey(p),
          ResultLine(
            kind: ResultKind.card,
            title: p.name ?? 'TOP ${p.rank}위 카드',
            subtitle: pullSubtitle(p),
            count: 1,
            unitBp: _unitBp(p),
            pull: p,
          ),
          1,
        );
    }
  }

  int orderOf(String key) => order[key] ?? 1 << 20;
  final top = [
    for (final k in keys)
      if (byKey[k]!.kind == ResultKind.box ||
          byKey[k]!.kind == ResultKind.goods)
        k,
  ]..sort((a, b) => orderOf(a).compareTo(orderOf(b)));
  final cards = [
    for (final k in keys)
      if (byKey[k]!.kind == ResultKind.card || byKey[k]!.kind == ResultKind.bp)
        byKey[k]!,
  ]..sort(_byValue);
  return [for (final k in top) byKey[k]!, ...cards];
}

/// 값이 큰 순. 값을 모르면 뒤로, 그 안에서는 순위가 높은 순.
int _byValue(ResultLine a, ResultLine b) {
  final av = a.unitBp;
  final bv = b.unitBp;
  if (av != null && bv != null) return bv.compareTo(av);
  if (av != null) return -1;
  if (bv != null) return 1;
  return (a.pull?.rank ?? 1 << 20).compareTo(b.pull?.rank ?? 1 << 20);
}

String _cardKey(PackPull p) {
  if (p.kind == PullKind.unrankedTop) return 'top:${p.rank}';
  final id = p.spid ?? '${p.name}|${p.classCode}';
  return 'card:$id:${p.strong}';
}

/// 카드 한 장의 보조 줄 글자(10/29). 시즌은 이름 앞 아이콘, 강화는 이 줄 맨 앞 배지로
/// 그리므로 글자로는 순위만 남긴다. 시즌 아이콘이 없는 카드만 클래스를 글자로 적는다.
String pullSubtitle(PackPull p) => [
  if (p.seasonImg == null && p.classCode != null) p.classCode!,
  if (p.rank != null) 'TOP ${p.rank}위',
].join(' · ');

/// 같은 상자 [item] 을 [n] 개 한 단계씩 연다.
PackOpening openMany(PackOpener opener, PackItem item, int n) {
  final pulls = <PackPull>[];
  final items = <PackItem>[];
  for (var i = 0; i < n; i++) {
    final one = opener.openItem(item);
    pulls.addAll(one.pulls);
    items.addAll(one.items);
  }
  return PackOpening(pulls, items: items, order: opener.rowOrder(item.sn));
}

/// 보관함에 [count] 개 있을 때 여러 개 열기 버튼의 개수. 1개뿐이면 null(1개 열기만).
/// 재료로 여는 상자는 재료로 열 수 있는 개수 [affordable] 도 넘지 않는다
/// (박씨 4개·상자 10개면 2, 박씨 10개·상자 1000개면 5 — 10/29).
int? multiOpenCount(int count, {int? affordable}) {
  var n = count > 10 ? 10 : count;
  if (affordable != null && affordable < n) n = affordable;
  return n < 2 ? null : n;
}

/// 재료 [have] 개로 한 번에 [cost] 개씩 드는 상자를 몇 개 열 수 있는지.
int affordableOpens(int have, int cost) => cost < 1 ? have : have ~/ cost;
