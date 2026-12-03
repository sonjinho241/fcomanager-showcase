// lib/core/theme/app_colors.dart
//
// 앱 전역 "의미 기반(semantic)" 색상 토큰.
// 화면의 크롬(배경·표면·텍스트·구분선·강조)을 이 토큰으로만 칠하면
// 라이트/다크 전환이 자동으로 동작한다.
//
// 위젯에서는 `context.colors.textPrimary` 처럼 BuildContext 확장으로 접근한다.
//
// ※ 데이터/의미 색상(팀컬러, 능력치 등급, 페이 배지, 소셜 브랜드색 등)은
//   여기에 넣지 않는다. 그건 라이트/다크 무관하게 동일해야 하므로 각 자리에 둔다.

import 'package:flutter/material.dart';

@immutable
class AppColors extends ThemeExtension<AppColors> {
  const AppColors({
    required this.background,
    required this.canvas,
    required this.canvasSoft,
    required this.surface,
    required this.surfaceAlt,
    required this.surfaceVariant,
    required this.surfaceMuted,
    required this.bottomNavSurface,
    required this.textPrimary,
    required this.textSecondary,
    required this.textTertiary,
    required this.divider,
    required this.brand,
    required this.brandStrong,
    required this.brandSoft,
    required this.brandPanel,
    required this.primaryAction,
    required this.onBrandSoft,
    required this.selectedFill,
    required this.onSelectedFill,
    required this.danger,
    required this.dangerSoft,
    required this.onDangerSoft,
    required this.success,
    required this.notice,
    required this.noticeSoft,
    required this.toolStats,
    required this.toolTraits,
    required this.toolFee,
    required this.toolPackSim,
    required this.onBrand,
    required this.link,
    required this.snackSurface,
    required this.onSnack,
    required this.avatarTones,
  });

  /// 화면 기본 배경 (Scaffold).
  final Color background;

  /// 카드가 얹히는 화면 바닥. 항상 [surface]보다 어둡거나 같아 카드가 위로 뜬다.
  /// 라이트는 옅은 회색, 다크는 가장 어두운 단계다.
  /// (다크에서 [surfaceVariant]는 [surface]보다 밝아 이 자리에 쓸 수 없다.)
  final Color canvas;

  /// [canvas]의 한 단계 옅은 바닥. 카드가 넓게 깔려 회색 면적이 커지는 화면
  /// (선수 디테일 등)에서 바닥이 무거워 보이지 않게 쓴다. 라이트는
  /// [bottomNavSurface]와 같은 톤, 다크는 [canvas]와 같다(다크에서 바닥을
  /// 밝히면 카드가 오히려 가라앉는다).
  final Color canvasSoft;

  /// 카드/앱바/시트 등 위로 올라온 표면.
  final Color surface;

  /// 살짝 구분되는 보조 표면 (하단 네비 바 등).
  final Color surfaceAlt;

  /// 옅은 회색 채움 (입력칸/태그/섹션 블록 배경, 떠 있는 하단 내비 바).
  final Color surfaceVariant;
  final Color surfaceMuted;

  /// 화면 바닥에 얹히는 표면 (홈 인기 패널·다크 액션 바 등). 라이트는
  /// [surfaceAlt], 다크는 배경에 묻히지 않도록 한 단계 밝은 [surfaceVariant]
  /// 값을 쓴다.
  ///
  /// 하단 내비 바는 배경 위에 알약으로 떠 있어 이 톤으로는 라이트에서 윤곽이
  /// 사라지므로 [surfaceVariant]를 쓴다.
  final Color bottomNavSurface;

  /// 본문 주요 텍스트.
  final Color textPrimary;

  /// 보조 텍스트.
  final Color textSecondary;

  /// 캡션/힌트 등 가장 옅은 텍스트.
  final Color textTertiary;

  /// 구분선/테두리.
  final Color divider;

  /// 강조(브랜드) 색.
  final Color brand;

  /// 진한 강조 색 (눌림/강조 텍스트).
  final Color brandStrong;

