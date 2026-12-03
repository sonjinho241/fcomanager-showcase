import '../models/formation.dart';
import '../models/sim_player.dart';
import '../models/sim_team.dart';
import 'team_sim_constants.dart';

/// Pure lineup mutations for a simulation team.
///
/// Keeping these operations free of Flutter and Riverpod makes lineup rules
/// independently testable and prevents page widgets from owning domain logic.
class TeamLineupService {
  const TeamLineupService();

  /// [playerId] 가 서 있는 선발 슬롯 코드들.
  List<String> _slotCodesOf(SimTeam team, int playerId) => [
    for (final entry in team.slots.entries)
      if (entry.value.id == playerId) entry.key,
  ];

  /// 선수가 빠져나간 선발 자리를 점선(빈 슬롯)으로 되돌린 목록.
  ///
  /// 선수가 서 있던 좌표를 점선이 물려받아, 카드가 있던 그 자리에 점선이 남는다.
  /// 이 복원이 없으면 포메이션 적용으로 점선 목록이 비어 있던 팀에서 선수를 빼는
  /// 순간 자리 자체가 사라져, 피치의 자리 수가 11개보다 적어진다.
  Map<String, PitchPlacement?> _placeholdersAfterVacating(
    SimTeam team,
    Iterable<String> vacatedCodes,
  ) {
    if (vacatedCodes.isEmpty) return team.placeholders;
    final placeholders = Map<String, PitchPlacement?>.from(team.placeholders);
    for (final code in vacatedCodes) {
      // 피치에 그릴 좌표가 없는 코드는 점선으로 남겨도 보이지 않는다.
      if (kPositionCenters[code] == null) continue;
      placeholders[code] = team.slotPlacements[code] ?? placeholders[code];
    }
    return placeholders;
  }

  /// [placement] 에서 가장 가까운 점선 자리의 코드. 점선이 없으면 null.
  String? _nearestPlaceholderCode(
    Map<String, PitchPlacement?> placeholders,
    PitchPlacement placement,
  ) {
    String? nearest;
    var best = double.infinity;
    for (final entry in placeholders.entries) {
      final center = kPositionCenters[entry.key];
      final x = entry.value?.x ?? center?.x;
      final y = entry.value?.y ?? center?.y;
      if (x == null || y == null) continue;
      final dx = x - placement.x;
      final dy = y - placement.y;
      final dist = dx * dx + dy * dy;
      if (dist < best) {
        best = dist;
        nearest = entry.key;
      }
    }
    return nearest;
  }

  /// 선수 카드가 [toCode] 에 내려앉은 뒤의 점선 목록.
  ///
  /// 피치의 자리 수(선수 + 점선)는 드래그로 늘거나 줄지 않는다. 그래서
  /// - 점선 위에 내려앉으면 그 점선을 소비하고, 카드가 떠난 자리를 점선으로
  ///   돌려준다(자리 교환).
  /// - 빈 공간에 내려앉으면 자리 자체가 그리로 옮겨 간 것이므로 떠난 자리에
  ///   아무것도 만들지 않는다.
  /// - 교체/후보에서 올라온 카드([addsNewStarter])가 빈 공간에 내려앉으면
  ///   자리가 하나 늘어나므로, 가장 가까운 점선을 그 자리로 끌어와 소비한다.
  ///
  /// [vacatedCode] 는 카드가 떠나며 비는 선발 코드(맞바꿈이면 null).
  Map<String, PitchPlacement?> _placeholdersAfterLanding({
    required SimTeam team,
    required String toCode,
    required PitchPlacement landing,
    required String? vacatedCode,
    required PitchPlacement? vacatedPlacement,
    required bool addsNewStarter,
  }) {
    final landedOnPlaceholder = team.placeholders.containsKey(toCode);
    final placeholders = Map<String, PitchPlacement?>.from(team.placeholders)
      ..remove(toCode);

    if (vacatedCode != null &&
        landedOnPlaceholder &&
        // 피치에 그릴 좌표가 없는 코드는 점선으로 되돌려도 보이지 않는다.
        kPositionCenters[vacatedCode] != null) {
      placeholders[vacatedCode] = vacatedPlacement;
    }

    if (addsNewStarter && !landedOnPlaceholder) {
      final nearest = _nearestPlaceholderCode(placeholders, landing);
      if (nearest != null) placeholders.remove(nearest);
    }
    return placeholders;
  }

