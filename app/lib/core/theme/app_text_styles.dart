// lib/core/theme/app_text_styles.dart
//
// 앱 전역 "의미 기반(semantic)" 타이포 스케일.
// AppColors 가 색을 토큰화했듯, 여기서는 글자 크기·굵기·자간을 토큰화한다.
// 화면에서 fontSize/fontWeight 숫자를 직접 박지 말고 이 토큰을 쓰면
// "같은 역할의 글씨"가 화면마다 달라지는 일이 사라진다.
//
// 사용 예:
//   Text('커뮤니티', style: context.text.titleLarge)
//   Text(meta, style: context.text.caption.copyWith(color: context.colors.textSecondary))
//
// ※ 색은 일부러 넣지 않는다.
//   - 색을 지정하지 않으면 테마 textTheme(=textPrimary)을 그대로 상속한다.
//   - 보조/캡션처럼 다른 색이 필요할 때만 `.copyWith(color: context.colors.xxx)`.
//   이렇게 해야 라이트/다크 색 전환(AppColors)과 타이포 토큰이 서로 간섭하지 않는다.

import 'package:flutter/widgets.dart';

@immutable
class AppTextStyles {
  const AppTextStyles._();

  /// 페이지 대제목. ("커뮤니티", "마이페이지" 등 화면 최상단 큰 제목)
  static const TextStyle titleLarge = TextStyle(
    fontSize: 22,
    fontWeight: FontWeight.w700,
    height: 1.25,
  );

  /// 긴 페이지 대제목. ("팀 시뮬레이션"처럼 폭이 긴 화면 최상단 제목)
  static const TextStyle titleLargeCompact = TextStyle(
    fontSize: 21,
    fontWeight: FontWeight.w700,
    height: 1.25,
  );

  /// 섹션 제목 / 큰 카드 제목. (화면 안의 묶음 제목)
  static const TextStyle titleMedium = TextStyle(
    fontSize: 18,
    fontWeight: FontWeight.w700,
    height: 1.3,
  );