  /// 강조색 틴트 배경 (선택 칩/배너 배경).
  final Color brandSoft;

  /// 결과 패널처럼 넓은 면적을 브랜드색으로 채울 때. 위에 [onBrand]를 올린다.
  /// 다크는 [brand]를 그대로 쓰면 흰 글씨 대비가 모자라 한 단계 어둡다.
  final Color brandPanel;

  /// 검색·확인·로그인·추가처럼 흐름을 진행하는 주요 실행 버튼 배경.
  final Color primaryAction;

  /// [brandSoft] 틴트 위에 올라가는 글자/아이콘.
  /// 라이트는 진한 파랑, 다크는 밝은 파랑이다([brandStrong]은 다크 틴트 위에서 너무 어둡다).
  final Color onBrandSoft;

  /// 라디오·체크처럼 "고른 항목"의 면. 라이트는 [brandSoft]와 같은 브랜드 틴트,
  /// 다크는 슬레이트 톤이다 — 다크의 [brandSoft]는 배경에 가라앉아 선택이 읽히지
  /// 않는다. 위에는 [onSelectedFill]을 올린다.
  final Color selectedFill;

  /// [selectedFill] 위에 올라가는 글자/아이콘.
  final Color onSelectedFill;

  /// 위험/삭제/에러.
  final Color danger;

  /// [danger] 계열의 틴트 면. 짝이 되는 파랑 버튼과 같은 무게로 나란히 두는
  /// 버튼 배경(다른 클래스 다이얼로그의 비교하기).
  final Color dangerSoft;

  /// [dangerSoft] 틴트 위에 올라가는 글자/아이콘.
  final Color onDangerSoft;

  /// 성공/완료 (등록·저장·접수 완료 알림).
  final Color success;

  /// 안내/주의 (오류·오프라인 상태 배지의 아이콘). "실패"보다 부드러운 앰버.
  final Color notice;

  /// 안내/주의 틴트 배경 (상태 배지의 원형 배경).
  final Color noticeSoft;

  /// 홈 도구 카드(스쿼드 통계·특성 도우미·수수료 계산기·현질 도우미)의 아이콘 타일 색.
  /// 세 카드는 면을 중립 [surfaceVariant]로 두고 이 작은 타일에서만 갈린다.
  /// 면까지 색으로 칠하면 색이 상태가 아니라 장식이 되고 파랑=브랜드/선택이라는
  /// 기존 의미도 흐려진다. 위에는 [onBrand]를 올린다.
  final Color toolStats;
  final Color toolTraits;
  final Color toolFee;
  final Color toolPackSim;

  /// 유색 배경 위에 올라가는 텍스트/아이콘 (보통 흰색).
  final Color onBrand;

  /// 하이퍼링크 텍스트 (탭하면 이동하는 링크). 전형적인 링크 블루.
  final Color link;

  /// 하단 알림(AppSnack) 바닥. 두 테마 모두 진한 회색이고, 다크는 앱 배경에
  /// 묻히지 않도록 한 단계 밝다. 표면 토큰과 달리 배경보다 어두울 수 있다.
  final Color snackSurface;

  /// [snackSurface] 위에 올라가는 텍스트 (흰색 고정).
  final Color onSnack;

  /// 사진 없는 기본 프로필의 색 짝. 계정 고유 색이 아니라 한 화면(스레드)
  /// 안에서 등장한 순서대로 돌려 쓴다([UserAvatar]). 바탕은 연한 틴트,
  /// 실루엣은 같은 계열의 진한 색이라 면적이 커도 원색 도배가 되지 않는다.
  final List<AvatarTone> avatarTones;

  static const Color _primaryActionBlue = Color(0xFF6694E6);

