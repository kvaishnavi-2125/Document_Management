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
    expect(find.text('My documents'), findsOneWidget);
    expect(find.text('Needs review'), findsOneWidget);
    expect(find.text('Folders'), findsOneWidget);
    expect(find.text('More'), findsOneWidget);
    expect(find.text('Ask DocVault'), findsOneWidget);

    await tester.tap(find.text('Ask DocVault'));
    await tester.pumpAndSettle();

    expect(find.text('Hi! Ask me a question about your documents.'),
        findsOneWidget);
    expect(find.byTooltip('Close chat'), findsOneWidget);

    await tester.tap(find.byTooltip('Close chat'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('More'));
    await tester.pumpAndSettle();
    expect(find.text('More ways to manage your documents'), findsOneWidget);
    expect(find.text('Watched folders'), findsNothing);
    expect(find.text('Search'), findsNothing);
    await tester.binding.setSurfaceSize(null);
  });
}
