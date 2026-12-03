import 'package:flutter/material.dart';

import 'package:fco_manager/core/layout/window_size.dart';

/// 설정 화면의 레이아웃 규칙.
///
/// 화면 위젯에 크기와 간격을 직접 넣지 않고 이 토큰을 사용해 계정 헤더와 설정
/// 패널의 시각 규칙을 한곳에서 관리한다.
///
/// 설정 화면은 홈과 같은 문법을 쓴다: 화면 바닥 위에 섹션 제목을 놓고 그 아래
/// 둥근 패널([panelBorderRadius])에 항목을 담는다. 패널 색은 홈 인기 패널과
/// 같은 `bottomNavSurface` 다.
abstract final class AppSettingsLayout {
  /// 넓은 창에서 설정 본문(계정 헤더 + 패널)이 가질 수 있는 최대 폭.
  /// 홈 인기 패널과 같은 폭을 쓴다.
  static const double columnMaxWidth = WindowSize.twoColumnMaxWidth;

  /// 이 폭부터 앱 설정과 약관·정책 패널을 두 열로 나눈다.
  static const double twoColumnMinWidth = 600;

  /// 화면에 직접 놓는 텍스트의 좌우 거터. 홈·검색과 같은 값이다.
  static const double gutter = 20;

  // ── 계정 헤더 ────────────────────────────────────────────────────────────
  //
  // 앱바 제목을 두지 않고 닉네임이 화면 제목 자리에 선다. 아바타는 왼쪽 거터에
  // 붙이지 않고 오른쪽 끝에 세운다 — 원형이 텍스트와 같은 x에 서면 광학적으로
  // 화면 밖으로 밀린 것처럼 보인다.

  /// 로그인 후 계정 헤더의 패딩. 위쪽 26 은 앱바를 걷어낸 자리의 여백이다.
  static const EdgeInsets profileHeaderPadding = EdgeInsets.fromLTRB(
    gutter,
    26,
    gutter,
    24,
  );

  /// 로그인 전 계정 헤더의 패딩.
  ///
  /// 아래는 첫 섹션 제목이 여백을 마저 만들지만, 소셜 버튼이 "앱 설정" 라벨에
  /// 바로 붙어 보이지 않도록 여기서도 넉넉히 띄운다.
  static const EdgeInsets guestHeaderPadding = EdgeInsets.fromLTRB(
    gutter,
    26,
    gutter,
    24,
  );

  /// "설정" 캡션과 그 아래 덩어리(닉네임 · 아바타 · 제공자 캡션) 사이.
  ///
  /// 로그인 전 헤더에서 캡션과 덩어리(안내 문구 · 소셜 버튼) 사이가 벌어진
  /// 만큼([guestKickerToPromptGap])과 같은 값을 쓴다. 로그인 전후로 캡션 아래
  /// 덩어리가 같은 높이에서 시작한다.
  static const double kickerToNameGap = guestKickerToPromptGap;

  /// 닉네임과 로그인 제공자 캡션 사이.
  static const double nameToProviderGap = 7;

  /// 로그인 전 "설정" 캡션과 안내 문구 사이.
  ///
  /// 안내 문구부터 소셜 버튼 줄까지가 한 덩어리라, 그 덩어리 위쪽 여백이다.
  /// 로그인 후 헤더도 같은 값([kickerToNameGap])을 쓴다.
  static const double guestKickerToPromptGap = 24;

  /// 안내 문구와 소셜 로그인 버튼 줄 사이. 한 덩어리 안의 간격이다.
  static const double guestPromptToActionsGap = 20;

  /// 이름 묶음과 아바타 사이.
  static const double headerNameToAvatarGap = 16;

  /// 계정 헤더 아바타의 반지름(지름 64).
  static const double avatarRadius = 32;

  static const double progressIndicatorSize = 24;
  static const double progressIndicatorStrokeWidth = 2;

