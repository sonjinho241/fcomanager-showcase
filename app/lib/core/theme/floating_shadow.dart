// lib/core/theme/floating_shadow.dart
//
// 본문 위에 떠 있는 알약(하단 탭 바, 댓글 입력 위 이름 스위치 줄)이 함께 쓰는
// 그림자. 본문이 알약 뒤로 이어지므로 떠 있다는 것만 알려 주는 정도로 옅게
// 두고, 사방으로 번지지 않게 아래로만 떨어뜨린다.

import 'package:flutter/painting.dart';

/// 라이트는 옅은 검정, 다크는 배경이 이미 어두워 같은 농도로는 보이지 않으므로
/// 더 진하게 쓴다.
const Color _lightFloatingShadowColor = Color(0x0A000000);
const Color _darkFloatingShadowColor = Color(0x66000000);

/// 떠 있는 알약 아래로 깔리는 그림자.
List<BoxShadow> floatingPillShadow({required bool isDark}) => [
  BoxShadow(
    color: isDark ? _darkFloatingShadowColor : _lightFloatingShadowColor,
    blurRadius: 16,
    offset: const Offset(0, 4),
  ),
];

const Color _lightSubtleFloatingShadowColor = Color(0x08000000);
const Color _darkSubtleFloatingShadowColor = Color(0x47000000);

/// [floatingPillShadow] 보다 한 단계 옅은 그림자. 댓글 입력 캡슐과 이름 스위치
/// 줄처럼 두 덩어리가 겹쳐 떠 있는 곳에서 탭 바 값을 쓰면 과해 보여 낮췄다.
List<BoxShadow> subtleFloatingPillShadow({required bool isDark}) => [
  BoxShadow(
    color: isDark
        ? _darkSubtleFloatingShadowColor
        : _lightSubtleFloatingShadowColor,
    blurRadius: 12,
    offset: const Offset(0, 3),
  ),
];