  /// 강조 소제목. (필터 카테고리명, 빈 상태 제목 등 또렷한 굵은 라벨)
  static const TextStyle titleSmall = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w700,
    height: 1.3,
  );

  /// 리스트/카드 아이템 제목. (게시글 제목 등 본문보다 살짝 강조)
  static const TextStyle subtitle = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w600,
    height: 1.35,
  );

  /// 기본 본문.
  static const TextStyle body = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w400,
    height: 1.4,
  );

  /// 보조 본문. (미리보기·설명 등 한 단계 작은 본문)
  static const TextStyle bodySmall = TextStyle(
    fontSize: 14,
    fontWeight: FontWeight.w400,
    height: 1.4,
  );

  /// 커뮤니티 댓글 본문.
  static final TextStyle discussionBody = body.copyWith(height: 1.45);

  /// 선수 후기 및 후기 답글 본문.
  static final TextStyle playerReviewBody = body.copyWith(height: 1.5);

  /// 게시글 작성·수정 및 상세 화면의 제목.
  /// 두 화면의 타이포가 어긋나지 않도록 반드시 이 토큰을 함께 사용한다.
  static const TextStyle postTitle = TextStyle(
    fontSize: 18,
    fontWeight: FontWeight.w700,
    height: 1.3,
  );

  /// 게시글 작성·수정 및 상세 화면의 본문.
  /// 두 화면의 타이포가 어긋나지 않도록 반드시 이 토큰을 함께 사용한다.
  static const TextStyle postBody = TextStyle(
    fontSize: 16,
    fontWeight: FontWeight.w400,
    height: 1.55,
  );

  /// 주요 액션 버튼 라벨. (화면 하단 CTA 등 한 줄짜리 큰 버튼)
  ///
  /// 본문 토큰과 달리 줄간격을 두지 않고(height: 1.0) 남는 여백을 위아래 균등
  /// 배분한다. height 를 1보다 크게 두면 Noto Sans KR 의 큰 descent 쪽으로 여백이
  /// 쏠려 글자가 버튼 중앙보다 아래에 앉는다.
  static const TextStyle button = TextStyle(
    fontSize: 17,
    fontWeight: FontWeight.w800,
    height: 1.0,
    leadingDistribution: TextLeadingDistribution.even,
  );

  /// 값/우측 라벨/배지. (필터 카드의 "전체", 선택값 표시 등)
  static const TextStyle label = TextStyle(
    fontSize: 14,
    fontWeight: FontWeight.w600,
    height: 1.3,
  );

  /// 캡션·메타. (작성일, 카운트, 보조 설명 등 가장 옅은 글씨)
  static const TextStyle caption = TextStyle(
    fontSize: 13,
    fontWeight: FontWeight.w500,
    height: 1.3,
  );

  /// 프로필 카드의 사용자 이름.
  static const TextStyle profileName = TextStyle(
    fontSize: 17,
    fontWeight: FontWeight.w700,
    height: 1.3,
  );

  /// 설정 화면에서 화면 제목 자리를 대신하는 닉네임.
  ///
  /// 앱바 제목("설정")을 캡션([settingsKicker])으로 내리고 그 아래 닉네임을
  /// 세우므로, 페이지 대제목([titleLarge])보다 한 단계 크고 자간을 더 좁힌다.
  static const TextStyle profileDisplayName = TextStyle(
    fontSize: 26,
    fontWeight: FontWeight.w700,
    height: 1.2,
    letterSpacing: -0.83,
  );

  /// 화면 제목 위에 붙는 작은 라벨. (설정 화면의 "설정")
  ///
  /// 아래 목록 항목([subtitle])과 같은 크기로 세운다 — 캡션만큼 작으면
  /// 화면 첫 글자가 본문보다 옅게 읽힌다.
  static const TextStyle settingsKicker = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w600,
    height: 1.3,
  );

  /// 로그인 전 설정 화면에서 닉네임 자리를 대신하는 안내 문구.
  static const TextStyle guestPromptDisplay = TextStyle(
    fontSize: 26,
    fontWeight: FontWeight.w700,
    height: 1.3,
    letterSpacing: -0.83,
  );

  /// 목록 묶음 위에 붙는 섹션 제목. (홈 패널의 섹션 헤더와 같은 계급)
  ///
  /// 패널 문법을 쓰는 화면은 모두 이 토큰 하나를 쓴다 — 설정의 "앱 설정",
  /// 커뮤니티 목록의 "공지"·"최신 글" 이 같은 글자로 서야 한 문법으로 읽힌다.
  static const TextStyle sectionTitle = TextStyle(
    fontSize: 18,
    fontWeight: FontWeight.w600,
    height: 1.3,
    letterSpacing: -0.22,
  );

  /// 설정 화면 프로필 카드의 세그먼트 액션.
  static const TextStyle compactAction = TextStyle(
    fontSize: 14.5,
    fontWeight: FontWeight.w700,
    height: 1,
  );

  /// 로그인 전 소셜 로그인 안내 문구.
  static const TextStyle loginPrompt = TextStyle(
    fontSize: 17,
    fontWeight: FontWeight.w600,
    height: 1.35,
  );

  /// 설정 메뉴 우측의 현재 값.
  static const TextStyle menuValue = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w500,
    height: 1.3,
  );
}

/// 위젯 어디서든 `context.text.titleLarge` 로 타이포 토큰을 읽는다.
/// (현재는 테마 무관 상수지만, AppColors 와 호출 형태를 맞추기 위해 확장으로 노출한다.)
extension AppTextStylesX on BuildContext {
  AppTextStylesAccessor get text => const AppTextStylesAccessor();
}

@immutable
class AppTextStylesAccessor {
  const AppTextStylesAccessor();

  TextStyle get titleLarge => AppTextStyles.titleLarge;
  TextStyle get titleLargeCompact => AppTextStyles.titleLargeCompact;
  TextStyle get titleMedium => AppTextStyles.titleMedium;
  TextStyle get titleSmall => AppTextStyles.titleSmall;
  TextStyle get subtitle => AppTextStyles.subtitle;
  TextStyle get body => AppTextStyles.body;
  TextStyle get bodySmall => AppTextStyles.bodySmall;
  TextStyle get discussionBody => AppTextStyles.discussionBody;
  TextStyle get playerReviewBody => AppTextStyles.playerReviewBody;
  TextStyle get postTitle => AppTextStyles.postTitle;
  TextStyle get postBody => AppTextStyles.postBody;
  TextStyle get button => AppTextStyles.button;
  TextStyle get label => AppTextStyles.label;
  TextStyle get caption => AppTextStyles.caption;
  TextStyle get profileName => AppTextStyles.profileName;
  TextStyle get profileDisplayName => AppTextStyles.profileDisplayName;
  TextStyle get settingsKicker => AppTextStyles.settingsKicker;
  TextStyle get guestPromptDisplay => AppTextStyles.guestPromptDisplay;
  TextStyle get sectionTitle => AppTextStyles.sectionTitle;
  TextStyle get compactAction => AppTextStyles.compactAction;
  TextStyle get loginPrompt => AppTextStyles.loginPrompt;
  TextStyle get menuValue => AppTextStyles.menuValue;
}