  /// 아바타 우하단에 겹치는 로그인 제공자 배지의 아이콘 크기.
  static const double providerBadgeSize = 21;

  /// 배지를 아바타에서 떼어 보이게 하는 바탕색 링의 두께.
  static const double providerBadgeRingWidth = 3;

  /// 배지 아이콘의 모서리 반지름. 제공자 아이콘 SVG 가 64 뷰박스에 rx=18 인
  /// 라운드 스퀘어라 같은 비율로 맞춘다. 링을 원형으로 두면 아이콘 모서리가
  /// 링 밖으로 삐져나온다.
  static const double providerBadgeCornerRadius = providerBadgeSize * 18 / 64;

  /// 아이콘 모서리를 링 두께만큼 바깥으로 민 값. 링과 아이콘의 곡률이 같아야
  /// 테두리 폭이 모서리에서도 일정하게 보인다.
  static const double providerBadgeRingCornerRadius =
      providerBadgeCornerRadius + providerBadgeRingWidth;

  /// 배지가 아바타 원 밖으로 나가는 만큼.
  static const double providerBadgeOverhang = -2;

  // ── 섹션 제목과 패널 ─────────────────────────────────────────────────────

  /// 섹션 제목의 패딩. 홈 [SectionHeader] 와 같은 리듬이다.
  static const EdgeInsets sectionHeaderPadding = EdgeInsets.fromLTRB(
    gutter,
    24,
    12,
    14,
  );

  /// 헤더 바로 아래 오는 첫 섹션 제목. 위쪽만 좁힌다.
  static const EdgeInsets firstSectionHeaderPadding = EdgeInsets.fromLTRB(
    gutter,
    16,
    12,
    14,
  );

  static const EdgeInsets panelMargin = EdgeInsets.symmetric(
    horizontal: gutter,
  );
  static const double panelBorderRadius = 20;
  static const EdgeInsets panelPadding = EdgeInsets.symmetric(vertical: 8);

  /// 패널 안 한 줄의 최소 높이. 글자 배율이 커지면 이 값을 넘어 늘어난다.
  static const double panelTileMinHeight = 60;
  static const EdgeInsets panelTilePadding = EdgeInsets.symmetric(
    horizontal: 18,
    vertical: 10,
  );
  static const double panelTileIconSize = 22;
  static const double panelTileIconGap = 14;
  static const double panelTileTrailingGap = 2;

  /// 두 열로 나뉜 창에서 왼쪽 열과 오른쪽 열 사이의 최소 간격.
  /// 각 패널이 이미 좌우 [gutter] 를 가지므로 추가 간격은 두지 않는다.
  static const double twoColumnGap = 0;

  /// 떠 있는 하단 내비 바(높이 64 + 바닥에서 12) 뒤로 마지막 패널이 갇히지
  /// 않도록 본문 끝에 두는 여백.
  static const double bottomNavClearance = 96;

  // ── 소셜 로그인 버튼 ─────────────────────────────────────────────────────

  static const double socialLoginButtonSize = 52;
  static const double socialLoginButtonGap = 20;
  static const double socialLoginButtonRunGap = 14;

  // ── 바텀 시트 ────────────────────────────────────────────────────────────

  /// 시트 항목의 거터. 화면 본문(20)과 달리 시트는 지금 값을 그대로 둔다 —
  /// 이번 변경은 설정 본문에 한정한다.
  static const EdgeInsets sheetTilePadding = EdgeInsets.symmetric(
    horizontal: 64,
    vertical: 6,
  );

  /// 위쪽이 좁은 것은 손잡이가 이미 자리를 차지하기 때문이다.
  /// (배경·라운드·손잡이는 `showAppBottomSheet` 가 정한다.)
  static const EdgeInsets sheetTitlePadding = EdgeInsets.fromLTRB(
    gutter,
    6,
    gutter,
    18,
  );
  static const double sheetBottomGap = 8;
}
