import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';

import 'package:docvault_flutter/main.dart';

void main() {
  testWidgets('DocVault app renders home shell', (WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(1400, 900));
    await tester.pumpWidget(const DocVaultApp());

    expect(find.text('DocVault'), findsOneWidget);
    expect(find.text('Connect'), findsOneWidget);
    expect(find.text('Your documents, in order.'), findsOneWidget);
    expect(find.text('More tools'), findsOneWidget);
    await tester.binding.setSurfaceSize(null);
  });
}