  static const AppColors light = AppColors(
    background: Color(0xFFFFFFFF),
    canvas: Color(0xFFF1F4F8),
    canvasSoft: Color(0xFFF8FAFC),
    surface: Color(0xFFFFFFFF),
    surfaceAlt: Color(0xFFF8FAFC),
    surfaceVariant: Color(0xFFF1F4F8),
    surfaceMuted: Color(0xFFE6E9EC),
    bottomNavSurface: Color(0xFFF8FAFC),
    textPrimary: Color(0xFF111111),
    textSecondary: Color(0xFF6B7280),
    textTertiary: Color(0xFF9CA3AF),
    divider: Color(0xFFE5E7EB),
    brand: Color(0xFF5996EB),
    brandStrong: Color(0xFF2F6BC4),
    brandSoft: Color(0xFFE7F0FC),
    brandPanel: Color(0xFF4E88DA),
    primaryAction: _primaryActionBlue,
    onBrandSoft: Color(0xFF2F6BC4),
    selectedFill: Color(0xFFE7F0FC),
    onSelectedFill: Color(0xFF2F6BC4),
    danger: Color(0xFFE2574C),
    dangerSoft: Color(0xFFFCEAE8),
    onDangerSoft: Color(0xFFC8483D),
    success: Color(0xFF15B76E),
    notice: Color(0xFFE39B2E),
    noticeSoft: Color(0xFFFDEFD3),
    toolStats: Color(0xFF5996EB),
    toolTraits: Color(0xFF7F77DD),
    toolFee: Color(0xFF1D9E75),
    toolPackSim: Color(0xFFE08A3C),
    onBrand: Color(0xFFFFFFFF),
    link: Color(0xFF1A73E8),
    snackSurface: Color(0xFF26282C),
    onSnack: Color(0xFFFFFFFF),
    avatarTones: [
      AvatarTone(Color(0xFFE7F0FC), Color(0xFF4E88DA)),
      AvatarTone(Color(0xFFEEEDFE), Color(0xFF7F77DD)),
      AvatarTone(Color(0xFFE1F5EE), Color(0xFF1D9E75)),
      AvatarTone(Color(0xFFFBEBDD), Color(0xFFD2782A)),
      AvatarTone(Color(0xFFFBEAF0), Color(0xFFD4537E)),
    ],
  );

  static const AppColors dark = AppColors(
    background: Color(0xFF121212),
    canvas: Color(0xFF121212),
    canvasSoft: Color(0xFF121212),
    surface: Color(0xFF1E1E1E),
    surfaceAlt: Color(0xFF181818),
    surfaceVariant: Color(0xFF2A2A2A),
    surfaceMuted: Color(0xFF2F343A),
    bottomNavSurface: Color(0xFF2A2A2A),
    textPrimary: Color(0xFFECECEC),
    textSecondary: Color(0xFFA8AEB6),
    textTertiary: Color(0xFF7C828A),
    divider: Color(0xFF2E2E2E),
    brand: Color(0xFF6BA3F0),
    brandStrong: Color(0xFF4A86D8),
    // 다크에서는 면이 아니라 글자가 채도를 갖는다(M3 primaryContainer 문법).
    // 면을 중간 명도로 올리면 배경 위에서 회색처럼 눌려 칙칙해진다.
    brandSoft: Color(0xFF17304F),
    brandPanel: _primaryActionBlue,
    primaryAction: _primaryActionBlue,
    // 어두운 틴트 위에서 색을 내는 쪽은 글자다. 밝고 선명한 하늘색.
    onBrandSoft: Color(0xFFC3DCFF),
    // 선택 면만은 브랜드 틴트에서 벗어난다. 다크의 brandSoft(#17304F)는 배경과
    // 명도가 붙어 "골랐다"가 안 읽히므로, 한 단계 띄운 슬레이트로 채운다.
    selectedFill: Color(0xFF36485B),
    onSelectedFill: Color(0xFFE5E2E1),
    danger: Color(0xFFEF6B61),
    dangerSoft: Color(0xFF3F2321),
    onDangerSoft: Color(0xFFFFB4AC),
    success: Color(0xFF34D399),
    notice: Color(0xFFE7B24D),
    noticeSoft: Color(0xFF382C15),
    toolStats: Color(0xFF6BA3F0),
    toolTraits: Color(0xFF8F86E8),
    toolFee: Color(0xFF34B98C),
    toolPackSim: Color(0xFFEC9C52),
    onBrand: Color(0xFFFFFFFF),
    link: Color(0xFF8AB4F8),
    snackSurface: Color(0xFF3B3E44),
    onSnack: Color(0xFFFFFFFF),
    avatarTones: [
      AvatarTone(Color(0xFF17304F), Color(0xFF8DB9F5)),
      AvatarTone(Color(0xFF2B2752), Color(0xFFAFA9EC)),
      AvatarTone(Color(0xFF123A2F), Color(0xFF5DCAA5)),
      AvatarTone(Color(0xFF40291A), Color(0xFFF0A868)),
      AvatarTone(Color(0xFF3F1F2C), Color(0xFFED93B1)),
    ],
  );