  SimTeam moveToSlot({
    required SimTeam team,
    required SimPlayer player,
    required String? fromCode,
    bool fromReserve = false,
    required String toCode,
    required PitchPlacement placement,
  }) {
    final slots = Map<String, SimPlayer>.from(team.slots);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements);
    final bench = List<SimPlayer>.from(team.bench);
    final reserves = List<SimPlayer>.from(team.reserves);
    final occupant = slots[toCode];
    final fromPlacement = fromCode == null ? null : placements[fromCode];

    // 선발 정원(11명) 초과 방지: 빈 슬롯에 외부(교체/후보) 선수를 새로 들이면
    // 선발 수가 늘어난다. 이미 11명이면 변화 없이 그대로 둔다.
    final addsNewStarter = fromCode == null && occupant == null;
    if (addsNewStarter && slots.length >= kStarterCapacity) {
      return team;
    }

    if (fromCode != null) {
      slots.remove(fromCode);
      placements.remove(fromCode);
      if (occupant != null) {
        slots[fromCode] = occupant;
        if (fromPlacement != null) {
          placements[fromCode] = fromPlacement;
        }
      }
    } else if (fromReserve) {
      reserves.removeWhere((candidate) => candidate.id == player.id);
      if (occupant != null) reserves.add(occupant);
    } else {
      bench.removeWhere((candidate) => candidate.id == player.id);
      if (occupant != null) bench.add(occupant);
    }

