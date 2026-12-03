// lib/core/theme/app_theme.dart
//
// 라이트/다크 ThemeData 정의. 기존 main.dart 의 ThemeData 를 이곳으로 이전하고
// AppColors(ThemeExtension)와 brightness 별 상태바 스타일을 포함한다.

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'app_colors.dart';

/// 앱에 번들된 Pretendard 가변폰트의 패밀리명.
/// pubspec.yaml 의 `fonts:` 선언과 일치해야 한다.
/// (본고딕/시스템 폰트와 메트릭이 맞아 다른 한국 앱들과 글자 크기가 어긋나지 않는다.)
const String _fontFamily = 'Pretendard';

class AppTheme {
  const AppTheme._();

  static ThemeData get light => _build(Brightness.light, AppColors.light);
  static ThemeData get dark => _build(Brightness.dark, AppColors.dark);

  static ThemeData _build(Brightness brightness, AppColors colors) {
    final isDark = brightness == Brightness.dark;

    // 라이트=어두운 아이콘, 다크=밝은 아이콘.
    final overlay = SystemUiOverlayStyle(
      statusBarColor: Colors.transparent,
      statusBarIconBrightness: isDark ? Brightness.light : Brightness.dark,
      statusBarBrightness: isDark ? Brightness.dark : Brightness.light,
      // 페이지 배경과 맞춘다. root 화면의 하단 내비 바는 배경 위에 알약으로
      // 떠 있으므로 시스템 내비 바 색도 이 값 그대로다.
      systemNavigationBarColor: colors.background,
      systemNavigationBarIconBrightness: isDark
          ? Brightness.light
          : Brightness.dark,
      systemNavigationBarDividerColor: Colors.transparent,
      systemNavigationBarContrastEnforced: false,
    );

    final baseTextTheme =
        (isDark ? ThemeData.dark() : ThemeData.light()).textTheme;

    return ThemeData(
      brightness: brightness,
      useMaterial3: true,
      fontFamily: _fontFamily,
      textTheme: baseTextTheme.apply(
        fontFamily: _fontFamily,
        bodyColor: colors.textPrimary,
        displayColor: colors.textPrimary,
      ),
      scaffoldBackgroundColor: colors.background,
      splashColor: Colors.transparent,
      primaryColor: colors.brand,
      highlightColor: isDark ? Colors.white10 : Colors.black12,

      colorScheme: ColorScheme.fromSeed(
        seedColor: colors.brand,
        brightness: brightness,
        surface: colors.surface,
        surfaceTint: Colors.transparent,
      ),

      appBarTheme: AppBarTheme(
        backgroundColor: colors.surface,
        foregroundColor: colors.textPrimary,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        systemOverlayStyle: overlay,
      ),

      dividerColor: colors.divider,

      // 바텀 시트 손잡이. 머티리얼 기본값(32x4, onSurfaceVariant 40%)을 쓰면
      // 손으로 그린 집중 훈련 계산기 시트의 손잡이(40x4, divider)와 갈리므로
      // 규격을 테마에서 하나로 맞춘다.
      bottomSheetTheme: BottomSheetThemeData(
        dragHandleColor: colors.divider,
        dragHandleSize: const Size(40, 4),
      ),

      extensions: <ThemeExtension<dynamic>>[colors],
    );
  }
}

extension SystemOverlayX on BuildContext {
  /// 현재 테마의 시스템 오버레이(상태바 아이콘 밝기 등)는 그대로 두고
  /// 시스템 내비게이션 바 색만 [navBarColor] 로 교체한다.
  ///
  /// 기본값은 페이지 배경(background)이고, 배경이 다른 화면(필터=canvas,
  /// 바텀 내비게이션=surfaceAlt 등)에서 하단 시스템 바 이음새를 없애는 용도다.
  /// AppBar 가 있는 화면은 `AppBar.systemOverlayStyle` 에, 없는 화면은
  /// `AnnotatedRegion<SystemUiOverlayStyle>` 에 넣어 쓴다.
  SystemUiOverlayStyle systemOverlayWithNavBar(Color navBarColor) {
    final base =
        Theme.of(this).appBarTheme.systemOverlayStyle ??
        SystemUiOverlayStyle.dark;
    return base.copyWith(systemNavigationBarColor: navBarColor);
  }
}
