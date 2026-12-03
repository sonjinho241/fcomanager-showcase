/// 계정에 저장하는 스쿼드의 직렬화 규칙.
///
/// 서버에는 **참조만** 올린다. 능력치·팀컬러·시즌 이미지는 서버가 이미 들고 있으므로
/// 계정 저장소에 복사하지 않고, 불러올 때 `POST /players/lookup` 으로 되살린다.
/// 이 경계 덕분에 팀 하나가 50KB 가 아니라 2~3KB 로 끝난다.
///
/// 기기 로컬(`teams.json`)은 지금처럼 선수 정보를 통째로 담은 캐시로 남는다.
/// 그래야 네트워크가 없어도 팀 화면이 그대로 뜬다.
///
/// 키가 한 글자인 것도 같은 이유다. 팀 하나가 최대 38명이고 계정당 20팀이라
/// 키 이름이 곧 저장 용량이 된다. 서버의 `squads/policy.py` 와 같은 형식이다.
library;

import '../models/sim_player.dart';
import '../models/sim_team.dart';
import 'team_sim_constants.dart';

/// 멤버가 속한 자리. 서버 `squads/policy.py` 의 GROUP_* 와 같은 값이다.
const int kSquadGroupStarter = 0;
const int kSquadGroupBench = 1;
const int kSquadGroupReserve = 2;

/// 선수를 찾지 못했을 때 자리를 지키는 대역 카드의 id.
///
/// spid 를 음수로 뒤집어 쓴다. 0 을 쓰면 못 찾은 선수끼리 같은 id 가 되어 서로
/// 같은 선수로 취급되고, 실제 `players.id` 와 겹치지도 않아야 한다.
int placeholderPlayerId(int spid) => -spid;

/// [id] 가 서버에서 온 진짜 선수인지. 음수는 위 대역 카드다.
bool isPlaceholderPlayerId(int id) => id <= 0;

/// [team] 을 서버에 올릴 참조 페이로드로 바꾼다.
///
/// 사용자가 손으로 만든 상태만 담는다 — 어떤 카드를(spid) 몇 강으로(e) 어느 자리에
/// (g/p/x/y/o) 뒀는가, 그리고 빈 자리를 어디로 옮겼는가(formation).
Map<String, dynamic> encodeSquad(SimTeam team) {
  final members = <Map<String, dynamic>>[];

  for (final entry in team.slots.entries) {
    final player = entry.value;
    final placement = team.slotPlacements[entry.key];
    members.add({
      's': player.spid,
      'e': player.enhancement,
      'g': kSquadGroupStarter,
      'p': entry.key,
      if (placement != null) 'x': placement.x,
      if (placement != null) 'y': placement.y,
      ..._addedTrait(player),
      ..._profileImage(player),
      ..._fallbackLabel(player),
    });
  }

  for (var i = 0; i < team.bench.length; i++) {
    members.add(_listMember(team.bench[i], kSquadGroupBench, i));
  }
  for (var i = 0; i < team.reserves.length; i++) {
    members.add(_listMember(team.reserves[i], kSquadGroupReserve, i));
  }

  return {
    'name': team.name,
    'crest_club_id': team.crestClubId,
    'crest_team_color_id': team.crestTeamColorId,
    'cached_value': team.cachedValue,
    'formation': {
      'placeholders': {
        for (final entry in team.visiblePlaceholders.entries)
          entry.key: entry.value?.toJson(),
      },
    },
    'members': members,
  };
}

Map<String, dynamic> _listMember(SimPlayer player, int group, int order) {
  return {
    's': player.spid,
    'e': player.enhancement,
    'g': group,
    'o': order,
    ..._addedTrait(player),
    ..._profileImage(player),
    ..._fallbackLabel(player),
  };
}

/// 8강에서 추가로 넣은 신규 특성 id. 사용자가 고른 값이라 서버가 만들어낼 수 없다.
///
/// 강화단계가 8강 아래여도 그대로 올린다. 화면에서만 감추는 값이므로 여기서
/// 떨어뜨리면 기기를 옮길 때 고른 값이 사라진다.
Map<String, dynamic> _addedTrait(SimPlayer player) {
  final traitId = player.addedTraitId;
  if (traitId == null || traitId <= 0) return const {};
  return {'t': traitId};
}

/// 프로필 이미지를 다른 시즌 컷으로 바꿔 둔 경우 그 출처 spid.
/// 사용자가 손으로 고른 상태라 서버가 다시 만들어낼 수 없어 함께 올린다.
Map<String, dynamic> _profileImage(SimPlayer player) {
  final profileSpid = player.profileSpid;
  if (profileSpid == null || profileSpid == player.spid) return const {};
  return {'f': profileSpid};
}

/// 선수 조회가 실패했을 때 빈칸 대신 회색 카드를 그리기 위한 최소 표시값.
Map<String, dynamic> _fallbackLabel(SimPlayer player) {
  return {'n': player.name, 'v': player.baseOvr};
}