    slots[toCode] = player;
    final targetCenter = kPositionCenters[toCode];
    final landing = toCode == 'GK' && targetCenter != null
        ? PitchPlacement(x: targetCenter.x, y: targetCenter.y)
        : placement;
    placements[toCode] = landing;

    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterLanding(
        team: team,
        toCode: toCode,
        landing: landing,
        // 맞바꿀 상대가 있으면 그 선수가 fromCode 로 들어가므로 비는 자리가 없다.
        vacatedCode: fromCode != null && occupant == null ? fromCode : null,
        vacatedPlacement: fromPlacement,
        addsNewStarter: addsNewStarter,
      ),
      bench: bench,
      reserves: reserves,
    );
  }

  /// 선발 [slotCode] 의 선수와 교체/후보의 [benchPlayer] 를 맞바꾼다.
  ///
  /// [benchPlayer] 가 그 슬롯(위치·코드 유지)으로 올라오고, 원래 선발은
  /// [benchFromReserve] 에 따라 후보 또는 교체로 내려간다. 선발 인원은 유지된다.
  SimTeam swapStarterWithBench({
    required SimTeam team,
    required String slotCode,
    required SimPlayer benchPlayer,
    required bool benchFromReserve,
  }) {
    final starter = team.slots[slotCode];
    if (starter == null || starter.id == benchPlayer.id) return team;

    final slots = Map<String, SimPlayer>.from(team.slots);
    slots[slotCode] = benchPlayer;

    final bench = List<SimPlayer>.from(team.bench);
    final reserves = List<SimPlayer>.from(team.reserves);
    if (benchFromReserve) {
      reserves.removeWhere((candidate) => candidate.id == benchPlayer.id);
      reserves.add(starter);
    } else {
      bench.removeWhere((candidate) => candidate.id == benchPlayer.id);
      bench.add(starter);
    }

    // 슬롯 배치(slotPlacements)는 그대로 두어 올라온 선수가 같은 위치에 선다.
    return team.copyWith(slots: slots, bench: bench, reserves: reserves);
  }

  /// 어느 영역(선발/후보)에 있든 [player] 를 교체(벤치)로 옮긴다.
  SimTeam moveToBench({required SimTeam team, required SimPlayer player}) {
    final vacated = _slotCodesOf(team, player.id);
    final slots = Map<String, SimPlayer>.from(team.slots)
      ..removeWhere((_, p) => p.id == player.id);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements)
      ..removeWhere((code, _) => !slots.containsKey(code));
    final reserves = List<SimPlayer>.from(team.reserves)
      ..removeWhere((p) => p.id == player.id);
    final bench = List<SimPlayer>.from(team.bench)
      ..removeWhere((p) => p.id == player.id)
      ..add(player);
    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterVacating(team, vacated),
      bench: bench,
      reserves: reserves,
    );
  }

  /// 어느 영역(선발/교체)에 있든 [player] 를 후보로 옮긴다.
  SimTeam moveToReserve({required SimTeam team, required SimPlayer player}) {
    final vacated = _slotCodesOf(team, player.id);
    final slots = Map<String, SimPlayer>.from(team.slots)
      ..removeWhere((_, p) => p.id == player.id);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements)
      ..removeWhere((code, _) => !slots.containsKey(code));
    final bench = List<SimPlayer>.from(team.bench)
      ..removeWhere((p) => p.id == player.id);
    final reserves = List<SimPlayer>.from(team.reserves)
      ..removeWhere((p) => p.id == player.id)
      ..add(player);
    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterVacating(team, vacated),
      bench: bench,
      reserves: reserves,
    );
  }

  /// 교체 → 후보로 이어지는 목록에서 [player] 를 [toReserve] 구역의 [index]
  /// 앞에 끼운다. 선발·교체·후보 어디에서 왔든 원래 자리에서 빠진다.
  ///
  /// [index] 는 지금 화면에 보이는 그 구역 목록 기준이다. 옮기는 선수가 같은
  /// 구역에 있으면 그 카드도 센다(끌어가는 동안 원래 자리가 흐리게 남아 있다).
  ///
  /// 교체가 정원을 넘으면 마지막 교체가 후보 맨 앞으로 밀려난다. 순서가 곧
  /// 역할이라 막지 않고 민다. 받을 자리가 없으면(후보까지 가득) null 이다.
  SimTeam? insertIntoSquadList({
    required SimTeam team,
    required SimPlayer player,
    required bool toReserve,
    required int index,
  }) {
    final target = toReserve ? team.reserves : team.bench;
    final current = target.indexWhere((p) => p.id == player.id);
    var at = index.clamp(0, target.length);
    if (current >= 0 && current < at) at -= 1;
    if (current == at) return team;

    final vacated = _slotCodesOf(team, player.id);
    final slots = Map<String, SimPlayer>.from(team.slots)
      ..removeWhere((_, p) => p.id == player.id);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements)
      ..removeWhere((code, _) => !slots.containsKey(code));
    final bench = List<SimPlayer>.from(team.bench)
      ..removeWhere((p) => p.id == player.id);
    final reserves = List<SimPlayer>.from(team.reserves)
      ..removeWhere((p) => p.id == player.id);

    if (toReserve) {
      if (reserves.length >= kReserveCapacity) return null;
      reserves.insert(at.clamp(0, reserves.length), player);
    } else {
      bench.insert(at.clamp(0, bench.length), player);
      if (bench.length > kBenchCapacity) {
        if (reserves.length >= kReserveCapacity) return null;
        reserves.insert(0, bench.removeLast());
      }
    }

    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterVacating(team, vacated),
      bench: bench,
      reserves: reserves,
    );
  }

  SimTeam removePlayer(SimTeam team, int playerId) {
    final vacated = _slotCodesOf(team, playerId);
    final slots = Map<String, SimPlayer>.from(team.slots)
      ..removeWhere((_, player) => player.id == playerId);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements)
      ..removeWhere((code, _) => !slots.containsKey(code));
    final bench = List<SimPlayer>.from(team.bench)
      ..removeWhere((player) => player.id == playerId);
    final reserves = List<SimPlayer>.from(team.reserves)
      ..removeWhere((player) => player.id == playerId);
    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterVacating(team, vacated),
      bench: bench,
      reserves: reserves,
    );
  }

  /// 프로필 이미지 출처 시즌을 바꾼다. [profileSpid] 가 null 이면 원래 카드 이미지로 되돌린다.
  /// 자리(선발 슬롯/교체 순서)는 그대로 둔다.
  SimTeam setProfileSpid(SimTeam team, int playerId, int? profileSpid) {
    SimPlayer applied(SimPlayer player) => player.copyWith(
      profileSpid: profileSpid,
      clearProfileSpid: profileSpid == null,
    );

    final slots = Map<String, SimPlayer>.from(team.slots);
    for (final entry in slots.entries.toList(growable: false)) {
      if (entry.value.id == playerId) {
        slots[entry.key] = applied(entry.value);
        return team.copyWith(slots: slots);
      }
    }

    final bench = List<SimPlayer>.from(team.bench);
    final benchIndex = bench.indexWhere((player) => player.id == playerId);
    if (benchIndex >= 0) {
      bench[benchIndex] = applied(bench[benchIndex]);
      return team.copyWith(bench: bench);
    }

    final reserves = List<SimPlayer>.from(team.reserves);
    final reserveIndex = reserves.indexWhere((player) => player.id == playerId);
    if (reserveIndex >= 0) {
      reserves[reserveIndex] = applied(reserves[reserveIndex]);
      return team.copyWith(reserves: reserves);
    }
    return team;
  }

  SimTeam setEnhancement(SimTeam team, int playerId, int enhancement) {
    final slots = Map<String, SimPlayer>.from(team.slots);
    final bench = List<SimPlayer>.from(team.bench);
    final reserves = List<SimPlayer>.from(team.reserves);

    for (final entry in slots.entries.toList(growable: false)) {
      if (entry.value.id == playerId) {
        slots[entry.key] = entry.value.copyWith(enhancement: enhancement);
        return team.copyWith(slots: slots);
      }
    }

    final benchIndex = bench.indexWhere((player) => player.id == playerId);
    if (benchIndex >= 0) {
      bench[benchIndex] = bench[benchIndex].copyWith(enhancement: enhancement);
      return team.copyWith(bench: bench);
    }

    final reserveIndex = reserves.indexWhere((player) => player.id == playerId);
    if (reserveIndex >= 0) {
      reserves[reserveIndex] = reserves[reserveIndex].copyWith(
        enhancement: enhancement,
      );
    }
    return team.copyWith(reserves: reserves);
  }

  /// 8강에서 추가로 넣는 신규 특성을 바꾼다. [traitId] 가 null 이면 해제한다.
  ///
  /// 강화단계를 보지 않는다. 8강 아래로 내려도 값은 남기고 화면에서만 감추는
  /// 것이 이 기능의 약속이라, 저장 여부를 여기서 판단하지 않는다.
  SimTeam setAddedTraitId(SimTeam team, int playerId, int? traitId) {
    SimPlayer applied(SimPlayer player) => player.copyWith(
      addedTraitId: traitId,
      clearAddedTraitId: traitId == null,
    );

    final slots = Map<String, SimPlayer>.from(team.slots);
    for (final entry in slots.entries.toList(growable: false)) {
      if (entry.value.id == playerId) {
        slots[entry.key] = applied(entry.value);
        return team.copyWith(slots: slots);
      }
    }

    final bench = List<SimPlayer>.from(team.bench);
    final benchIndex = bench.indexWhere((player) => player.id == playerId);
    if (benchIndex >= 0) {
      bench[benchIndex] = applied(bench[benchIndex]);
      return team.copyWith(bench: bench);
    }

    final reserves = List<SimPlayer>.from(team.reserves);
    final reserveIndex = reserves.indexWhere((player) => player.id == playerId);
    if (reserveIndex >= 0) {
      reserves[reserveIndex] = applied(reserves[reserveIndex]);
      return team.copyWith(reserves: reserves);
    }
    return team;
  }

  /// 이 선수가 받을 소속/관계 컬러를 직접 고른다. null 이면 자동으로 되돌린다.
  ///
  /// 강화컬러는 받지 않는다. 물결은 강화단계가 정하는 것이라 고를 값이 없다.
  SimTeam setPickedTeamColors(
    SimTeam team,
    int playerId, {
    required int? affiliationColorId,
    required int? relationshipColorId,
  }) {
    SimPlayer applied(SimPlayer player) => player.copyWith(
      pickedAffiliationColorId: affiliationColorId,
      clearPickedAffiliationColorId: affiliationColorId == null,
      pickedRelationshipColorId: relationshipColorId,
      clearPickedRelationshipColorId: relationshipColorId == null,
    );

    final slots = Map<String, SimPlayer>.from(team.slots);
    for (final entry in slots.entries.toList(growable: false)) {
      if (entry.value.id == playerId) {
        slots[entry.key] = applied(entry.value);
        return team.copyWith(slots: slots);
      }
    }

    final bench = List<SimPlayer>.from(team.bench);
    final benchIndex = bench.indexWhere((player) => player.id == playerId);
    if (benchIndex >= 0) {
      bench[benchIndex] = applied(bench[benchIndex]);
      return team.copyWith(bench: bench);
    }

    final reserves = List<SimPlayer>.from(team.reserves);
    final reserveIndex = reserves.indexWhere((player) => player.id == playerId);
    if (reserveIndex >= 0) {
      reserves[reserveIndex] = applied(reserves[reserveIndex]);
      return team.copyWith(reserves: reserves);
    }
    return team;
  }

  /// [oldPlayerId] 자리에 [newPlayer] 를 끼워 넣는다(선발/교체/후보 위치와
  /// 슬롯 코드·배치 유지). 시즌 교체처럼 선수 정체성(id/spid)이 통째로 바뀔 때 쓴다.
  ///
  /// 새 시즌 선수가 이미 팀 어딘가에 있으면 중복 배치를 막기 위해 기존 것을 걷어낸다.
  SimTeam replacePlayer(SimTeam team, int oldPlayerId, SimPlayer newPlayer) {
    String? slotCode;
    for (final entry in team.slots.entries) {
      if (entry.value.id == oldPlayerId) {
        slotCode = entry.key;
        break;
      }
    }
    final wasBench = team.bench.any((p) => p.id == oldPlayerId);
    final wasReserve = team.reserves.any((p) => p.id == oldPlayerId);
    if (slotCode == null && !wasBench && !wasReserve) return team;

    // 새 선수가 이미 다른 선발 자리에 서 있었다면 그 자리는 중복 배치를 걷어내며
    // 비게 된다. 들어갈 자리([slotCode])는 곧 채워지므로 제외한다.
    final vacatedByClash = [
      for (final entry in team.slots.entries)
        if (entry.value.id == newPlayer.id && entry.key != slotCode) entry.key,
    ];

    bool clashes(SimPlayer p) => p.id == oldPlayerId || p.id == newPlayer.id;
    final slots = Map<String, SimPlayer>.from(team.slots)
      ..removeWhere((_, p) => clashes(p));
    final bench = List<SimPlayer>.from(team.bench)..removeWhere(clashes);
    final reserves = List<SimPlayer>.from(team.reserves)..removeWhere(clashes);
    final placements = Map<String, PitchPlacement>.from(team.slotPlacements);

    if (slotCode != null) {
      slots[slotCode] = newPlayer;
    } else if (wasBench) {
      bench.add(newPlayer);
    } else {
      reserves.add(newPlayer);
    }
    placements.removeWhere((code, _) => !slots.containsKey(code));

    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterVacating(team, vacatedByClash),
      bench: bench,
      reserves: reserves,
    );
  }

  /// 배치된 선수의 위치는 그대로 둔 채 슬롯 코드(포지션)만 바꾼다.
  /// (예: CB ↔ SW. 좌표/배치는 유지하고 라벨·오버롤 계산만 달라진다.)
  SimTeam changeSlotCode(SimTeam team, String fromCode, String toCode) {
    if (fromCode == toCode) return team;
    final slots = Map<String, SimPlayer>.from(team.slots);
    final player = slots.remove(fromCode);
    if (player == null || slots.containsKey(toCode)) return team;
    slots[toCode] = player;

    final placements = Map<String, PitchPlacement>.from(team.slotPlacements);
    final placement = placements.remove(fromCode);
    if (placement != null) placements[toCode] = placement;

    // 바꿔 갈 코드가 점선 자리였다면 그 점선을 떠나온 코드로 옮긴다(자리 교환).
    // 그러지 않으면 점선 하나가 사라져 피치의 자리가 10개로 줄어든다.
    var placeholders = team.placeholders;
    if (placeholders.containsKey(toCode)) {
      placeholders = Map<String, PitchPlacement?>.from(placeholders)
        ..remove(toCode);
      if (kPositionCenters[fromCode] != null) {
        placeholders[fromCode] = placement;
      }
    }

    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: placeholders,
    );
  }

  SimTeam addPlayer(SimTeam team, SimPlayer player, {String? slotCode}) {
    final slots = Map<String, SimPlayer>.from(team.slots);
    final bench = List<SimPlayer>.from(team.bench);
    if (slotCode == null) {
      bench.add(player);
      return team.copyWith(slots: slots, bench: bench);
    }

    slots[slotCode] = player;
    // 그 자리의 점선 카드를 사용자가 옮겨뒀다면 선수도 그 위치에 그려지도록
    // 커스텀 배치를 물려받는다.
    final placeholderPlacement = team.placeholders[slotCode];
    var placements = team.slotPlacements;
    if (placeholderPlacement != null) {
      placements = Map<String, PitchPlacement>.from(placements)
        ..[slotCode] = placeholderPlacement;
    }

    final center = kPositionCenters[slotCode];
    final landing =
        placeholderPlacement ??
        (center == null
            ? const PitchPlacement(x: 0.5, y: 0.5)
            : PitchPlacement(x: center.x, y: center.y));
    return team.copyWith(
      slots: slots,
      slotPlacements: placements,
      placeholders: _placeholdersAfterLanding(
        team: team,
        toCode: slotCode,
        landing: landing,
        vacatedCode: null,
        vacatedPlacement: null,
        addsNewStarter: true,
      ),
      bench: bench,
    );
  }

  /// 빈 슬롯(점선 카드)을 [fromCode] 에서 [toCode] 로 옮긴다.
  ///
  /// 같은 코드로 옮기면 배치(좌표)만 갱신한다. 대상 코드가 선수나 다른
  /// 빈 슬롯으로 이미 차 있으면 변화 없이 그대로 둔다.
  SimTeam movePlaceholder({
    required SimTeam team,
    required String fromCode,
    required String toCode,
    required PitchPlacement placement,
  }) {
    if (!team.placeholders.containsKey(fromCode)) return team;
    if (toCode != fromCode &&
        (team.slots.containsKey(toCode) ||
            team.placeholders.containsKey(toCode))) {
      return team;
    }

    final placeholders = Map<String, PitchPlacement?>.from(team.placeholders)
      ..remove(fromCode);
    placeholders[toCode] = placement;
    return team.copyWith(placeholders: placeholders);
  }

  SimTeam addToReserve(SimTeam team, SimPlayer player) {
    final reserves = List<SimPlayer>.from(team.reserves)..add(player);
    return team.copyWith(reserves: reserves);
  }

  /// 프리셋 포메이션을 팀에 적용한다.
  ///
  /// 이미 배치된 선수는 새 포메이션에서 위치상 가장 가까운 자리로 옮겨(공간 배치를
  /// 보존) 스쿼드 구성을 유지하고, 남는 자리는 점선(빈 슬롯)이 된다. 드래그로
  /// 잡아둔 커스텀 좌표는 프리셋의 깔끔한 좌표로 초기화된다.
  ///
  /// GK 자리 선수는 GK 로 유지하고, 필드 선수는 필드 자리끼리만 재배치한다.
  /// 자리를 얻지 못한 필드 선수(예: 골키퍼 없이 필드 11명)는 교체로 내려간다.
  SimTeam applyFormation(SimTeam team, FormationPreset preset) {
    final codes = preset.codes;
    PitchPlacement? overrideOf(String code) {
      final o = preset.overrides[code];
      return o == null ? null : PitchPlacement(x: o.x, y: o.y);
    }

    final newSlots = <String, SimPlayer>{};
    final newPlacements = <String, PitchPlacement>{};
    final usedCodes = <String>{};
    final assignedIds = <int>{};

    void assign(String code, SimPlayer player) {
      newSlots[code] = player;
      usedCodes.add(code);
      assignedIds.add(player.id);
      final placement = overrideOf(code);
      if (placement != null) newPlacements[code] = placement;
    }

    // GK 는 따로 처리: 기존 GK 선수는 GK 로 유지.
    final gk = team.slots['GK'];
    if (gk != null && codes.contains('GK')) {
      assign('GK', gk);
    }

    // 필드 선수 → 필드 자리: (선수 현재 위치, 자리 중심) 거리로 최근접 그리디 배치.
    final fieldCodes = codes.where((code) => code != 'GK').toList();
    final pairs = <({String fromCode, String toCode, double dist})>[];
    for (final entry in team.slots.entries) {
      if (entry.key == 'GK') continue;
      final placement = team.slotPlacements[entry.key];
      final center = kPositionCenters[entry.key];
      final fx = placement?.x ?? center?.x ?? 0.5;
      final fy = placement?.y ?? center?.y ?? 0.5;
      for (final toCode in fieldCodes) {
        final target = kPositionCenters[toCode]!;
        final dx = fx - target.x;
        final dy = fy - target.y;
        pairs.add((
          fromCode: entry.key,
          toCode: toCode,
          dist: dx * dx + dy * dy,
        ));
      }
    }
    pairs.sort((a, b) => a.dist.compareTo(b.dist));
    for (final pair in pairs) {
      final player = team.slots[pair.fromCode]!;
      if (assignedIds.contains(player.id) || usedCodes.contains(pair.toCode)) {
        continue;
      }
      assign(pair.toCode, player);
    }

    // 자리를 얻지 못한 필드 선수는 교체로 내린다. (최대 1명)
    final bench = List<SimPlayer>.from(team.bench);
    for (final entry in team.slots.entries) {
      if (entry.key == 'GK') continue;
      if (!assignedIds.contains(entry.value.id)) bench.add(entry.value);
    }

    final placeholders = <String, PitchPlacement?>{
      for (final code in codes)
        if (!usedCodes.contains(code)) code: overrideOf(code),
    };

    return team.copyWith(
      slots: newSlots,
      slotPlacements: newPlacements,
      placeholders: placeholders,
      bench: bench,
    );
  }
}
