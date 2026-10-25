import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:docvault_flutter/main.dart';

void main() {
  testWidgets('DocVault app renders home shell', (WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(1400, 900));
    await tester.pumpWidget(const DocVaultApp());

    expect(find.text('DocVault'), findsOneWidget);
    expect(find.text('Connect'), findsOneWidget);
    expect(find.text('Your documents, in order.'), findsOneWidget);
    expect(find.text('Documents'), findsOneWidget);
    expect(find.text('Review'), findsOneWidget);
    expect(find.text('Folders'), findsNothing);
    expect(find.text('Search'), findsOneWidget);
    expect(find.text('More'), findsOneWidget);
    expect(find.text('Ask DocVault'), findsOneWidget);
    expect(find.text('On this device'), findsOneWidget);
    expect(find.text('Google Drive'), findsNothing);
    expect(find.text('Email import and sending'), findsNothing);

    await tester.tap(find.text('Ask DocVault'));
    await tester.pumpAndSettle();

    expect(find.text('Hi! Ask me a question about your documents.'),
        findsOneWidget);
    expect(find.byTooltip('Close chat'), findsOneWidget);

    await tester.tap(find.byTooltip('Close chat'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('More'));
    await tester.pumpAndSettle();
    expect(find.text('Folders and reminders'), findsOneWidget);
    expect(find.text('Watched folders'), findsOneWidget);
    expect(find.text('Security & Application Tools'), findsOneWidget);
    expect(find.text('Verify a printed copy'), findsOneWidget);
    expect(find.text('Identity consistency audit'), findsOneWidget);
    expect(find.text('Application checklists & bundles'), findsOneWidget);
    expect(find.text('Naming & vocabulary'), findsNothing);
    expect(find.text('Activity'), findsNothing);
    expect(find.text('Settings'), findsNothing);
    expect(find.text('Advanced options'), findsNothing);
    expect(find.text('Export document list'), findsNothing);
    await tester.tap(find.text('Documents').first);
    await tester.pumpAndSettle();
    expect(find.byType(SegmentedButton<String>), findsNothing);
    expect(find.text('Google Drive'), findsNothing);
    expect(find.text('Email document'), findsNothing);
    expect(find.text('Tag'), findsNothing);
    await tester.tap(find.text('Filters'));
    await tester.pumpAndSettle();
    expect(find.text('Tag'), findsOneWidget);
    expect(find.text('Physical size'), findsOneWidget);
    expect(find.text('File type'), findsOneWidget);
    expect(find.text('From date'), findsOneWidget);
    expect(find.text('To date'), findsOneWidget);
    await tester.tap(find.text('Home'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Scan'));
    await tester.pumpAndSettle();
    expect(find.text('Scan and file a document'), findsOneWidget);
    expect(find.textContaining('measures its physical size'), findsOneWidget);
    expect(find.text('Scan at 300 DPI'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('More'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Watched folders'));
    await tester.pumpAndSettle();
    expect(find.text('Connect MFP'), findsOneWidget);
    await tester.tap(find.text('Connect MFP'));
    await tester.pumpAndSettle();
    expect(find.text('Connect a multifunction printer'), findsOneWidget);
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    await tester.binding.setSurfaceSize(null);
  });
}