/// 서버 응답 한 건을 [SimTeam] 으로 되돌린다.
///
/// [playersBySpid] 는 `POST /players/lookup` 으로 받아 온 카드다. 거기 없는 spid 는
/// 버리지 않고 이름·오버롤만 남은 대역 카드로 채운다 — 선수 데이터가 잠깐 비었다고
/// 사용자가 짜 둔 자리를 지울 이유는 없다.
SimTeam decodeSquad(
  Map<String, dynamic> json,
  Map<int, SimPlayer> playersBySpid,
) {
  final slots = <String, SimPlayer>{};
  final slotPlacements = <String, PitchPlacement>{};
  final bench = <_OrderedMember>[];
  final reserves = <_OrderedMember>[];

  final rawMembers = json['members'];
  if (rawMembers is List) {
    for (final raw in rawMembers) {
      if (raw is! Map) continue;
      final member = raw.cast<String, dynamic>();

      final spid = _asInt(member['s']);
      if (spid == null || spid <= 0) continue;

      final player = _resolvePlayer(member, spid, playersBySpid);
      final group = _asInt(member['g']) ?? kSquadGroupReserve;

      if (group == kSquadGroupStarter) {
        final code = member['p'];
        // 자리 코드가 없거나 이미 찬 선발은 피치에 세울 수 없다. 서버가 같은
        // 규칙으로 교체 자리로 내리므로, 여기서도 버리지 않고 같이 내린다.
        if (code is! String || code.isEmpty || slots.containsKey(code)) {
          bench.add(_OrderedMember(player, bench.length));
          continue;
        }
        slots[code] = player;
        final x = _asDouble(member['x']);
        final y = _asDouble(member['y']);
        if (x != null && y != null) {
          slotPlacements[code] = PitchPlacement(x: x, y: y);
        }
      } else if (group == kSquadGroupBench) {
        bench.add(_OrderedMember(player, _asInt(member['o']) ?? bench.length));
      } else {
        reserves.add(
          _OrderedMember(player, _asInt(member['o']) ?? reserves.length),
        );
      }
    }
  }

  return SimTeam(
    id: json['client_id']?.toString() ?? '',
    name: json['name']?.toString() ?? '내 팀',
    crestClubId: _asInt(json['crest_club_id']),
    crestTeamColorId: _asInt(json['crest_team_color_id']),
    slots: slots,
    slotPlacements: slotPlacements,
    placeholders: _decodePlaceholders(json['formation']),
    bench: _sorted(bench, kBenchCapacity),
    reserves: _sorted(reserves, kReserveCapacity),
    cachedValue: _asInt(json['cached_value']) ?? 0,
    updatedAt:
        DateTime.tryParse(json['updated_at']?.toString() ?? '')?.toLocal() ??
        DateTime.now(),
  );
}

SimPlayer _resolvePlayer(
  Map<String, dynamic> member,
  int spid,
  Map<int, SimPlayer> playersBySpid,
) {
  final enhancement = (_asInt(member['e']) ?? 1).clamp(1, 13);
  final rawProfileSpid = _asInt(member['f']);
  final profileSpid =
      rawProfileSpid != null && rawProfileSpid > 0 && rawProfileSpid != spid
      ? rawProfileSpid
      : null;
  final rawTraitId = _asInt(member['t']);
  final addedTraitId = rawTraitId != null && rawTraitId > 0 ? rawTraitId : null;
  final found = playersBySpid[spid];
  if (found != null) {
    return found.copyWith(
      enhancement: enhancement,
      profileSpid: profileSpid,
      clearProfileSpid: profileSpid == null,
      addedTraitId: addedTraitId,
      clearAddedTraitId: addedTraitId == null,
    );
  }

  // 서버에서 카드를 못 찾은 경우. 이름과 오버롤만 있는 대역 카드로 자리를 지킨다.
  return SimPlayer(
    id: placeholderPlayerId(spid),
    spid: spid,
    name: member['n']?.toString() ?? '알 수 없는 선수',
    mainPosition: member['p']?.toString() ?? '',
    subPositions: const [],
    baseOvr: _asInt(member['v']) ?? 0,
    pay: 0,
    enhancement: enhancement,
    profileSpid: profileSpid,
    addedTraitId: addedTraitId,
  );
}

Map<String, PitchPlacement?> _decodePlaceholders(dynamic formation) {
  if (formation is! Map) return SimTeam.defaultPlaceholders();
  final raw = formation['placeholders'];
  if (raw is! Map) return SimTeam.defaultPlaceholders();

  final placeholders = <String, PitchPlacement?>{};
  raw.forEach((key, value) {
    placeholders['$key'] = value is Map
        ? PitchPlacement.fromJson(value.cast<String, dynamic>())
        : null;
  });
  return placeholders;
}

List<SimPlayer> _sorted(List<_OrderedMember> members, int capacity) {
  final sorted = [...members]..sort((a, b) => a.order.compareTo(b.order));
  return [for (final member in sorted.take(capacity)) member.player];
}

class _OrderedMember {
  const _OrderedMember(this.player, this.order);

  final SimPlayer player;
  final int order;
}

int? _asInt(dynamic value) {
  if (value is int) return value;
  if (value is num) return value.toInt();
  if (value is String) return int.tryParse(value);
  return null;
}

double? _asDouble(dynamic value) {
  final number = value is num ? value.toDouble() : null;
  if (number == null || !number.isFinite) return null;
  return number.clamp(0.0, 1.0).toDouble();
}

/// [teams] 를 복원하는 데 필요한 spid 전부. `POST /players/lookup` 에 넣는다.
Set<int> spidsToHydrate(Iterable<Map<String, dynamic>> squads) {
  final spids = <int>{};
  for (final squad in squads) {
    final members = squad['members'];
    if (members is! List) continue;
    for (final raw in members) {
      if (raw is! Map) continue;
      final spid = _asInt(raw['s']);
      if (spid != null && spid > 0) spids.add(spid);
    }
  }
  return spids;
}
