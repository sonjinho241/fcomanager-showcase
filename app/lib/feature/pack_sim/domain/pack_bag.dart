// lib/feature/pack_sim/domain/pack_bag.dart
//
// 보관함: 아직 안 연 상자. 게임처럼 같은 상자(sn)는 한 칸에 ×N 으로 합친다(10/15 확정).
//
// - 계정 단위로 서버에 저장한다(11/3, repositories/bag_store.dart). 판매가 끝난 상품·회차의 칸은
//   다시 받을 때 사라진다.
// - 칸마다 그 상자를 연 확률 트리(PackOpener)를 들고 있다. 상점에서 산 상품은 확률 트리 없이
//   이름·그림·개수만 담고([BagProduct]), 처음 열 때 트리를 받아 상자 칸으로 바꾼다(10/28).
// - 정렬은 최근에 들어온 칸이 위. 방금 나온 상자를 이어서 열기 편하다.
// - 끝까지 열어 0개가 되면 칸이 없어진다.
// - 재료 교환이 있는 선수팩은 상자에서 나온 재료(예: 두꺼비의 반달)도 칸으로 쌓는다(개수만).
//   재료로 여는 상자(예: 두꺼비의 보름달)는 상점에서 개봉권 없이 사서 보관함에 담고, 열 때
//   상자 1개마다 정해진 재료를 낸다(10/28). 재료가 모자라면 열지 않는다.

import '../models/pack_sim_tree.dart';
import '../models/shop_product.dart';
import 'pack_opener.dart';

/// 보관함 한 칸: 상자([BagStack]), 아직 트리를 안 받은 산 상품([BagProduct]) 또는 재료([BagMaterial]).
sealed class BagEntry {
  const BagEntry();

  int get count;

  /// 마지막으로 들어온 차례. 클수록 최근.
  int get seq;
}

class BagStack extends BagEntry {
  const BagStack({
    required this.item,
    required this.count,
    required this.opener,
    required this.seq,
    this.need,
  });

  final PackItem item;
  @override
  final int count;
  final PackOpener opener;
  @override
  final int seq;

  /// 열 때 상자 1개마다 내는 재료(예: 반달 2개). 없으면 그냥 연다.
  final PackExchangeRule? need;
}

/// 상점에서 산, 아직 확률 트리를 받지 않은 상품 칸. [count] 는 든 상자 수(묶음은 상품 수 × 묶음 수).
class BagProduct extends BagEntry {
  const BagProduct({
    required this.product,
    required this.count,
    required this.seq,
  });

  final ShopProduct product;
  @override
  final int count;
  @override
  final int seq;
}

/// 재료 칸(예: 두꺼비의 반달). 개수만 센다. 재료로 여는 상자를 열 때 꺼내 쓴다.
class BagMaterial extends BagEntry {
  const BagMaterial({
    required this.rule,
    required this.count,
    required this.seq,
    this.source,
  });

  /// 이 재료의 규칙. 이름([PackExchangeRule.name])과 열쇠([PackExchangeRule.key])를 읽는다.
  final PackExchangeRule rule;
  @override
  final int count;
  @override
  final int seq;

  /// 이 재료가 나온 상자의 트리 출처([PackOpener.source]). 저장했다 되돌릴 때 규칙을 다시 읽는다.
  final String? source;
}

class PackBag {
  const PackBag({
    this.stacks = const {},
    this.materials = const {},
    this.products = const {},
    this.seq = 0,
  });

  /// sn → 칸.
  final Map<int, BagStack> stacks;

  /// 재료 열쇠([PackExchangeRule.key]) → 칸.
  final Map<String, BagMaterial> materials;

  /// 상품 id → 아직 트리를 안 받은 산 상품 칸.
  final Map<int, BagProduct> products;
  final int seq;

  /// 상자 칸만, 최근에 들어온 칸이 위.
  List<BagStack> get sorted =>
      stacks.values.toList()..sort((a, b) => b.seq.compareTo(a.seq));

  /// 상자·산 상품·재료 칸 전부, 최근에 들어온 칸이 위.
  List<BagEntry> get entries =>
      <BagEntry>[...stacks.values, ...products.values, ...materials.values]
        ..sort((a, b) => b.seq.compareTo(a.seq));

  int get total =>
      stacks.values.fold<int>(0, (sum, s) => sum + s.count) +
      products.values.fold<int>(0, (sum, p) => sum + p.count) +
      materials.values.fold<int>(0, (sum, m) => sum + m.count);

  bool get isEmpty => stacks.isEmpty && materials.isEmpty && products.isEmpty;

