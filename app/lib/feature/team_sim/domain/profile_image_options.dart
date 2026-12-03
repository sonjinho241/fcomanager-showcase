/// 고를 수 있는 프로필 이미지 한 장.
///
/// 같은 선수라도 시즌마다 spid 가 달라 주소가 갈리지만, 실제 그림은 여러 시즌이
/// 같은 컷을 그대로 쓰는 경우가 많다. 주소로는 그 중복을 알 수 없으므로
/// 내려받은 바이트의 지문([digest])까지 함께 들고 다닌다.
class ProfileImageOption {
  /// 이 이미지를 만들어 낸 시즌 카드의 spid.
  final int spid;

  /// 실제로 그려지는 주소(액션 컷이 없으면 일반 컷).
  final String url;

  /// 목록에서 어느 시즌 컷인지 알려 주는 시즌 아이콘.
  final String? seasonImg;

  /// 이미지 바이트의 지문. 같은 값이면 같은 그림으로 본다.
  final String digest;

  const ProfileImageOption({
    required this.spid,
    required this.url,
    required this.seasonImg,
    required this.digest,
  });
}

/// 그림이 같은 후보는 첫 장만 남긴다.
///
/// 순서를 유지하므로, 현재 쓰고 있는 이미지를 앞에 두고 넘기면 그 장이 살아남는다.
List<ProfileImageOption> dedupeProfileImages(List<ProfileImageOption> options) {
  final seen = <String>{};
  return [
    for (final option in options)
      if (seen.add(option.digest)) option,
  ];
}

/// 지문을 만들 때 실제로 훑는 앞부분 바이트 수.
///
/// 전체 길이를 지문에 함께 적으므로, 길이가 같으면서 앞 16KB 까지 똑같은 서로
/// 다른 PNG 는 현실적으로 없다(PNG 는 이 구간이면 IHDR 을 지나 IDAT 한복판이다).
/// 상한이 없으면 시즌 30장 × 100KB 를 UI 아이솔레이트에서 바이트마다 도는 셈이라
/// 목록을 여는 순간 화면이 끊긴다.
const int kImageDigestSampleBytes = 16 * 1024;

/// 이미지 바이트의 지문.
///
/// 암호학적 해시가 아니라 중복 판정용이라, 의존성을 더하지 않고 FNV-1a 32비트에
/// 길이를 덧붙여 쓴다. 두 값이 모두 같은 서로 다른 이미지는 현실적으로 없다.
String imageDigest(List<int> bytes) {
  final sampled = bytes.length < kImageDigestSampleBytes
      ? bytes.length
      : kImageDigestSampleBytes;
  var hash = 0x811c9dc5;
  for (var i = 0; i < sampled; i++) {
    hash = (hash ^ (bytes[i] & 0xff)) & 0xffffffff;
    hash = (hash * 0x01000193) & 0xffffffff;
  }
  return '${bytes.length}-${hash.toRadixString(16)}';
}
