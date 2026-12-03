// lib/feature/pack_sim/domain/pack_opener.dart
//
// 현질 시뮬레이터 추첨. 넥슨 공시 확률표로 기기에서 뽑는다(모의).
//
// - 하나를 뽑는 상자는 확률 가중 추첨, '모두 획득' 상자는 행 전부.
// - 게임처럼 한 단계씩 연다: 상자를 열면 하위 상자는 아이템(PackItem)으로 나오고,
//   그 아이템을 다시 열어야 카드가 나온다(openItem). 행 개수만큼 아이템이 따로 나온다
//   (예: "UC 포함 Top Price 310" × 4 → 아이템 4개). 한꺼번에 끝까지는 openAll.
// - Top Price k 위는 그날 기준가 순위 카드로 바꾼다. 순위가 아직 없으면 "TOP k 위" 로 둔다.
// 넥슨 표기 확률 합은 반올림으로 1 에서 1e-15 쯤 어긋나므로 추첨할 때만 합으로 나눈다.

import 'dart:math';

import '../models/pack_sim_tree.dart';

enum PullKind { card, rankedCard, unrankedTop, bp, item }

class PackPull {
  const PackPull({
    required this.kind,
    required this.source,
    this.name,
    this.classCode,
    this.strong,
    this.price,
    this.rank,
    this.seasonImg,
    this.bp,
    this.label,
    this.quantity = 1,
    this.spid,
    this.ovr,
    this.position,
    this.imageUrl,
  });

  final PullKind kind;

  /// 이 결과를 낸 표 제목(어느 하위 상자에서 나왔는지).
  final String source;
  final String? name;
  final String? classCode;
  final int? strong;

  /// 기준가(BP). 카드인데 시세를 모르면 null.
  final int? price;
  final int? rank;
  final String? seasonImg;
  final int? bp;
  final String? label;
  final int quantity;

  /// 카드면 spid(얼굴 그림). 모르면 null.
  final int? spid;

  /// 강화 반영 OVR.
  final int? ovr;
  final String? position;

  /// 물건(재료) 그림. 모르면 null.
  final String? imageUrl;

  bool get isCard => kind == PullKind.card || kind == PullKind.rankedCard;

  /// 이 결과의 BP. 모르면 null(합계에서 빠진다).
  int? get valueBp => switch (kind) {
    PullKind.bp => bp == null ? null : bp! * quantity,
    PullKind.rankedCard || PullKind.card => price,
    _ => null,
  };
}

/// 결과를 합치는 열쇠. 같은 상자(sn)·같은 이름의 물건은 하나로 친다.
String boxKey(int sn) => 'box:$sn';
String goodsKey(String? label) => 'goods:${label ?? '아이템'}';

/// 아직 안 연 상자(인벤토리 한 칸). 표 [sn] 을 연다.
class PackItem {
  const PackItem({required this.sn, required this.title, this.imageUrl});

  final int sn;
  final String title;
  final String? imageUrl;
}

/// 아이템 하나를 한 단계 연 결과: 바로 나온 것 + 새로 나온 아이템.
class ItemOpening {
  const ItemOpening({required this.pulls, required this.items});

  final List<PackPull> pulls;
  final List<PackItem> items;
}

/// 상자 구성 한 줄(열기 전에 보여 주는 "얻을 수 있는 아이템").
class PackContent {
  const PackContent({
    required this.title,
    this.imageUrl,
    this.quantity = 1,
    this.bp,
  });

  final String title;
  final String? imageUrl;
  final int quantity;

  /// BP 카드 행이면 금액.
  final int? bp;
}

class PackOpener {
  PackOpener(this.tree, {this.source, Random? random})
    : _random = random ?? Random();

  final PackSimTree tree;

  /// 트리를 받은 곳(상품 'p:id' · 회차 'e:id'). 보관함을 저장했다 되돌릴 때 트리를 다시 받는다.
  /// 없으면 그 칸은 저장하지 않는다.
  final String? source;
  final Random _random;

  static const int _maxDepth = 12;

  /// 상점에서 산 상품 그 자체(첫 아이템).
  PackItem get productItem => PackItem(
    sn: tree.root,
    title: tree.productName,
    imageUrl: tree.productImageUrl ?? tree.tables[tree.root]?.imageUrl,
  );

  /// 상품 하나를 사면 보관함에 들어가는 상자. 패키지는 구성품 상자를 qty 만큼 바로 넣는다
  /// (게임처럼 "상자 X 2"를 사면 상자 2개가 온다). 서버는 패키지를 상품 id 음수 sn 의 '모두 획득'
  /// 가상 표로 내리므로, 그 표가 하위 상자만 들고 있으면 패키지다. 아니면 상품 그 자체.
  List<PackItem> get purchaseItems {
    final root = tree.tables[tree.root];
    final isPackage =
        tree.root < 0 &&
        root != null &&
        root.drawAll &&
        root.rows.isNotEmpty &&
        root.rows.every((r) => r.kind == SimRowKind.subPack && r.sub != null);
    if (!isPackage) return [productItem];
    return [
      for (final row in root.rows)
        for (var i = 0; i < row.quantity; i++) itemOf(row.sub!),
    ];
  }

  /// 하위 상자 [sn] 을 아이템으로.
  PackItem itemOf(int sn) {
    final table = tree.tables[sn];
    return PackItem(
      sn: sn,
      title: table?.title ?? '선수팩',
      imageUrl: table?.imageUrl,
    );
  }

  /// 상자 [sn] 에서 얻을 수 있는 아이템. 넥슨 확률표 행 순서 그대로(서버가 row_no 순으로 준다).
  /// 카드 후보표(Top Price 순위·선수 명시)는 수백 줄이라 목록으로 쓰지 않는다 → null.
  /// 물건 행 [label] 의 그림. 재료 교환 규칙에 그림이 있으면 그것.
  String? goodsImage(String? label) {
    for (final rule in tree.exchange) {
      if (rule.imageUrl != null && rule.matches(label)) return rule.imageUrl;
    }
    return null;
  }