  @override
  AppColors copyWith({
    Color? background,
    Color? canvas,
    Color? canvasSoft,
    Color? surface,
    Color? surfaceAlt,
    Color? surfaceVariant,
    Color? surfaceMuted,
    Color? bottomNavSurface,
    Color? textPrimary,
    Color? textSecondary,
    Color? textTertiary,
    Color? divider,
    Color? brand,
    Color? brandStrong,
    Color? brandSoft,
    Color? brandPanel,
    Color? primaryAction,
    Color? onBrandSoft,
    Color? selectedFill,
    Color? onSelectedFill,
    Color? danger,
    Color? dangerSoft,
    Color? onDangerSoft,
    Color? success,
    Color? notice,
    Color? noticeSoft,
    Color? toolStats,
    Color? toolTraits,
    Color? toolFee,
    Color? toolPackSim,
    Color? onBrand,
    Color? link,
    Color? snackSurface,
    Color? onSnack,
    List<AvatarTone>? avatarTones,
  }) {
    return AppColors(
      background: background ?? this.background,
      canvas: canvas ?? this.canvas,
      canvasSoft: canvasSoft ?? this.canvasSoft,
      surface: surface ?? this.surface,
      surfaceAlt: surfaceAlt ?? this.surfaceAlt,
      surfaceVariant: surfaceVariant ?? this.surfaceVariant,
      surfaceMuted: surfaceMuted ?? this.surfaceMuted,
      bottomNavSurface: bottomNavSurface ?? this.bottomNavSurface,
      textPrimary: textPrimary ?? this.textPrimary,
      textSecondary: textSecondary ?? this.textSecondary,
      textTertiary: textTertiary ?? this.textTertiary,
      divider: divider ?? this.divider,
      brand: brand ?? this.brand,
      brandStrong: brandStrong ?? this.brandStrong,
      brandSoft: brandSoft ?? this.brandSoft,
      brandPanel: brandPanel ?? this.brandPanel,
      primaryAction: primaryAction ?? this.primaryAction,
      onBrandSoft: onBrandSoft ?? this.onBrandSoft,
      selectedFill: selectedFill ?? this.selectedFill,
      onSelectedFill: onSelectedFill ?? this.onSelectedFill,
      danger: danger ?? this.danger,
      dangerSoft: dangerSoft ?? this.dangerSoft,
      onDangerSoft: onDangerSoft ?? this.onDangerSoft,
      success: success ?? this.success,
      notice: notice ?? this.notice,
      noticeSoft: noticeSoft ?? this.noticeSoft,
      toolStats: toolStats ?? this.toolStats,
      toolTraits: toolTraits ?? this.toolTraits,
      toolFee: toolFee ?? this.toolFee,
      toolPackSim: toolPackSim ?? this.toolPackSim,
      onBrand: onBrand ?? this.onBrand,
      link: link ?? this.link,
      snackSurface: snackSurface ?? this.snackSurface,
      onSnack: onSnack ?? this.onSnack,
      avatarTones: avatarTones ?? this.avatarTones,
    );
  }