  /// 산 상품 [product] 의 상자 [boxes] 개를 트리 없이 넣는다. 같은 상품은 기존 칸에 합치고 맨 위로 올린다.
  PackBag addProduct(ShopProduct product, int boxes) {
    if (boxes < 1) return this;
    final prev = products[product.id];
    final s = seq + 1;
    return _copy(
      products: {
        ...products,
        product.id: BagProduct(
          product: prev?.product ?? product,
          count: (prev?.count ?? 0) + boxes,
          seq: s,
        ),
      },
      seq: s,
    );
  }

  /// 산 상품 칸 [productId] 를 뺀다.
  PackBag removeProduct(int productId) {
    if (!products.containsKey(productId)) return this;
    return _copy(products: {...products}..remove(productId));
  }

  /// 상자 [items] 를 넣는다. 같은 상자는 기존 칸에 합치고, 그 칸을 맨 위로 올린다.
  /// [need] 는 새 칸이 열 때마다 내는 재료(기존 칸은 제 것을 지킨다).
  PackBag add(
    Iterable<PackItem> items,
    PackOpener opener, {
    PackExchangeRule? need,
  }) {
    final next = {...stacks};
    var s = seq;
    for (final item in items) {
      final prev = next[item.sn];
      s++;
      next[item.sn] = BagStack(
        item: prev?.item ?? item,
        count: (prev?.count ?? 0) + 1,
        opener: prev?.opener ?? opener,
        seq: s,
        need: prev == null ? need : prev.need,
      );
    }
    return _copy(stacks: next, seq: s);
  }

  /// 상자 [sn] 을 [n] 개 꺼낸다. 있는 것보다 많으면 있는 만큼만.
  PackBag take(int sn, int n) {
    final prev = stacks[sn];
    if (prev == null) return this;
    final next = {...stacks};
    final left = prev.count - n;
    if (left <= 0) {
      next.remove(sn);
    } else {
      next[sn] = BagStack(
        item: prev.item,
        count: left,
        opener: prev.opener,
        seq: prev.seq,
        need: prev.need,
      );
    }
    return _copy(stacks: next);
  }

  /// 재료를 넣는다(규칙 → 개수). 같은 재료는 기존 칸에 합치고, 그 칸을 맨 위로 올린다.
  /// [source] 는 재료가 나온 상자의 트리 출처.
  PackBag addMaterials(Map<PackExchangeRule, int> got, {String? source}) {
    if (got.values.every((n) => n < 1)) return this;
    final next = {...materials};
    var s = seq;
    for (final MapEntry(key: rule, value: n) in got.entries) {
      if (n < 1) continue;
      final prev = next[rule.key];
      s++;
      next[rule.key] = BagMaterial(
        rule: prev?.rule ?? rule,
        count: (prev?.count ?? 0) + n,
        seq: s,
        source: prev?.source ?? source,
      );
    }
    return _copy(materials: next, seq: s);
  }

  /// 상자 [sn] 을 [n] 개 여는 데 모자란 재료 개수. 재료가 필요 없거나 넉넉하면 0.
  int shortFor(int sn, int n) {
    final need = stacks[sn]?.need;
    if (need == null) return 0;
    final have = materials[need.key]?.count ?? 0;
    final short = need.cost * n - have;
    return short > 0 ? short : 0;
  }

  /// 재료 칸 [key] 에서 [n] 개를 꺼낸다. 모자라면 null, 다 쓰면 칸이 사라진다.
  PackBag? spend(String key, int n) {
    final m = materials[key];
    if (m == null || m.count < n) return null;
    final next = {...materials};
    if (m.count == n) {
      next.remove(key);
    } else {
      next[key] = BagMaterial(
        rule: m.rule,
        count: m.count - n,
        seq: m.seq,
        source: m.source,
      );
    }
    return _copy(materials: next);
  }

  PackBag _copy({
    Map<int, BagStack>? stacks,
    Map<String, BagMaterial>? materials,
    Map<int, BagProduct>? products,
    int? seq,
  }) => PackBag(
    stacks: stacks ?? this.stacks,
    materials: materials ?? this.materials,
    products: products ?? this.products,
    seq: seq ?? this.seq,
  );
}

/// 뽑힌 결과 [pulls] 에서 나온 재료 개수. 규칙에 맞는 아이템 행의 개수를 더한다.
Map<PackExchangeRule, int> materialsIn(
  Iterable<PackPull> pulls,
  List<PackExchangeRule> rules,
) {
  final out = <PackExchangeRule, int>{};
  if (rules.isEmpty) return out;
  for (final p in pulls) {
    if (p.kind != PullKind.item) continue;
    for (final rule in rules) {
      if (rule.matches(p.label)) {
        out[rule] = (out[rule] ?? 0) + p.quantity;
        break;
      }
    }
  }
  return out;
}
