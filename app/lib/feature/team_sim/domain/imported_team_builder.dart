import '../../search/models/player_search_model.dart';
import '../models/formation.dart';
import '../models/sim_player.dart';
import '../models/squad_import_candidate.dart';
import 'team_color_application_service.dart';
import 'team_sim_constants.dart';

/// 가져온 스쿼드 후보를 팀 시뮬 선발·교체로 옮긴 결과.
class ImportedLineup {
  final Map<String, SimPlayer> slots;
  final List<SimPlayer> bench;

  /// 우리 DB 에 없어(신규·숨김 카드) 빠진 선수 수.
  final int missingCount;

  const ImportedLineup({
    required this.slots,
    required this.bench,
    required this.missingCount,
  });

  String get formationName => deriveFormationName(slots.keys);
}

/// 넥슨 강화 단계를 시뮬 강화 단계로. 범위 밖(0 = 알 수 없음)이면 1강.
int simEnhancementOf(int grade) =>
    grade >= 1 && grade <= kMaxEnhancement ? grade : 1;

/// 후보 하나와 spid 로 조회한 선수 카드로 팀을 채운다.
///
/// 포지션은 경기에 선 자리 그대로 쓴다. 팀 시뮬은 슬롯이 포지션 코드 맵이라
/// 감독모드처럼 프리셋에 없는 배치도 그대로 들어간다.
ImportedLineup buildImportedLineup(
  SquadImportCandidate candidate,
  Map<int, PlayerSearchItem> cardsBySpid,
) {
  var missing = 0;
  final slots = <String, SimPlayer>{};
  for (final starter in candidate.starters) {
    final card = cardsBySpid[starter.spid];
    if (card == null || slots.containsKey(starter.position)) {
      missing++;
      continue;
    }
    slots[starter.position] = SimPlayer.fromSearchItem(
      card,
    ).copyWith(enhancement: simEnhancementOf(starter.grade));
  }

  final bench = <SimPlayer>[];
  for (final sub in candidate.subs) {
    final card = cardsBySpid[sub.spid];
    if (card == null) {
      missing++;
      continue;
    }
    if (bench.length >= kBenchCapacity) break;
    bench.add(
      SimPlayer.fromSearchItem(
        card,
      ).copyWith(enhancement: simEnhancementOf(sub.grade)),
    );
  }

  return ImportedLineup(slots: slots, bench: bench, missingCount: missing);
}

/// 소속컬러 이름과 구단 이름이 다른 경우의 별칭(소속컬러 → 구단).
const Map<String, String> kAffiliationClubNameAliases = {'울산 현대': '울산 HD FC'};

/// 가져온 팀의 엠블럼으로 쓸 구단 id.
///
/// [affiliation] 은 적용 중인 소속컬러(팀컬러 시트 순서 = 단계·인원 높은 순)다.
/// 맨 위부터 보며 구단과 이름이 이어지는 첫 컬러를 고른다. 국가·특수 컬러
/// (TOTY, ICON 등)는 넥슨 엠블럼이 없어 건너뛴다. 이어지는 게 없으면 null.
int? importedTeamCrestClubId(
  List<TeamAppliedColor> affiliation,
  Map<String, int> clubIdByName,
) {
  for (final color in affiliation) {
    final name = kAffiliationClubNameAliases[color.name] ?? color.name;
    final clubId = clubIdByName[name];
    if (clubId != null) return clubId;
  }
  return null;
}