  List<PackContent>? contentsOf(int sn) {
    final table = tree.tables[sn];
    if (table == null || table.rows.isEmpty || table.rows.length > 40) {
      return null;
    }
    final out = <PackContent>[];
    for (final row in table.rows) {
      switch (row.kind) {
        case SimRowKind.subPack:
          final sub = row.sub;
          if (sub == null) continue;
          final item = itemOf(sub);
          out.add(
            PackContent(
              title: item.title,
              imageUrl: item.imageUrl,
              quantity: row.quantity,
            ),
          );
        case SimRowKind.bp:
          out.add(
            PackContent(title: 'BP 카드', quantity: row.quantity, bp: row.bp),
          );
        case SimRowKind.item:
          out.add(
            PackContent(
              title: row.label ?? '아이템',
              quantity: row.quantity,
              imageUrl: goodsImage(row.label),
            ),
          );
        case SimRowKind.card || SimRowKind.topRank:
          return null;
      }
    }
    return out;
  }

  /// 상자 [sn] 의 넥슨 확률표 행 순서(상자·물건만). 결과 줄을 넥슨 순서로 세울 때 쓴다.
  Map<String, int> rowOrder(int sn) {
    final out = <String, int>{};
    final rows = tree.tables[sn]?.rows ?? const <SimRow>[];
    for (var i = 0; i < rows.length; i++) {
      final row = rows[i];
      final key = switch (row.kind) {
        SimRowKind.subPack => row.sub == null ? null : boxKey(row.sub!),
        SimRowKind.item => goodsKey(row.label),
        _ => null,
      };
      if (key != null) out.putIfAbsent(key, () => i);
    }
    return out;
  }

  /// 상품 하나를 끝까지 연다.
  List<PackPull> open() => openAll(productItem);

  /// 아이템 하나를 끝까지 연다(하위 상자까지 전부).
  List<PackPull> openAll(PackItem item) {
    final out = <PackPull>[];
    _openTable(item.sn, out, 0);
    return out;
  }

  /// 아이템 하나를 한 단계만 연다. 하위 상자는 아이템으로 돌려준다.
  ItemOpening openItem(PackItem item) {
    final table = tree.tables[item.sn];
    final pulls = <PackPull>[];
    final items = <PackItem>[];
    if (table != null) {
      for (final row in drawRows(item.sn)) {
        if (row.kind == SimRowKind.subPack) {
          final sub = row.sub;
          if (sub == null) continue;
          for (var i = 0; i < row.quantity; i++) {
            items.add(itemOf(sub));
          }
        } else {
          pulls.addAll(pullsOf(row, table.title));
        }
      }
    }
    return ItemOpening(pulls: pulls, items: items);
  }

  /// 표 [sn] 에서 한 번 뽑은 행들. '모두 획득' 상자면 행 전부, 아니면 확률 가중 하나.
  List<SimRow> drawRows(int sn) {
    final table = tree.tables[sn];
    if (table == null || table.rows.isEmpty) return const [];
    if (table.drawAll) return table.rows;
    return [_pick(table.rows)];
  }

  void _openTable(int sn, List<PackPull> out, int depth) {
    final table = tree.tables[sn];
    if (table == null || depth > _maxDepth) return;
    for (final row in drawRows(sn)) {
      if (row.kind == SimRowKind.subPack) {
        for (var i = 0; i < row.quantity; i++) {
          if (row.sub != null) _openTable(row.sub!, out, depth + 1);
        }
      } else {
        out.addAll(pullsOf(row, table.title));
      }
    }
  }

  SimRow _pick(List<SimRow> rows) {
    final total = rows.fold<double>(0, (sum, r) => sum + r.probability);
    var x = _random.nextDouble() * total;
    for (final row in rows) {
      x -= row.probability;
      if (x < 0) return row;
    }
    return rows.last;
  }

  /// 하위 상자가 아닌 행 하나의 결과. Top Price k 위는 순위 카드로 바꾼다.
  List<PackPull> pullsOf(SimRow row, String source) {
    switch (row.kind) {
      case SimRowKind.subPack:
        return const [];
      case SimRowKind.topRank:
        final ranked = tree.pools[row.pool];
        final rank = row.rank ?? 0;
        if (ranked != null && rank >= 1 && rank <= ranked.length) {
          final card = ranked[rank - 1];
          return [
            PackPull(
              kind: PullKind.rankedCard,
              source: source,
              name: card.name,
              classCode: card.classCode,
              strong: card.strong,
              price: card.price,
              rank: rank,
              seasonImg: card.seasonImg,
              spid: card.spid,
              ovr: card.ovr,
              position: card.position,
            ),
          ];
        }
        return [
          PackPull(kind: PullKind.unrankedTop, source: source, rank: rank),
        ];
      case SimRowKind.card:
        return [
          PackPull(
            kind: PullKind.card,
            source: source,
            name: row.name,
            classCode: row.classCode,
            strong: row.strong,
            price: row.price,
            seasonImg: row.seasonImg,
            spid: row.spid,
            ovr: row.ovr,
            position: row.position,
          ),
        ];
      case SimRowKind.bp:
        return [
          PackPull(
            kind: PullKind.bp,
            source: source,
            bp: row.bp,
            quantity: row.quantity,
          ),
        ];
      case SimRowKind.item:
        return [
          PackPull(
            kind: PullKind.item,
            source: source,
            label: row.label,
            quantity: row.quantity,
            imageUrl: goodsImage(row.label),
          ),
        ];
    }
  }
}