  @override
  AppColors lerp(ThemeExtension<AppColors>? other, double t) {
    if (other is! AppColors) return this;
    return AppColors(
      background: Color.lerp(background, other.background, t)!,
      canvas: Color.lerp(canvas, other.canvas, t)!,
      canvasSoft: Color.lerp(canvasSoft, other.canvasSoft, t)!,
      surface: Color.lerp(surface, other.surface, t)!,
      surfaceAlt: Color.lerp(surfaceAlt, other.surfaceAlt, t)!,
      surfaceVariant: Color.lerp(surfaceVariant, other.surfaceVariant, t)!,
      surfaceMuted: Color.lerp(surfaceMuted, other.surfaceMuted, t)!,
      bottomNavSurface: Color.lerp(
        bottomNavSurface,
        other.bottomNavSurface,
        t,
      )!,
      textPrimary: Color.lerp(textPrimary, other.textPrimary, t)!,
      textSecondary: Color.lerp(textSecondary, other.textSecondary, t)!,
      textTertiary: Color.lerp(textTertiary, other.textTertiary, t)!,
      divider: Color.lerp(divider, other.divider, t)!,
      brand: Color.lerp(brand, other.brand, t)!,
      brandStrong: Color.lerp(brandStrong, other.brandStrong, t)!,
      brandSoft: Color.lerp(brandSoft, other.brandSoft, t)!,
      brandPanel: Color.lerp(brandPanel, other.brandPanel, t)!,
      primaryAction: Color.lerp(primaryAction, other.primaryAction, t)!,
      onBrandSoft: Color.lerp(onBrandSoft, other.onBrandSoft, t)!,
      selectedFill: Color.lerp(selectedFill, other.selectedFill, t)!,
      onSelectedFill: Color.lerp(onSelectedFill, other.onSelectedFill, t)!,
      danger: Color.lerp(danger, other.danger, t)!,
      dangerSoft: Color.lerp(dangerSoft, other.dangerSoft, t)!,
      onDangerSoft: Color.lerp(onDangerSoft, other.onDangerSoft, t)!,
      success: Color.lerp(success, other.success, t)!,
      notice: Color.lerp(notice, other.notice, t)!,
      noticeSoft: Color.lerp(noticeSoft, other.noticeSoft, t)!,
      toolStats: Color.lerp(toolStats, other.toolStats, t)!,
      toolTraits: Color.lerp(toolTraits, other.toolTraits, t)!,
      toolFee: Color.lerp(toolFee, other.toolFee, t)!,
      toolPackSim: Color.lerp(toolPackSim, other.toolPackSim, t)!,
      onBrand: Color.lerp(onBrand, other.onBrand, t)!,
      link: Color.lerp(link, other.link, t)!,
      snackSurface: Color.lerp(snackSurface, other.snackSurface, t)!,
      onSnack: Color.lerp(onSnack, other.onSnack, t)!,
      avatarTones: [
        for (var i = 0; i < avatarTones.length; i++)
          i < other.avatarTones.length
              ? AvatarTone.lerp(avatarTones[i], other.avatarTones[i], t)
              : avatarTones[i],
      ],
    );
  }
}

/// 기본 프로필 한 사람 몫의 색: 원 바탕과 그 위 실루엣.
@immutable
class AvatarTone {
  const AvatarTone(this.background, this.foreground);

  final Color background;
  final Color foreground;

  static AvatarTone lerp(AvatarTone a, AvatarTone b, double t) => AvatarTone(
    Color.lerp(a.background, b.background, t)!,
    Color.lerp(a.foreground, b.foreground, t)!,
  );

  @override
  bool operator ==(Object other) =>
      other is AvatarTone &&
      other.background == background &&
      other.foreground == foreground;

  @override
  int get hashCode => Object.hash(background, foreground);
}

/// 위젯 어디서든 `context.colors.textPrimary` 로 활성 테마 색을 읽는다.
extension AppColorsX on BuildContext {
  AppColors get colors => Theme.of(this).extension<AppColors>()!;
}
