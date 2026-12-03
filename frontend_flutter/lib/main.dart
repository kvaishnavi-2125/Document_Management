import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

void main() {
  runApp(const DocVaultApp());
}

class DocVaultApp extends StatelessWidget {
  const DocVaultApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DocVault',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF2C8178),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
        scaffoldBackgroundColor: const Color(0xFFF7FAF9),
        fontFamily: 'Segoe UI',
        cardTheme: const CardThemeData(
          elevation: 0,
          margin: EdgeInsets.zero,
        ),
      ),
      home: const HomeScreen(),
    );
  }
}

class ApiClient {
  ApiClient({required this.baseUrl, required this.token});

  final String baseUrl;
  final String token;

  Map<String, String> get headers => {'X-API-Token': token};

  Uri uri(String path, [Map<String, String?> query = const {}]) {
    final cleanBase = baseUrl.endsWith('/')
        ? baseUrl.substring(0, baseUrl.length - 1)
        : baseUrl;
    return Uri.parse('$cleanBase$path').replace(
      queryParameters:
          query.map((key, value) => MapEntry(key, value ?? '')).isEmpty
              ? null
              : query.map((key, value) => MapEntry(key, value ?? '')),
    );
  }

  Future<Map<String, dynamic>> getJson(String path,
      [Map<String, String?> query = const {}]) async {
    final response = await http.get(uri(path, query), headers: headers);
    return _decode(response);
  }

  Future<Map<String, dynamic>> postJson(
      String path, Map<String, dynamic> body) async {
    final response = await http.post(
      uri(path),
      headers: {...headers, 'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return _decode(response);
  }

  Future<Uint8List> postBytes(String path, Map<String, dynamic> body) async {
    final response = await http.post(
      uri(path),
      headers: {...headers, 'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      throw Exception(data['detail']?.toString() ??
          'Request failed: ${response.statusCode}');
    }
    return response.bodyBytes;
  }

  Future<Map<String, dynamic>> patchJson(
      String path, Map<String, dynamic> body) async {
    final response = await http.patch(
      uri(path),
      headers: {...headers, 'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return _decode(response);
  }

  Future<Map<String, dynamic>> putJson(
      String path, Map<String, dynamic> body) async {
    final response = await http.put(
      uri(path),
      headers: {...headers, 'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return _decode(response);
  }

  Future<Map<String, dynamic>> deleteJson(
      String path, Map<String, dynamic> body) async {
    final request = http.Request('DELETE', uri(path))
      ..headers.addAll({...headers, 'Content-Type': 'application/json'})
      ..body = jsonEncode(body);
    final streamed = await request.send();
    final response = await http.Response.fromStream(streamed);
    return _decode(response);
  }

  Future<Map<String, dynamic>> classifyFile(String filePath) async {
    final request =
        http.MultipartRequest('POST', uri('/api/documents/classify'));
    request.headers.addAll(headers);
    request.files.add(await http.MultipartFile.fromPath('file', filePath));
    final streamed = await request.send();
    return _decode(await http.Response.fromStream(streamed));
  }

  Future<Map<String, dynamic>> uploadFile(
    String filePath, {
    required String filename,
    required String documentType,
    required String destinationPath,
  }) async {
    final request = http.MultipartRequest('POST', uri('/api/documents/upload'));
    request.headers.addAll(headers);
    request.fields['filename'] = filename;
    request.fields['document_type'] = documentType;
    request.fields['human_confirmed'] = 'true';
    request.fields['destination_path'] = destinationPath;
    request.files.add(await http.MultipartFile.fromPath('file', filePath));
    final streamed = await request.send();
    final response = await http.Response.fromStream(streamed);
    return _decode(response);
  }

  Future<Map<String, dynamic>> importFiles(
      List<String> paths, String mode) async {
    final request = http.MultipartRequest('POST', uri('/api/documents/import'));
    request.headers.addAll(headers);
    request.fields['mode'] = mode;
    for (final path in paths) {
      request.files.add(await http.MultipartFile.fromPath('files', path));
    }
    final streamed = await request.send();
    return _decode(await http.Response.fromStream(streamed));
  }

  Future<Map<String, dynamic>> processInbox() async {
    final response =
        await http.post(uri('/api/documents/process-inbox'), headers: headers);
    return _decode(response);
  }

  Future<Uint8List> getBytes(String path) async {
    final response = await http.get(uri(path), headers: headers);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      throw Exception(data['detail']?.toString() ??
          'Request failed: ${response.statusCode}');
    }
    return response.bodyBytes;
  }

  Future<Uint8List> previewFile(String filePath) async {
    final request =
        http.MultipartRequest('POST', uri('/api/documents/preview'));
    request.headers.addAll(headers);
    request.files.add(await http.MultipartFile.fromPath('file', filePath));
    final streamed = await request.send();
    final response = await http.Response.fromStream(streamed);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      throw Exception(
          data['detail']?.toString() ?? 'Could not preview document');
    }
    return response.bodyBytes;
  }

  Map<String, dynamic> _decode(http.Response response) {
    final data = response.body.isEmpty
        ? <String, dynamic>{}
        : jsonDecode(response.body) as Map<String, dynamic>;
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = data['detail'];
      final message = switch (detail) {
        String value => value,
        List values => values.whereType<Map<String, dynamic>>().map((item) {
            final location = item['loc'] as List<dynamic>? ?? [];
            final field = location.isEmpty
                ? 'Request'
                : location.last.toString().replaceAll('_', ' ');
            final description = item['msg']?.toString() ?? 'is invalid';
            return '$field: $description';
          }).join('; '),
        _ => null,
      };
      throw Exception(
        message == null || message.isEmpty
            ? 'Request failed: ${response.statusCode}'
            : message,
      );
    }
    return data;
  }
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final baseUrlController =
      TextEditingController(text: 'http://127.0.0.1:8000');
  final tokenController = TextEditingController(text: 'dev-local-token');
  final searchController = TextEditingController(text: '');
  final namingTemplateController = TextEditingController();
  final keywordsController = TextEditingController();
  final questionController = TextEditingController();
  final driveFolderController = TextEditingController();
  final chatScrollController = ScrollController();
  final floatingChatScrollController = ScrollController();

  bool loading = false;
  bool testingEmailConnection = false;
  String message = 'Connect to DocVault to begin.';
  int _feedbackRevision = 0;
  Map<String, dynamic>? status;
  Map<String, dynamic>? dashboardData;
  Map<String, dynamic>? categoryData;
  Map<String, dynamic>? expiryData;
  Map<String, dynamic>? driveData;
  Map<String, dynamic> emailData = const {};
  List<dynamic> searchResults = [];
  bool searchApplied = false;
  List<dynamic> documentSettings = [];
  bool showFilters = false;
  bool isGridView = true;
  String selectedCategoryFolder = 'all';
  String searchTag = '';
  String searchSize = '';
  String searchFileType = '';
  DateTime? searchDateFrom;
  DateTime? searchDateTo;
  String selectedNamingDocumentType = '';
  List<dynamic> documents = [];
  List<dynamic> reviewItems = [];
  List<dynamic> activityItems = [];
  List<String> folders = [];
  List<dynamic> folderItems = [];
  List<dynamic> driveSources = [];
  List<dynamic> reminderItems = [];
  final List<Map<String, dynamic>> chatMessages = [];
  bool assistantBusy = false;
  bool assistantChatOpen = false;
  int selectedIndex = 0;
  String documentSourceFilter = 'all';
  int? selectedDocumentId;
  Map<String, dynamic>? selectedDocument;
  int? revealedAadhaarDocumentId;
  String? revealedAadhaar;
  Timer? initialRefreshTimer;
  Timer? refreshTimer;

  ApiClient get api => ApiClient(
      baseUrl: baseUrlController.text.trim(),
      token: tokenController.text.trim());

  @override
  void initState() {
    super.initState();
    initialRefreshTimer = Timer(const Duration(milliseconds: 500), () {
      if (mounted) refreshAll();
    });
    refreshTimer = Timer.periodic(const Duration(seconds: 6), (_) {
      if (status != null) refreshAll(silent: true);
    });
  }

  @override
  void dispose() {
    initialRefreshTimer?.cancel();
    refreshTimer?.cancel();
    baseUrlController.dispose();
    tokenController.dispose();
    searchController.dispose();
    namingTemplateController.dispose();
    keywordsController.dispose();
    questionController.dispose();
    driveFolderController.dispose();
    chatScrollController.dispose();
    floatingChatScrollController.dispose();
    super.dispose();
  }

  Future<void> refreshAll({bool silent = false}) async {
    if (!silent) setState(() => loading = true);
    try {
      final statusData = await api.getJson('/api/status');
      final docsData = await api.getJson('/api/documents');
      final reviewData = await api.getJson('/api/review');
      final folderData = await api.getJson('/api/watch/folders');
      final dashboard = await api.getJson('/api/dashboard');
      final categories = await api.getJson('/api/categories');
      final activity = await api.getJson('/api/activity');
      final expiry = await api.getJson('/api/expiry');
      final reminders =
          await api.getJson('/api/reminders', {'status': 'pending'});
      final drive = await api.getJson('/api/drive/status');
      final email = await api.getJson('/api/email/config');
      setState(() {
        status = statusData;
        dashboardData = dashboard;
        categoryData = categories;
        expiryData = expiry;
        driveData = drive;
        emailData = email;
        reminderItems = reminders['items'] as List<dynamic>? ?? [];
        documents = docsData['documents'] as List<dynamic>? ?? [];
        reviewItems = reviewData['items'] as List<dynamic>? ?? [];
        activityItems = activity['items'] as List<dynamic>? ?? [];
        folders = (folderData['folders'] as List<dynamic>? ?? [])
            .map((e) => e.toString())
            .toList();
        folderItems = folderData['items'] as List<dynamic>? ?? [];
        driveSources = drive['sources'] as List<dynamic>? ?? [];
        message = 'Connected. ${documents.length} documents loaded.';
      });
    } catch (error) {
      setState(() {
        status = null;
        message =
            'Backend is not connected. Start DocVault from the project root with: python run.py';
      });
      if (!silent) {
        _showFeedback(
          'Could not connect to DocVault. Check that the backend is running.',
          isError: true,
        );
      }
    } finally {
      if (!silent) setState(() => loading = false);
    }
  }

  Future<void> pickFolder() async {
    final selected = await FilePicker
        .getDirectoryPath(dialogTitle: 'Choose a folder DocVault may watch');
    if (selected == null) return;
    await runTask(() async {
      await api.postJson('/api/watch/folders', {'path': selected});
      await refreshAll(silent: true);
      setMessage(
          'Folder approved. Restart monitoring if the backend was already running.');
    });
  }

  Future<void> removeFolder(String path) async {
    await runTask(() async {
      await api.deleteJson('/api/watch/folders', {'path': path});
      await refreshAll(silent: true);
      setMessage('Folder removed.');
    });
  }

  Future<void> setFolderStatus(String path, String status) async {
    await runTask(() async {
      await api
          .patchJson('/api/watch/folders', {'path': path, 'status': status});
      await refreshAll(silent: true);
      setMessage(status == 'enabled'
          ? 'Folder monitoring resumed.'
          : 'Folder monitoring paused.');
    });
  }

  Future<void> setFolderRecursive(String path, bool recursive) async {
    await runTask(() async {
      await api.patchJson('/api/watch/folders', {
        'path': path,
        'recursive': recursive,
      });
      await refreshAll(silent: true);
      setMessage(recursive
          ? 'Subfolders will also be monitored.'
          : 'Only this folder will be monitored.');
    });
  }

  Future<void> connectGoogleDrive() async {
    await runTask(() async {
      await api.postJson('/api/drive/connect', {});
      await refreshAll(silent: true);
      setMessage('Google Drive connected.');
    });
  }

  Future<void> addGoogleDriveFolder() async {
    final value = driveFolderController.text.trim();
    if (value.isEmpty) {
      setMessage('Paste a Google Drive folder URL or folder ID first.',
          isError: true);
      return;
    }
    final organizeInDrive = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Approve Google Drive folder?'),
        content: const Text(
          'DocVault checks this folder and its subfolders every two minutes. If enabled, supported files are classified, renamed, and moved into category folders in Drive. Files needing review stay in their current Drive folder until you approve them. DocVault uses an encrypted local working copy while processing, then removes it after a successful Drive move; searchable OCR text, fields, and tags remain in DocVault’s encrypted local index.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, null),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Import only'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Approve & auto-organize'),
          ),
        ],
      ),
    );
    if (organizeInDrive == null) return;
    await runTask(() async {
      await api.postJson('/api/drive/sources', {
        'folder': value,
        'recursive': true,
        'writeback_enabled': organizeInDrive,
      });
      driveFolderController.clear();
      await refreshAll(silent: true);
      setMessage(organizeInDrive
          ? 'Drive folder approved. Auto-organization will begin on the next sync.'
          : 'Drive folder approved for import only.');
    });
  }

  Future<void> syncGoogleDrive() async {
    await runTask(() async {
      final result = await api.postJson('/api/drive/sync', {});
      await refreshAll(silent: true);
      setMessage(switch (result['status']) {
        'queued' => 'Drive sync started. Progress is shown on the folder card.',
        'already_running' =>
          'A Drive sync is already in progress. Progress is shown on the folder card.',
        'no_sources' => 'Add a Drive folder before starting a sync.',
        _ => 'Drive sync request submitted.',
      });
    });
  }

  Future<void> showDriveFileResults(Map<String, dynamic> source) async {
    final files = (source['recent_files'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .toList();
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('Drive results · ${source['name'] ?? 'Folder'}'),
        content: SizedBox(
          width: 480,
          child: files.isEmpty
              ? const Text('No synced file results are available yet.')
              : ConstrainedBox(
                  constraints: const BoxConstraints(maxHeight: 420),
                  child: ListView.separated(
                    shrinkWrap: true,
                    itemCount: files.length,
                    separatorBuilder: (_, __) => const Divider(height: 1),
                    itemBuilder: (context, index) {
                      final file = files[index];
                      final status = file['status']?.toString() ?? 'unknown';
                      final writebackStatus =
                          file['writeback_status']?.toString() ?? '';
                      final matchedFilename =
                          file['matched_filename']?.toString() ?? '';
                      final error = file['last_error']?.toString() ?? '';
                      final detail = switch (status) {
                        'duplicate' when matchedFilename.isNotEmpty =>
                          'Same content as $matchedFilename',
                        'processed'
                            when writebackStatus == 'failed' &&
                                error.isNotEmpty =>
                          'Drive organization failed: $error',
                        'processed' when writebackStatus == 'complete' =>
                          'Organized in Drive; local document copy removed',
                        'processed' => 'Imported to the DocVault library',
                        'failed' when error.isNotEmpty => error,
                        _ => status,
                      };
                      return ListTile(
                        dense: true,
                        leading: Icon(
                          status == 'duplicate'
                              ? Icons.content_copy_rounded
                              : status == 'failed'
                                  ? Icons.error_outline_rounded
                                  : Icons.insert_drive_file_outlined,
                          color: status == 'duplicate'
                              ? const Color(0xFFC2410C)
                              : status == 'failed'
                                  ? const Color(0xFFB42318)
                                  : const Color(0xFF475569),
                        ),
                        title: Text(
                          file['name']?.toString() ?? 'Unnamed file',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        subtitle: Text(
                          detail,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                        trailing: Text(
                          status == 'duplicate'
                              ? 'Duplicate'
                              : writebackStatus == 'failed'
                                  ? 'Drive error'
                                  : status.isEmpty
                                      ? 'Unknown'
                                      : status[0].toUpperCase() +
                                          status.substring(1),
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: status == 'duplicate'
                                ? const Color(0xFFC2410C)
                                : status == 'failed'
                                    ? const Color(0xFFB42318)
                                    : const Color(0xFF475569),
                          ),
                        ),
                      );
                    },
                  ),
                ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  Future<void> setDriveSourceStatus(String folderId, String status) async {
    await runTask(() async {
      await api.patchJson('/api/drive/sources', {
        'folder_id': folderId,
        'status': status,
      });
      await refreshAll(silent: true);
      setMessage(status == 'enabled'
          ? 'Google Drive source resumed.'
          : 'Google Drive source paused.');
    });
  }

  Future<void> setDriveSourceRecursive(String folderId, bool recursive) async {
    await runTask(() async {
      await api.patchJson('/api/drive/sources', {
        'folder_id': folderId,
        'recursive': recursive,
      });
      await refreshAll(silent: true);
      setMessage(recursive
          ? 'Drive subfolders will also be scanned.'
          : 'Only this Drive folder will be scanned.');
    });
  }

  Future<void> setDriveSourceWriteback(String folderId, bool enabled) async {
    if (enabled) {
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Allow Google Drive write-back?'),
          content: const Text(
            'Automatically classified or approved imported files will be renamed and moved into category folders in Drive. After the move succeeds, DocVault deletes its encrypted local document copy. Searchable OCR text, fields, and tags remain in the encrypted local index. Files needing review remain in their current Drive folder until approved. Reconnect Drive if prompted to grant write access.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Enable write-back'),
            ),
          ],
        ),
      );
      if (confirmed != true) return;
    }
    await runTask(() async {
      await api.patchJson('/api/drive/sources', {
        'folder_id': folderId,
        'writeback_enabled': enabled,
      });
      await refreshAll(silent: true);
      setMessage(enabled
          ? 'Drive auto-organization enabled for this source.'
          : 'Drive auto-organization disabled for this source.');
    });
  }

  Future<void> configureEmail() async {
    final settings = emailData;
    final controllers = <String, TextEditingController>{
      'smtp_host':
          TextEditingController(text: settings['smtp_host']?.toString() ?? ''),
      'smtp_port':
          TextEditingController(text: '${settings['smtp_port'] ?? 587}'),
      'smtp_username': TextEditingController(
          text: settings['smtp_username']?.toString() ?? ''),
      'smtp_password': TextEditingController(),
      'sender':
          TextEditingController(text: settings['sender']?.toString() ?? ''),
      'imap_host':
          TextEditingController(text: settings['imap_host']?.toString() ?? ''),
      'imap_port':
          TextEditingController(text: '${settings['imap_port'] ?? 993}'),
      'imap_username': TextEditingController(
          text: settings['imap_username']?.toString() ?? ''),
      'imap_password': TextEditingController(),
      'digest_recipient': TextEditingController(
          text: settings['digest_recipient']?.toString() ?? ''),
    };
    var starttls = settings['starttls'] != false;
    String? dialogError;
    var saving = false;
    final save = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Email delivery and intake'),
          content: SizedBox(
            width: 520,
            height: 560,
            child: ListView(
              children: [
                if (dialogError != null) ...[
                  Text(
                    dialogError!,
                    style: const TextStyle(color: Color(0xFFB42318)),
                  ),
                  const SizedBox(height: 8),
                ],
                const Text('SMTP delivery (TLS is required)'),
                textField(controllers['smtp_host']!, 'SMTP host'),
                const SizedBox(height: 8),
                textField(controllers['smtp_port']!, 'SMTP port'),
                const SizedBox(height: 8),
                textField(controllers['smtp_username']!, 'SMTP username'),
                const SizedBox(height: 8),
                textField(controllers['smtp_password']!,
                    'SMTP password (leave blank to keep current)',
                    obscure: true),
                const SizedBox(height: 8),
                textField(controllers['sender']!, 'Sender email address'),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Use SMTP STARTTLS'),
                  subtitle:
                      const Text('Turn off only for implicit TLS on port 465.'),
                  value: starttls,
                  onChanged: (value) => setDialogState(() => starttls = value),
                ),
                const Divider(),
                const Text('Optional IMAP intake'),
                textField(controllers['imap_host']!,
                    'IMAP host (blank disables intake)'),
                const SizedBox(height: 8),
                textField(controllers['imap_port']!, 'IMAP port'),
                const SizedBox(height: 8),
                textField(controllers['imap_username']!, 'IMAP username'),
                const SizedBox(height: 8),
                textField(controllers['imap_password']!,
                    'IMAP password (leave blank to keep current)',
                    obscure: true),
                const SizedBox(height: 8),
                textField(controllers['digest_recipient']!,
                    'Weekly digest recipient (optional)'),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: saving ? null : () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: saving
                  ? null
                  : () async {
                      final smtpHost = controllers['smtp_host']!.text.trim();
                      final sender = controllers['sender']!.text.trim();
                      final smtpPort =
                          int.tryParse(controllers['smtp_port']!.text) ?? -1;
                      final imapPort =
                          int.tryParse(controllers['imap_port']!.text) ?? -1;
                      final imapHost = controllers['imap_host']!.text.trim();
                      String? validationError;
                      if (smtpHost.isEmpty) {
                        validationError = 'Enter an SMTP host.';
                      } else if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
                          .hasMatch(sender)) {
                        validationError = 'Enter a valid sender email address.';
                      } else if (smtpPort < 1 || smtpPort > 65535) {
                        validationError = 'Enter an SMTP port from 1 to 65535.';
                      } else if (imapPort < 1 || imapPort > 65535) {
                        validationError = 'Enter an IMAP port from 1 to 65535.';
                      } else if (imapHost.isNotEmpty &&
                          controllers['imap_username']!.text.trim().isEmpty) {
                        validationError =
                            'Enter an IMAP username or leave the IMAP host blank.';
                      }
                      if (validationError != null) {
                        setDialogState(() => dialogError = validationError);
                        return;
                      }
                      setDialogState(() {
                        dialogError = null;
                        saving = true;
                      });
                      try {
                        final payload = {
                          for (final key in controllers.keys)
                            key: controllers[key]!.text.trim(),
                          'smtp_port': smtpPort,
                          'imap_port': imapPort,
                          'starttls': starttls,
                        };
                        final saved =
                            await api.putJson('/api/email/config', payload);
                        if (!mounted || !context.mounted) return;
                        setState(() => emailData = saved);
                        setMessage(
                            'Email settings saved using Windows account-bound encryption.');
                        Navigator.pop(context, true);
                      } catch (error) {
                        if (!context.mounted) return;
                        setDialogState(() {
                          dialogError = error.toString().replaceFirst(
                                RegExp(r'^Exception: '),
                                '',
                              );
                          saving = false;
                        });
                      }
                    },
              child: Text(saving ? 'Saving…' : 'Save encrypted settings'),
            ),
          ],
        ),
      ),
    );
    if (save == true && mounted) setState(() {});
    for (final controller in controllers.values) {
      controller.dispose();
    }
  }

  Future<void> testEmail() async {
    if (testingEmailConnection) return;
    setState(() => testingEmailConnection = true);
    _showProgressFeedback('Testing email server connection…');
    String? failure;
    try {
      await api.postJson('/api/email/test', {});
    } catch (error) {
      failure = error.toString().replaceFirst(RegExp(r'^Exception: '), '');
    }
    if (!mounted) return;
    setState(() => testingEmailConnection = false);
    _showFeedback(
      failure == null
          ? 'SMTP connection test succeeded.'
          : 'Email connection failed: $failure',
      isError: failure != null,
    );
  }

  Future<void> syncEmailIntake() async {
    await runTask(() async {
      final result = await api.postJson('/api/email/intake/sync', {});
      await refreshAll(silent: true);
      setMessage(
        'Email intake: ${result['attachments']} attachment(s), ${result['failed']} failed.',
        isWarning: (result['failed'] as num? ?? 0) > 0,
      );
    }, progressMessage: 'Checking email for document attachments…');
  }

  Future<void> addEmailRule() async {
    late final Map<String, dynamic> typeResult;
    try {
      typeResult = await api.getJson('/api/email/types');
    } catch (error) {
      setMessage(_errorMessage(error), isError: true);
      return;
    }
    final types = (typeResult['document_types'] as List<dynamic>)
        .map((type) => type.toString())
        .toList();
    if (types.isEmpty || !mounted) return;
    final recipient = TextEditingController();
    var documentType = types.first;
    final rule = await showDialog<Map<String, String>>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Add automatic email action'),
          content: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: documentType,
                  items: types
                      .map((type) => DropdownMenuItem(
                            value: type,
                            child: Text(type),
                          ))
                      .toList(),
                  onChanged: (value) {
                    if (value != null) {
                      setDialogState(() => documentType = value);
                    }
                  },
                  decoration: const InputDecoration(labelText: 'Document type'),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: recipient,
                  keyboardType: TextInputType.emailAddress,
                  decoration:
                      const InputDecoration(labelText: 'Recipient email'),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, {
                'document_type': documentType,
                'recipient': recipient.text.trim(),
              }),
              child: const Text('Enable rule'),
            ),
          ],
        ),
      ),
    );
    recipient.dispose();
    if (rule == null) return;
    await runTask(() async {
      await api.postJson('/api/email/rules', rule);
      setMessage('Automatic email action saved.');
    });
  }

  Future<void> removeDriveSource(String folderId) async {
    await runTask(() async {
      await api.deleteJson('/api/drive/sources', {'folder_id': folderId});
      await refreshAll(silent: true);
      setMessage('Google Drive source removed.');
    });
  }

  Future<void> importMultipleDocuments() async {
    final result = await FilePicker.pickFiles(
      dialogTitle: 'Import documents',
      type: FileType.custom,
      allowedExtensions: [
        'pdf',
        'jpg',
        'jpeg',
        'png',
        'tif',
        'tiff',
        'docx',
        'html',
        'htm',
        'txt',
      ],
    );
    final paths =
        result.map((file) => file.path).whereType<String>().toList();
    if (paths.isEmpty || !mounted) return;
    final mode = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Import documents'),
        content: Text(
            '${paths.length} file(s) selected. Each file is limited to 50 MiB and the whole batch to 100 MiB.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel')),
          OutlinedButton(
              onPressed: () => Navigator.pop(context, 'inbox'),
              child: const Text('Save to inbox')),
          FilledButton(
              onPressed: () => Navigator.pop(context, 'process'),
              child: const Text('Process now')),
        ],
      ),
    );
    if (mode == null) return;
    await runTask(() async {
      final outcome = await api.importFiles(paths, mode);
      await refreshAll(silent: true);
      setMessage(mode == 'process'
          ? 'Import complete: ${outcome['imported']} processed, ${outcome['failed']} failed.'
          : 'Saved ${outcome['imported']} file(s) to the inbox. Use Process inbox when ready.',
          isWarning: (outcome['failed'] as num? ?? 0) > 0);
    }, progressMessage: mode == 'process'
        ? 'Importing and processing selected documents…'
        : 'Saving selected documents to the inbox…');
  }

  Future<void> processInbox() async {
    await runTask(() async {
      final result = await api.processInbox();
      await refreshAll(silent: true);
      setMessage(
        'Inbox processing complete: ${result['processed']} processed, ${result['failed']} failed.',
        isWarning: (result['failed'] as num? ?? 0) > 0,
      );
    }, progressMessage: 'Processing inbox documents…');
  }

  Future<void> _saveExportedBytes({
    required String dialogTitle,
    required String fileName,
    required Future<List<int>> Function() fetchBytes,
    required String successMessage,
    String progressMessage = 'Working…',
  }) async {
    await runTask(() async {
      final bytes = Uint8List.fromList(await fetchBytes());
      final saved = await FilePicker.saveFile(
        dialogTitle: dialogTitle,
        fileName: fileName,
        bytes: bytes,
      );
      if (saved != null) {
        setMessage(successMessage);
      }
    }, progressMessage: progressMessage);
  }

  Future<void> downloadSelected() async {
    final id = selectedDocumentId;
    if (id == null || selectedDocument == null) return;
    final filename =
        selectedDocument!['current_filename']?.toString() ?? 'document';
    await _saveExportedBytes(
      dialogTitle: 'Save document copy',
      fileName: filename,
      fetchBytes: () => api.getBytes('/api/documents/$id/download'),
      successMessage: 'Document copy saved.',
      progressMessage: 'Saving a copy of the document…',
    );
  }

  Future<void> printSelected() async {
    final id = selectedDocumentId;
    if (id == null) return;
    final choice = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Print authenticated document'),
        content: const Text(
          'DocVault adds a tamper-evident authentication mark and QR code with a cryptographic signature so any printed copy can be verified later.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          OutlinedButton.icon(
            icon: const Icon(Icons.download_rounded),
            label: const Text('Save authenticated PDF'),
            onPressed: () => Navigator.pop(context, 'save'),
          ),
          FilledButton.icon(
            icon: const Icon(Icons.print_rounded),
            label: const Text('Send to printer'),
            onPressed: () => Navigator.pop(context, 'print'),
          ),
        ],
      ),
    );
    if (choice == null) return;
    if (choice == 'save') {
      final docName =
          selectedDocument?['current_filename']?.toString() ?? 'document';
      final base = docName.contains('.')
          ? docName.substring(0, docName.lastIndexOf('.'))
          : docName;
      await _saveExportedBytes(
        dialogTitle: 'Save authenticated print copy',
        fileName: '${base}_authenticated.pdf',
        fetchBytes: () =>
            api.postBytes('/api/documents/$id/print?download=true', {}),
        successMessage: 'Authenticated PDF with security mark saved.',
        progressMessage: 'Generating authenticated print copy…',
      );
    } else {
      await runTask(() async {
        await api.postJson('/api/documents/$id/print', {});
        setMessage('Authenticated print copy sent to the default printer.');
      }, progressMessage: 'Sending to printer…');
    }
  }

  Future<void> _verifyPrintedCopy() async {
    final picked = await FilePicker.pickFile(
      dialogTitle: 'Select printed copy scan or photo to verify',
      type: FileType.custom,
      allowedExtensions: ['pdf', 'png', 'jpg', 'jpeg'],
    );
    final filePath = picked?.path;
    if (filePath == null) return;
    await runTask(() async {
      final request = http.MultipartRequest(
          'POST', api.uri('/api/documents/verify-printed-copy'));
      request.headers.addAll(api.headers);
      request.files.add(await http.MultipartFile.fromPath('file', filePath));
      final streamed = await request.send();
      final res = await http.Response.fromStream(streamed);
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      if (!mounted) return;
      final isVerified = data['verified'] == true;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          icon: Icon(
            isVerified ? Icons.verified_rounded : Icons.warning_amber_rounded,
            color:
                isVerified ? const Color(0xFF10B981) : const Color(0xFFEF4444),
            size: 44,
          ),
          title: Text(isVerified ? 'Document Verified' : 'Verification Alert'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                isVerified
                    ? 'This physical print is authentic and matches the original vault document.'
                    : 'The printed copy could not be verified or has been altered.',
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: isVerified
                      ? const Color(0xFFF0FDF4)
                      : const Color(0xFFFEF2F2),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: isVerified
                        ? const Color(0xFFBBF7D0)
                        : const Color(0xFFFECACA),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (data['document_id'] != null)
                      Text('Vault Document ID: #${data["document_id"]}'),
                    if (data['filename'] != null)
                      Text('Original file: ${data["filename"]}'),
                    if (data['printed_at'] != null)
                      Text('Printed at: ${data["printed_at"]}'),
                    if (data['size_class'] != null)
                      Text('Physical format: ${data["size_class"]}'),
                    const SizedBox(height: 4),
                    Text(
                      'Details: ${data["reason"] ?? data["status"]}',
                      style: TextStyle(
                        fontSize: 12,
                        color: isVerified
                            ? const Color(0xFF166534)
                            : const Color(0xFF991B1B),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Done'),
            ),
          ],
        ),
      );
    }, progressMessage: 'Verifying printed copy authentication mark…');
  }

  Future<void> _showPurposeShareDialog(int docId, String defaultName) async {
    final purposeController = TextEditingController(text: 'Bank KYC');
    final confirmed = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Share with Purpose Watermark'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'DocVault masks your sensitive ID numbers (such as Aadhaar) except the last four digits, and stamps a permanent purpose watermark across the document so it cannot be misused.',
              style: TextStyle(fontSize: 13, color: Color(0xFF475569)),
            ),
            const SizedBox(height: 14),
            TextField(
              controller: purposeController,
              decoration: const InputDecoration(
                labelText: 'Purpose of sharing',
                hintText: 'e.g., HDFC Home Loan, Rental Agreement',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 6,
              children: [
                'Bank KYC',
                'Home Loan',
                'Rental Agreement',
                'College Admission'
              ].map((p) {
                return ActionChip(
                  label: Text(p, style: const TextStyle(fontSize: 11)),
                  onPressed: () => purposeController.text = p,
                );
              }).toList(),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton.icon(
            icon: const Icon(Icons.share_rounded, size: 16),
            label: const Text('Create masked PDF'),
            onPressed: () {
              final p = purposeController.text.trim();
              if (p.isNotEmpty) Navigator.pop(ctx, p);
            },
          ),
        ],
      ),
    );
    if (confirmed == null || confirmed.isEmpty) return;

    final base = defaultName.contains('.')
        ? defaultName.substring(0, defaultName.lastIndexOf('.'))
        : defaultName;
    await _saveExportedBytes(
      dialogTitle: 'Save purpose-stamped document',
      fileName: '${base}_${confirmed.replaceAll(" ", "_")}_shared.pdf',
      fetchBytes: () => api.postBytes(
          '/api/documents/$docId/purpose-share', {'purpose': confirmed}),
      successMessage:
          'Purpose-stamped copy saved with sensitive data masked.',
      progressMessage: 'Applying purpose watermark and masking…',
    );
  }

  Future<void> _showConsistencyAuditDialog() async {
    await runTask(() async {
      final data = await api.getJson('/api/insights/consistency');
      if (!mounted) return;
      final docsCount = data['audited_documents'] as int? ?? 0;
      final discrepancies = data['discrepancies'] as List<dynamic>? ?? [];
      final matches = data['matches'] as List<dynamic>? ?? [];

      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Row(
            children: [
              Icon(Icons.fact_check_outlined, color: Color(0xFF2C8178)),
              SizedBox(width: 8),
              Text('Identity Consistency Audit'),
            ],
          ),
          content: SizedBox(
            width: 580,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Checked $docsCount identity documents for name and birthdate mismatches.',
                    style:
                        const TextStyle(fontSize: 13, color: Color(0xFF64748B)),
                  ),
                  const SizedBox(height: 14),
                  if (discrepancies.isEmpty)
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF0FDF4),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: const Color(0xFFBBF7D0)),
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.check_circle_rounded,
                              color: Color(0xFF16A34A)),
                          SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'All names and dates of birth match consistently across your vault documents!',
                              style: TextStyle(
                                  fontWeight: FontWeight.w600,
                                  color: Color(0xFF166534)),
                            ),
                          ),
                        ],
                      ),
                    )
                  else ...[
                    Text(
                      '${discrepancies.length} discrepancy / variation(s) detected:',
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    ...discrepancies.map((d) {
                      final item = d as Map<String, dynamic>;
                      final isHigh = item['severity'] == 'high';
                      return Card(
                        margin: const EdgeInsets.only(bottom: 8),
                        color: isHigh
                            ? const Color(0xFFFEF2F2)
                            : const Color(0xFFFFFBEB),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(10),
                          side: BorderSide(
                            color: isHigh
                                ? const Color(0xFFFECACA)
                                : const Color(0xFFFDE68A),
                          ),
                        ),
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Icon(
                                    isHigh
                                        ? Icons.error_outline
                                        : Icons.info_outline,
                                    size: 18,
                                    color: isHigh
                                        ? const Color(0xFFDC2626)
                                        : const Color(0xFFD97706),
                                  ),
                                  const SizedBox(width: 6),
                                  Expanded(
                                    child: Text(
                                      item['field']?.toString() ??
                                          'Field discrepancy',
                                      style: TextStyle(
                                        fontWeight: FontWeight.w700,
                                        fontSize: 13,
                                        color: isHigh
                                            ? const Color(0xFF991B1B)
                                            : const Color(0xFF92400E),
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 6),
                              Text(
                                item['details']?.toString() ?? '',
                                style: const TextStyle(fontSize: 12),
                              ),
                              if (item['recommendation'] != null) ...[
                                const SizedBox(height: 6),
                                Container(
                                  padding: const EdgeInsets.all(8),
                                  decoration: BoxDecoration(
                                    color: Colors.white.withValues(alpha: 0.6),
                                    borderRadius: BorderRadius.circular(6),
                                  ),
                                  child: Text(
                                    'Advice: ${item["recommendation"]}',
                                    style: const TextStyle(
                                        fontSize: 11,
                                        fontStyle: FontStyle.italic),
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                      );
                    }),
                  ],
                  if (matches.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Text(
                      'Verified matching fields (${matches.length}):',
                      style: const TextStyle(
                          fontWeight: FontWeight.w700, fontSize: 13),
                    ),
                    const SizedBox(height: 6),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: matches.map((m) {
                        final item = m as Map<String, dynamic>;
                        return Chip(
                          visualDensity: VisualDensity.compact,
                          avatar: const Icon(Icons.check,
                              size: 14, color: Color(0xFF16A34A)),
                          label: Text(
                              '${item["field"]}: ${item["value"]}',
                              style: const TextStyle(fontSize: 11)),
                        );
                      }).toList(),
                    ),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Close'),
            ),
          ],
        ),
      );
    }, progressMessage: 'Auditing cross-document consistency…');
  }

  Future<void> _showApplicationBundlesDialog() async {
    await runTask(() async {
      final data = await api.getJson('/api/bundles/checklists');
      if (!mounted) return;
      final lists = data['checklists'] as List<dynamic>? ?? [];

      await showDialog<void>(
        context: context,
        builder: (ctx) => StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Row(
                children: [
                  Icon(Icons.collections_bookmark_outlined,
                      color: Color(0xFF2C8178)),
                  SizedBox(width: 8),
                  Text('Application Checklists & Bundles'),
                ],
              ),
              content: SizedBox(
                width: 620,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Assemble complete document bundles for official Indian applications with an automatic cover manifest.',
                        style:
                            TextStyle(fontSize: 13, color: Color(0xFF64748B)),
                      ),
                      const SizedBox(height: 16),
                      ...lists.map((c) {
                        final item = c as Map<String, dynamic>;
                        final cid = item['id']?.toString() ?? '';
                        final title = item['title']?.toString() ?? '';
                        final desc = item['description']?.toString() ?? '';
                        final pct = (item['readiness_percentage'] as num?)
                                ?.toInt() ??
                            0;
                        final satisfied =
                            item['satisfied_count'] as int? ?? 0;
                        final total = item['total_slots'] as int? ?? 0;
                        final isComplete = pct == 100;

                        return Card(
                          margin: const EdgeInsets.only(bottom: 12),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12),
                            side: const BorderSide(color: Color(0xFFE2E8F0)),
                          ),
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            title,
                                            style: const TextStyle(
                                                fontWeight: FontWeight.w700,
                                                fontSize: 15),
                                          ),
                                          const SizedBox(height: 2),
                                          Text(desc,
                                              style: const TextStyle(
                                                  fontSize: 12,
                                                  color: Color(0xFF64748B))),
                                        ],
                                      ),
                                    ),
                                    Container(
                                      padding: const EdgeInsets.symmetric(
                                          horizontal: 10, vertical: 4),
                                      decoration: BoxDecoration(
                                        color: isComplete
                                            ? const Color(0xFFDCFCE7)
                                            : const Color(0xFFEFF6FF),
                                        borderRadius:
                                            BorderRadius.circular(10),
                                      ),
                                      child: Text(
                                        '$pct% Ready ($satisfied/$total)',
                                        style: TextStyle(
                                          fontWeight: FontWeight.w700,
                                          fontSize: 12,
                                          color: isComplete
                                              ? const Color(0xFF166534)
                                              : const Color(0xFF1D4ED8),
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 10),
                                ClipRRect(
                                  borderRadius: BorderRadius.circular(6),
                                  child: LinearProgressIndicator(
                                    value: pct / 100.0,
                                    minHeight: 6,
                                    backgroundColor: const Color(0xFFE2E8F0),
                                    valueColor: AlwaysStoppedAnimation<Color>(
                                      isComplete
                                          ? const Color(0xFF10B981)
                                          : const Color(0xFF2563EB),
                                    ),
                                  ),
                                ),
                                const SizedBox(height: 10),
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: FilledButton.icon(
                                    icon: const Icon(
                                        Icons.picture_as_pdf_rounded,
                                        size: 16),
                                    label: const Text('Export Bundle PDF'),
                                    onPressed: satisfied == 0
                                        ? null
                                        : () async {
                                            Navigator.pop(ctx);
                                            await _saveExportedBytes(
                                              dialogTitle:
                                                  'Save Application Bundle PDF',
                                              fileName: '${cid}_bundle.pdf',
                                              fetchBytes: () => api.postBytes(
                                                  '/api/bundles/$cid/export',
                                                  {}),
                                              successMessage:
                                                  'Application bundle with cover manifest exported.',
                                              progressMessage:
                                                  'Generating merged application bundle PDF…',
                                            );
                                          },
                                  ),
                                ),
                              ],
                            ),
                          ),
                        );
                      }),
                    ],
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx),
                  child: const Text('Close'),
                ),
              ],
            );
          },
        ),
      );
    }, progressMessage: 'Loading application checklists…');
  }

  Future<void> scanDocument() async {
    if (!mounted) return;
    final locationController = TextEditingController();
    var dpi = 300;
    final scanOptions = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Scan and file a document'),
          content: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'DocVault scans using your Windows scanner, reads and classifies the page, measures its physical size, then names and files it automatically. You can correct the result if needed.',
                ),
                const SizedBox(height: 18),
                DropdownButtonFormField<int>(
                  initialValue: dpi,
                  decoration: const InputDecoration(labelText: 'Scan quality'),
                  items: const [
                    DropdownMenuItem(
                        value: 200, child: Text('200 DPI · faster')),
                    DropdownMenuItem(
                        value: 300, child: Text('300 DPI · recommended')),
                    DropdownMenuItem(
                        value: 600, child: Text('600 DPI · finer detail')),
                  ],
                  onChanged: (value) {
                    if (value != null) setDialogState(() => dpi = value);
                  },
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: locationController,
                  maxLength: 100,
                  decoration: const InputDecoration(
                    labelText: 'Scanner location (optional)',
                    hintText: 'For example, Main office',
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'For an MFP on your network, use its Scan to Folder destination and add that shared folder in Folders.',
                  style: TextStyle(color: Colors.grey[700], fontSize: 12),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            FilledButton.icon(
              onPressed: () => Navigator.pop(context, {
                'dpi': dpi,
                'location': locationController.text.trim(),
              }),
              icon: const Icon(Icons.document_scanner_outlined),
              label: Text('Scan at $dpi DPI'),
            ),
          ],
        ),
      ),
    );
    locationController.dispose();
    if (scanOptions == null) return;
    final site = scanOptions['location'] as String;
    final selectedDpi = scanOptions['dpi'] as int;
    await runTask(() async {
      final result = await api.postJson('/api/scanner/scan', {
        'dpi': selectedDpi,
        if (site.isNotEmpty) 'location': site,
      });
      final documentId = result['document_id'] as int;
      await refreshAll(silent: true);
      await selectDocument(documentId);
      if (!mounted) return;
      final measuredSize =
          result['measured_size'] as Map<String, dynamic>? ?? {};
      final width = measuredSize['width_mm'];
      final height = measuredSize['height_mm'];
      final sizeText = width is num && height is num
          ? '${width.toStringAsFixed(1)} × ${height.toStringAsFixed(1)} mm (${measuredSize['class'] ?? 'size unknown'})'
          : 'Physical size could not be measured';
      final confidence =
          ((result['classification_confidence'] as num?)?.toDouble() ?? 0) *
              100;
      final processingStatus =
          result['processing_status']?.toString() ?? 'needs_review';
      final filename = selectedDocument?['current_filename']?.toString() ??
          result['filename'];
      final openDocument = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Scan complete'),
          content: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(filename?.toString() ?? 'Scanned document',
                    style: const TextStyle(fontWeight: FontWeight.w800)),
                const SizedBox(height: 10),
                Text('Type: ${result['document_type'] ?? 'Needs review'}'),
                Text('Filing: ${_documentStatusLabel(processingStatus)}'),
                Text('Match quality: ${confidence >= 85 ? "Verified Match" : confidence >= 70 ? "Probable Match" : "Review Recommended"}'),
                Text('Measured page/card: $sizeText'),
                Text('Scanner: ${result['dpi']} DPI'),
                const SizedBox(height: 8),
                const Text(
                  'The scan is now in your document library. Open it to review or correct the suggested name, type, and tags.',
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Done'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Open document'),
            ),
          ],
        ),
      );
      if (openDocument == true && mounted) {
        setState(() {
          selectedIndex = processingStatus == 'needs_review' ? 4 : 1;
        });
      }
      setMessage(
        'Scan saved: ${filename?.toString() ?? 'document'} · ${_documentStatusLabel(processingStatus)}.',
        isWarning:
            processingStatus == 'failed' || processingStatus == 'needs_review',
      );
    }, progressMessage: 'Scanning and filing your document…');
  }

  Future<void> exportMetadata() async {
    await _saveExportedBytes(
      dialogTitle: 'Export document metadata',
      fileName: 'docvault-metadata.csv',
      fetchBytes: () => api.getBytes('/api/export/documents.csv'),
      successMessage: 'Metadata CSV exported.',
    );
  }

  Future<void> exportSelectedArchive() async {
    final id = selectedDocumentId;
    if (id == null) return;
    await _saveExportedBytes(
      dialogTitle: 'Export selected document',
      fileName: 'docvault-document-$id.zip',
      fetchBytes: () => api.getBytes('/api/export/archive?ids=$id'),
      successMessage: 'Document archive exported.',
    );
  }

  Future<void> mergeDocuments() async {
    final mergeCandidates = _filteredDocuments;
    if (mergeCandidates.length < 2 || !mounted) return;
    final selected = <int>{if (selectedDocumentId != null) selectedDocumentId!};
    final ids = await showDialog<List<int>>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Merge documents into a PDF'),
          content: SizedBox(
            width: 480,
            height: 420,
            child: ListView(
              children: mergeCandidates.map((document) {
                final item = document as Map<String, dynamic>;
                final id = item['id'] as int;
                final filename =
                    item['current_filename']?.toString() ?? 'Document $id';
                return CheckboxListTile(
                  value: selected.contains(id),
                  title: Text(filename),
                  subtitle: Text(item['document_type']?.toString() ?? 'other'),
                  onChanged: (checked) => setDialogState(() {
                    if (checked == true) {
                      selected.add(id);
                    } else {
                      selected.remove(id);
                    }
                  }),
                );
              }).toList(),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: selected.length >= 2
                  ? () => Navigator.pop(context, selected.toList())
                  : null,
              child: const Text('Choose documents'),
            ),
          ],
        ),
      ),
    );
    if (ids == null || ids.length < 2) return;
    await _saveExportedBytes(
      dialogTitle: 'Save merged PDF',
      fileName: 'docvault-merged.pdf',
      fetchBytes: () => api.postBytes(
        '/api/documents/merge-pdf',
        {'ids': ids},
      ),
      successMessage: 'Merged ${ids.length} documents into a PDF.',
    );
  }

  Future<void> dryRunFolder(String folder) async {
    await runTask(() async {
      final result = await api.postJson('/api/organize/dry-run', {
        'folder': folder,
        'max_files': 50,
      });
      if (!mounted) return;
      final plans = result['plans'] as List<dynamic>? ?? [];
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Dry-run organization preview'),
          content: SizedBox(
            width: 560,
            height: 440,
            child: plans.isEmpty
                ? const Center(child: Text('No supported documents found.'))
                : ListView.builder(
                    itemCount: plans.length,
                    itemBuilder: (context, index) {
                      final plan = plans[index] as Map<String, dynamic>;
                      final error = plan['error']?.toString();
                      return ListTile(
                        dense: true,
                        title: Text(plan['filename']?.toString() ?? 'Document'),
                        subtitle: Text(error ??
                            '${plan['document_type']} · ${plan['decision']} · ${plan['proposed_filename']}\n${plan['proposed_folder']}'),
                        isThreeLine: error == null,
                      );
                    },
                  ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Close'),
            ),
          ],
        ),
      );
      final suffix = result['truncated'] == true ? ' (first 50 shown)' : '';
      setMessage(
          'Dry run complete: ${result['count']} file(s) previewed$suffix. No files were changed.');
    });
  }

  Future<void> createExpiryReminders() async {
    await runTask(() async {
      final result = await api.postJson('/api/expiry/reminders', {});
      await refreshAll(silent: true);
      setMessage('${result['created']} expiry reminder(s) created.');
    });
  }

  Future<void> updateReminder(int id, String status) async {
    await runTask(() async {
      await api.patchJson('/api/reminders/$id', {'status': status});
      await refreshAll(silent: true);
      setMessage('Reminder $status.');
    });
  }

  Future<void> askDocuments() async {
    final question = questionController.text.trim();
    if (question.length < 2 || assistantBusy) return;
    final history = chatMessages
        .where((message) =>
            message['role'] == 'user' || message['role'] == 'assistant')
        .toList()
        .reversed
        .take(8)
        .toList()
        .reversed
        .map((message) => {
              'role': message['role'],
              'content': message['content'],
            })
        .toList();
    setState(() {
      assistantBusy = true;
      questionController.clear();
      chatMessages.add({'role': 'user', 'content': question});
    });
    _scrollChatToEnd();
    _scrollFloatingChatToEnd();
    try {
      final response = await api.postJson('/api/ask', {
        'question': question,
        'history': history,
      });
      if (!mounted) return;
      setState(() {
        chatMessages.add({
          'role': 'assistant',
          'content':
              response['answer']?.toString() ?? 'No answer was returned.',
          'sources': response['sources'] as List<dynamic>? ?? [],
          'mode': response['mode'],
        });
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        chatMessages.add({
          'role': 'assistant',
          'content':
              'I couldn’t search your documents just now. Check that DocVault is running and try again.',
          'sources': <dynamic>[],
          'error': true,
        });
      });
    } finally {
      if (mounted) {
        setState(() => assistantBusy = false);
        _scrollChatToEnd();
        _scrollFloatingChatToEnd();
      }
    }
  }

  void _scrollChatToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (chatScrollController.hasClients) {
        chatScrollController.animateTo(
          chatScrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void _scrollFloatingChatToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (floatingChatScrollController.hasClients) {
        floatingChatScrollController.animateTo(
          floatingChatScrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void clearChat() {
    setState(chatMessages.clear);
  }

  Widget floatingAssistant() {
    final screenSize = MediaQuery.sizeOf(context);
    final panelWidth = (screenSize.width - 32).clamp(300.0, 410.0).toDouble();
    final panelHeight =
        (screenSize.height - 120).clamp(360.0, 560.0).toDouble();
    return Positioned(
      right: 20,
      bottom: 20,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          if (assistantChatOpen) ...[
            SizedBox(
              width: panelWidth,
              height: panelHeight,
              child: _floatingAssistantPanel(),
            ),
            const SizedBox(height: 14),
          ],
          Material(
            elevation: 8,
            shadowColor: const Color(0x552C8178),
            color: const Color(0xFF2C8178),
            borderRadius: BorderRadius.circular(18),
            child: InkWell(
              borderRadius: BorderRadius.circular(18),
              onTap: () => setState(() {
                assistantChatOpen = !assistantChatOpen;
                if (assistantChatOpen) _scrollFloatingChatToEnd();
              }),
              child: Padding(
                padding:
                    const EdgeInsets.symmetric(horizontal: 17, vertical: 12),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 38,
                      height: 38,
                      decoration: const BoxDecoration(
                        color: Colors.white,
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(
                        Icons.manage_search_rounded,
                        color: Color(0xFF2C8178),
                        size: 23,
                      ),
                    ),
                    const SizedBox(width: 12),
                    const Text(
                      'Ask DocVault',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Icon(
                      assistantChatOpen
                          ? Icons.keyboard_arrow_down_rounded
                          : Icons.arrow_outward_rounded,
                      color: Colors.white,
                      size: 18,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _floatingAssistantPanel() {
    return Material(
      elevation: 18,
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          Container(
            padding: const EdgeInsets.fromLTRB(16, 13, 10, 13),
            color: const Color(0xFF2C8178),
            child: Row(
              children: [
                const Icon(Icons.manage_search_rounded, color: Colors.white),
                const SizedBox(width: 9),
                const Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Ask DocVault',
                        style: TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                          fontSize: 15,
                        ),
                      ),
                      Text(
                        'Answers from your documents',
                        style:
                            TextStyle(color: Color(0xFFE5F3F0), fontSize: 11),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  tooltip: 'New chat',
                  onPressed:
                      assistantBusy || chatMessages.isEmpty ? null : clearChat,
                  icon: const Icon(Icons.add_comment_outlined,
                      color: Colors.white, size: 20),
                ),
                IconButton(
                  tooltip: 'Close chat',
                  onPressed: () => setState(() => assistantChatOpen = false),
                  icon: const Icon(Icons.close_rounded,
                      color: Colors.white, size: 20),
                ),
              ],
            ),
          ),
          Expanded(
            child: chatMessages.isEmpty
                ? const Center(
                    child: Padding(
                      padding: EdgeInsets.all(24),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.forum_outlined,
                              size: 38, color: Color(0xFF64748B)),
                          SizedBox(height: 12),
                          Text(
                            'Hi! Ask me a question about your documents.',
                            textAlign: TextAlign.center,
                            style: TextStyle(fontWeight: FontWeight.w700),
                          ),
                          SizedBox(height: 6),
                          Text(
                            'I’ll search your local document text and show the sources I used.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                                color: Color(0xFF64748B), fontSize: 12),
                          ),
                        ],
                      ),
                    ),
                  )
                : ListView.builder(
                    controller: floatingChatScrollController,
                    padding: const EdgeInsets.all(12),
                    itemCount: chatMessages.length + (assistantBusy ? 1 : 0),
                    itemBuilder: (context, index) {
                      if (index == chatMessages.length) {
                        return const Padding(
                          padding: EdgeInsets.all(10),
                          child: Row(
                            children: [
                              SizedBox(
                                width: 14,
                                height: 14,
                                child:
                                    CircularProgressIndicator(strokeWidth: 2),
                              ),
                              SizedBox(width: 8),
                              Text('Searching documents…',
                                  style: TextStyle(fontSize: 12)),
                            ],
                          ),
                        );
                      }
                      final item = chatMessages[index];
                      final isUser = item['role'] == 'user';
                      final sources = item['sources'] as List<dynamic>? ?? [];
                      return Align(
                        alignment: isUser
                            ? Alignment.centerRight
                            : Alignment.centerLeft,
                        child: Container(
                          constraints: const BoxConstraints(maxWidth: 330),
                          margin: const EdgeInsets.symmetric(vertical: 5),
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: isUser
                                ? const Color(0xFFE8EEFF)
                                : const Color(0xFFF3F6FA),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              SelectableText(
                                item['content']?.toString() ?? '',
                                style: const TextStyle(fontSize: 13),
                              ),
                              for (final sourceValue in sources)
                                if (sourceValue is Map<String, dynamic>)
                                  Container(
                                    width: double.infinity,
                                    margin: const EdgeInsets.only(top: 8),
                                    padding: const EdgeInsets.all(8),
                                    decoration: BoxDecoration(
                                      color: Colors.white,
                                      borderRadius: BorderRadius.circular(8),
                                      border: Border.all(
                                          color: const Color(0xFFE2E8F0)),
                                    ),
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          '[${sourceValue['document_id']}] ${sourceValue['filename'] ?? 'Document'}',
                                          style: const TextStyle(
                                              fontSize: 11,
                                              fontWeight: FontWeight.w700),
                                        ),
                                        const SizedBox(height: 3),
                                        Text(
                                          sourceValue['excerpt']?.toString() ??
                                              '',
                                          maxLines: 5,
                                          overflow: TextOverflow.ellipsis,
                                          style: const TextStyle(fontSize: 11),
                                        ),
                                      ],
                                    ),
                                  ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
          ),
          const Divider(height: 1),
          Padding(
            padding: const EdgeInsets.all(10),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: questionController,
                    enabled: !assistantBusy,
                    minLines: 1,
                    maxLines: 3,
                    maxLength: 500,
                    onSubmitted: (_) => askDocuments(),
                    decoration: InputDecoration(
                      hintText: 'Ask about your documents…',
                      counterText: '',
                      isDense: true,
                      contentPadding: const EdgeInsets.symmetric(
                          horizontal: 12, vertical: 11),
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.filled(
                  tooltip: 'Send question',
                  onPressed: assistantBusy ? null : askDocuments,
                  icon: const Icon(Icons.send_rounded, size: 19),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Future<T> _withProgressDialog<T>({
    required String title,
    required String message,
    required Future<T> Function() task,
  }) async {
    final dialog = showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (dialogContext) => AlertDialog(
        content: Row(
          children: [
            const SizedBox(
              width: 28,
              height: 28,
              child: CircularProgressIndicator(strokeWidth: 3),
            ),
            const SizedBox(width: 18),
            Expanded(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title,
                      style: const TextStyle(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 5),
                  Text(message),
                ],
              ),
            ),
          ],
        ),
      ),
    );
    await Future<void>.delayed(Duration.zero);
    try {
      return await task();
    } finally {
      if (mounted) {
        Navigator.of(context, rootNavigator: true).pop();
        await dialog;
      }
    }
  }

  Future<void> uploadDocument() async {
    final picked = await FilePicker.pickFile(
      dialogTitle: 'Upload a document',
      type: FileType.custom,
      allowedExtensions: [
        'pdf',
        'jpg',
        'jpeg',
        'png',
        'tif',
        'tiff',
        'docx',
        'html',
        'htm',
        'txt',
      ],
    );
    final path = picked?.path;
    if (path == null) return;
    if (!mounted) return;
    final filename = File(path).uri.pathSegments.last;
    await runTask(() async {
      final classification = await _withProgressDialog(
        title: 'Reading your document',
        message:
            'DocVault is identifying the document type. This may take a moment.',
        task: () => api.classifyFile(path),
      );
      if (!mounted) return;
      final duplicate = classification['duplicate'];
      if (duplicate is Map<String, dynamic>) {
        final openExisting = await showDialog<bool>(
          context: context,
          builder: (dialogContext) => AlertDialog(
            title: const Text('This document is already in DocVault'),
            content: Text(
              '${duplicate['filename'] ?? filename} is already stored. '
              'DocVault won’t add a second copy.',
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(dialogContext, false),
                child: const Text('Close'),
              ),
              FilledButton(
                onPressed: () => Navigator.pop(dialogContext, true),
                child: const Text('Open existing'),
              ),
            ],
          ),
        );
        if (!mounted) return;
        if (openExisting == true) {
          await refreshAll(silent: true);
          if (!mounted) return;
          setState(() => selectedIndex = 1);
          await selectDocument(duplicate['document_id'] as int);
          if (!mounted) return;
          setMessage('Opened the existing document.');
        }
        return;
      }

      final suggestedFilename =
          classification['proposed_filename']?.toString() ?? filename;
      final availableDocumentTypes =
          (classification['available_document_types'] as List<dynamic>? ?? [])
              .map((value) => value.toString())
              .toList();
      var selectedDocumentType = classification['document_type']?.toString();
      if (!availableDocumentTypes.contains(selectedDocumentType)) {
        selectedDocumentType = availableDocumentTypes.isEmpty
            ? null
            : availableDocumentTypes.first;
      }
      final matchedSignals =
          (classification['evidence'] as List<dynamic>? ?? [])
              .map((value) => value.toString())
              .map(
                (value) => value.replaceFirst(
                  RegExp(
                      r'^(keyword|regex|fields|validated|size|learned_keyword):'),
                  '',
                ),
              )
              .toList();
      final filenameController = TextEditingController(text: suggestedFilename);
      var selectedLocation = '';
      final previewFuture = api.previewFile(path);
      Map<String, String>? selectedMetadata;
      try {
        selectedMetadata = await showDialog<Map<String, String>>(
          context: context,
          builder: (dialogContext) => StatefulBuilder(
            builder: (context, setDialogState) => AlertDialog(
              title: const Text('Review before saving'),
              content: SizedBox(
                width: 480,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      FutureBuilder<Uint8List>(
                        future: previewFuture,
                        builder: (context, snapshot) => Container(
                          height: 210,
                          width: double.infinity,
                          alignment: Alignment.center,
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(
                              color: const Color(0xFFE2E8F0),
                            ),
                          ),
                          child: switch (snapshot.connectionState) {
                            ConnectionState.waiting =>
                              const CircularProgressIndicator(),
                            _ when snapshot.hasError => const Padding(
                                padding: EdgeInsets.all(16),
                                child: Text(
                                  'A preview could not be created, but you can still review the filing details.',
                                  textAlign: TextAlign.center,
                                ),
                              ),
                            _ when snapshot.hasData => Image.memory(
                                snapshot.data!,
                                fit: BoxFit.contain,
                                errorBuilder: (_, __, ___) => const Text(
                                  'Could not display the preview.',
                                ),
                              ),
                            _ => const Text('No preview available.'),
                          },
                        ),
                      ),
                      const SizedBox(height: 16),
                      Text(
                        'Match quality: ${((classification['confidence'] as num?)?.toDouble() ?? 0) >= 0.85 ? "Verified Match" : "Review Recommended"}',
                        style: const TextStyle(
                          color: Color(0xFF64748B),
                          fontSize: 12,
                        ),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<String>(
                        initialValue: selectedDocumentType,
                        decoration: const InputDecoration(
                          labelText: 'Document type',
                          helperText:
                              'Confirm or correct DocVault’s suggestion. Saving confirms your choice.',
                          border: OutlineInputBorder(),
                        ),
                        items: availableDocumentTypes
                            .map(
                              (type) => DropdownMenuItem(
                                value: type,
                                child: Text(type.replaceAll('_', ' ')),
                              ),
                            )
                            .toList(),
                        onChanged: availableDocumentTypes.isEmpty
                            ? null
                            : (value) => setDialogState(
                                  () => selectedDocumentType = value,
                                ),
                      ),
                      if (matchedSignals.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          'Matched: ${matchedSignals.join(', ')}',
                          style: const TextStyle(
                            color: Color(0xFF64748B),
                            fontSize: 11,
                          ),
                        ),
                      ],
                      const SizedBox(height: 14),
                      const Text(
                        'Saving confirms the selected type and filing location. This upload will not be sent to a second review queue.',
                        style: TextStyle(
                          color: Color(0xFF475569),
                          fontSize: 12,
                        ),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: filenameController,
                        onChanged: (_) => setDialogState(() {}),
                        decoration: const InputDecoration(
                          labelText: 'File name',
                          helperText: 'The original file extension is kept.',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      OutlinedButton.icon(
                        onPressed: () async {
                          final path =
                              await FilePicker.getDirectoryPath(
                            dialogTitle: 'Choose where to save this document',
                          );
                          if (path != null) {
                            setDialogState(() => selectedLocation = path);
                          }
                        },
                        icon: const Icon(Icons.folder_open_outlined),
                        label: Text(
                          selectedLocation.isEmpty
                              ? 'Choose save location'
                              : 'Change save location',
                        ),
                      ),
                      if (selectedLocation.isNotEmpty) ...[
                        const SizedBox(height: 6),
                        SelectableText(
                          selectedLocation,
                          style: const TextStyle(
                            color: Color(0xFF475569),
                            fontSize: 12,
                          ),
                        ),
                      ],
                      const SizedBox(height: 6),
                      const Text(
                        'DocVault will save the file directly in this folder, not in its organized folder.',
                        style: TextStyle(
                          color: Color(0xFF64748B),
                          fontSize: 12,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(dialogContext),
                  child: const Text('Cancel'),
                ),
                FilledButton(
                  onPressed: selectedLocation.isEmpty ||
                          selectedDocumentType == null ||
                          filenameController.text.trim().isEmpty
                      ? null
                      : () => Navigator.pop(dialogContext, {
                            'filename': filenameController.text.trim(),
                            'document_type': selectedDocumentType!,
                            'destination_path': selectedLocation,
                          }),
                  child: const Text('Confirm & save'),
                ),
              ],
            ),
          ),
        );
      } finally {
        filenameController.dispose();
      }
      final metadata = selectedMetadata;
      if (metadata == null) return;

      await _withProgressDialog(
        title: 'Saving your document',
        message: 'DocVault is saving it to ${metadata['destination_path']}.',
        task: () async {
          await api.uploadFile(
            path,
            filename: metadata['filename']!,
            documentType: metadata['document_type']!,
            destinationPath: metadata['destination_path']!,
          );
          await refreshAll(silent: true);
        },
      );
      setMessage('Document saved to ${metadata['destination_path']}.');
    }, showProgressFeedback: false);
  }

  String _dateQueryValue(DateTime? date) {
    if (date == null) return '';
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    return '${date.year}-$month-$day';
  }

  Future<void> search() async {
    await runTask(() async {
      final data = await api.getJson('/api/search', {
        'q': searchController.text.trim(),
        if (searchTag.isNotEmpty) 'tag': searchTag,
        if (searchSize.isNotEmpty) 'size': searchSize,
        if (searchFileType.isNotEmpty) 'file_type': searchFileType,
        if (searchDateFrom != null)
          'date_from': _dateQueryValue(searchDateFrom),
        if (searchDateTo != null) 'date_to': _dateQueryValue(searchDateTo),
      });
      var results = data['results'] as List<dynamic>? ?? [];
      if (documentSourceFilter != 'all') {
        results = results.where((document) {
          if (document is! Map<String, dynamic>) return false;
          final isDrive = _isDriveDocument(document);
          return documentSourceFilter == 'drive' ? isDrive : !isDrive;
        }).toList();
      }
      setState(() {
        searchResults = results;
        searchApplied = true;
        message = '${searchResults.length} search results.';
      });
    });
  }

  void resetSearch() {
    searchController.clear();
    setState(() {
      searchTag = '';
      searchSize = '';
      searchFileType = '';
      searchDateFrom = null;
      searchDateTo = null;
      documentSourceFilter = 'all';
      searchResults = [];
      searchApplied = false;
      selectedDocument = null;
      selectedDocumentId = null;
    });
  }

  Future<void> chooseSearchDate({required bool from}) async {
    final now = DateTime.now();
    final selected = await showDatePicker(
      context: context,
      initialDate: (from ? searchDateFrom : searchDateTo) ?? now,
      firstDate: DateTime(2000),
      lastDate: DateTime(now.year + 20),
    );
    if (selected == null) return;
    setState(() {
      if (from) {
        searchDateFrom = selected;
      } else {
        searchDateTo = selected;
      }
    });
  }

  Future<void> loadNamingSettings() async {
    await runTask(() async {
      final result = await api.getJson('/api/drive/document-settings');
      final settings =
          result['document_types'] as List<dynamic>? ?? <dynamic>[];
      setState(() {
        documentSettings = settings;
        if (documentSettings.isNotEmpty &&
            !documentSettings.any((item) =>
                (item as Map<String, dynamic>)['document_type'] ==
                selectedNamingDocumentType)) {
          selectedNamingDocumentType =
              (documentSettings.first as Map<String, dynamic>)['document_type']
                  .toString();
        }
        _loadSelectedNamingSettings();
        selectedIndex = 11;
      });
    });
  }

  void _loadSelectedNamingSettings() {
    final setting = documentSettings.whereType<Map<String, dynamic>>().where(
          (item) => item['document_type'] == selectedNamingDocumentType,
        );
    if (setting.isEmpty) {
      namingTemplateController.clear();
      keywordsController.clear();
      return;
    }
    final value = setting.first;
    namingTemplateController.text =
        value['filename_template']?.toString() ?? '';
    keywordsController.text =
        (value['custom_keywords'] as List<dynamic>? ?? []).join('\n');
  }

  Future<void> saveNamingSettings() async {
    final type = selectedNamingDocumentType;
    if (type.isEmpty) return;
    await runTask(() async {
      final saved = await api.putJson(
        '/api/drive/document-settings/${Uri.encodeComponent(type)}',
        {
          'filename_template': namingTemplateController.text.trim(),
          'keywords': keywordsController.text
              .split(RegExp(r'[\n,]'))
              .map((keyword) => keyword.trim())
              .where((keyword) => keyword.isNotEmpty)
              .toList(),
        },
      );
      setState(() {
        final index = documentSettings.indexWhere(
            (item) => (item as Map<String, dynamic>)['document_type'] == type);
        if (index >= 0) documentSettings[index] = saved;
        _loadSelectedNamingSettings();
      });
      setMessage('Naming template and keyword vocabulary saved.');
    });
  }

  Future<void> editSelectedTags() async {
    final id = selectedDocumentId;
    final document = selectedDocument;
    if (id == null || document == null) return;
    final tagsController = TextEditingController(
      text: (document['tags'] as List<dynamic>? ?? []).join(', '),
    );
    final tags = await showDialog<List<String>>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Edit document tags'),
        content: SizedBox(
          width: 420,
          child: TextField(
            controller: tagsController,
            minLines: 2,
            maxLines: 4,
            decoration: const InputDecoration(
              labelText: 'Tags',
              hintText: 'identity, travel, expiry',
              helperText: 'Separate tags with commas.',
            ),
          ),
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel')),
          FilledButton(
            onPressed: () => Navigator.pop(
              context,
              tagsController.text
                  .split(',')
                  .map((tag) => tag.trim())
                  .where((tag) => tag.isNotEmpty)
                  .toList(),
            ),
            child: const Text('Save tags'),
          ),
        ],
      ),
    );
    tagsController.dispose();
    if (tags == null) return;
    await runTask(() async {
      await api.putJson('/api/documents/$id/tags', {'tags': tags});
      await refreshAll(silent: true);
      await selectDocument(id);
      setMessage('Document tags updated.');
    });
  }

  Future<void> editSelectedMetadata() async {
    final id = selectedDocumentId;
    final document = selectedDocument;
    if (id == null || document == null) return;
    late final Map<String, dynamic> typeResult;
    try {
      typeResult = await api.getJson('/api/email/types');
    } catch (error) {
      setMessage(_errorMessage(error), isError: true);
      return;
    }
    final types = (typeResult['document_types'] as List<dynamic>? ?? [])
        .map((type) => type.toString())
        .toList();
    if (types.isEmpty || !mounted) return;
    final filenameController = TextEditingController(
      text: document['current_filename']?.toString() ?? '',
    );
    var documentType = document['document_type']?.toString() ?? types.first;
    if (!types.contains(documentType)) documentType = types.first;
    final corrected = await showDialog<Map<String, String>>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Correct filing details'),
          content: SizedBox(
            width: 440,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(
                  controller: filenameController,
                  decoration: const InputDecoration(
                    labelText: 'Filename',
                    helperText: 'Keep the original extension.',
                  ),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: documentType,
                  decoration: const InputDecoration(labelText: 'Document type'),
                  items: types
                      .map((type) => DropdownMenuItem(
                            value: type,
                            child: Text(type),
                          ))
                      .toList(),
                  onChanged: (value) {
                    if (value != null) {
                      setDialogState(() => documentType = value);
                    }
                  },
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('Cancel')),
            FilledButton(
              onPressed: () => Navigator.pop(context, {
                'filename': filenameController.text.trim(),
                'document_type': documentType,
              }),
              child: const Text('Save correction'),
            ),
          ],
        ),
      ),
    );
    filenameController.dispose();
    if (corrected == null) return;
    final oldFilename = document['current_filename']?.toString() ?? '';
    final oldExtensionIndex = oldFilename.lastIndexOf('.');
    final extension =
        oldExtensionIndex > 0 ? oldFilename.substring(oldExtensionIndex) : '';
    var requestedFilename = corrected['filename']!.trim();
    if (requestedFilename.isEmpty) {
      setMessage('Enter a filename before saving the correction.',
          isError: true);
      return;
    }
    final requestedExtensionIndex = requestedFilename.lastIndexOf('.');
    final requestedExtension = requestedExtensionIndex > 0
        ? requestedFilename.substring(requestedExtensionIndex)
        : '';
    if (requestedExtension.isEmpty) {
      requestedFilename = '$requestedFilename$extension';
    } else if (requestedExtension.toLowerCase() != extension.toLowerCase()) {
      setMessage('Keep the original file extension: $extension',
          isError: true);
      return;
    }
    corrected['filename'] = requestedFilename;
    await runTask(() async {
      await api.postJson('/api/review/$id/correct', corrected);
      await refreshAll(silent: true);
      await selectDocument(id);
      setMessage('Document renamed and filed using your correction.');
    });
  }

  Future<void> emailSelected() async {
    final id = selectedDocumentId;
    if (id == null) return;
    final documentName =
        selectedDocument?['current_filename']?.toString() ?? 'document';
    final recipient = TextEditingController();
    final subject =
        TextEditingController(text: 'DocVault document: $documentName');
    final body = TextEditingController();
    final payload = await showDialog<Map<String, String>>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Email document'),
        content: SizedBox(
          width: 440,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: recipient,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(labelText: 'Recipient email'),
              ),
              TextField(
                controller: subject,
                decoration: const InputDecoration(labelText: 'Subject'),
              ),
              TextField(
                controller: body,
                minLines: 2,
                maxLines: 4,
                decoration: const InputDecoration(labelText: 'Message'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel')),
          FilledButton(
            onPressed: () => Navigator.pop(context, {
              'recipient': recipient.text.trim(),
              'subject': subject.text.trim(),
              'body': body.text.trim(),
            }),
            child: const Text('Send'),
          ),
        ],
      ),
    );
    recipient.dispose();
    subject.dispose();
    body.dispose();
    if (payload == null) return;
    await runTask(() async {
      await api.postJson('/api/email/send/$id', payload);
      setMessage('Document emailed to ${payload['recipient']}.');
    });
  }

  Future<void> selectDocument(int id) async {
    await runTask(() async {
      final data = await api.getJson('/api/documents/$id');
      setState(() {
        if (selectedDocumentId != id) {
          revealedAadhaarDocumentId = null;
          revealedAadhaar = null;
        }
        selectedDocumentId = id;
        selectedDocument = data;
      });
    }, showLoader: false);
  }

  Future<void> revealSelectedAadhaar() async {
    final id = selectedDocumentId;
    if (id == null) return;
    await runTask(() async {
      final response =
          await api.postJson('/api/documents/$id/reveal-sensitive', {});
      setState(() {
        revealedAadhaarDocumentId = id;
        revealedAadhaar = response['fields']?['aadhaar_number']?.toString();
      });
    }, showLoader: false);
  }

  void hideSelectedAadhaar() {
    setState(() {
      revealedAadhaarDocumentId = null;
      revealedAadhaar = null;
    });
  }

  Future<void> approveSelected() async {
    final id = selectedDocumentId;
    if (id == null) return;
    await runTask(() async {
      await api.postJson('/api/review/$id/approve', {});
      await refreshAll(silent: true);
      await selectDocument(id);
      setMessage('Document approved.');
    });
  }

  Future<void> reprocessSelected() async {
    final id = selectedDocumentId;
    if (id == null) return;
    await runTask(() async {
      await api.postJson('/api/documents/$id/reprocess', {});
      await refreshAll(silent: true);
      await selectDocument(id);
      setMessage('Document reprocessed.');
    });
  }

  Future<void> runTask(
    Future<void> Function() task, {
    bool showLoader = true,
    bool showProgressFeedback = true,
    String progressMessage = 'Working…',
  }) async {
    final feedbackRevision = _feedbackRevision;
    if (showLoader) {
      setState(() => loading = true);
      if (showProgressFeedback) _showProgressFeedback(progressMessage);
    }
    try {
      await task();
      if (showLoader && _feedbackRevision == feedbackRevision) {
        setMessage('Completed successfully.');
      }
    } catch (error) {
      setMessage(_errorMessage(error), isError: true);
    } finally {
      if (showLoader && mounted) setState(() => loading = false);
    }
  }

  String _errorMessage(Object error) =>
      error.toString().replaceFirst(RegExp(r'^Exception: '), '');

  void setMessage(
    String value, {
    bool isError = false,
    bool isWarning = false,
  }) {
    _feedbackRevision++;
    if (mounted) setState(() => message = value);
    _showFeedback(value, isError: isError, isWarning: isWarning);
  }

  void _showProgressFeedback(String value) {
    if (!mounted) return;
    final messenger = ScaffoldMessenger.maybeOf(context);
    if (messenger == null) return;
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          duration: const Duration(hours: 1),
          backgroundColor: const Color(0xFF245A54),
          content: Row(
            children: [
              const SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  color: Colors.white,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(child: Text(value)),
            ],
          ),
        ),
      );
  }

  void _showFeedback(
    String value, {
    bool isError = false,
    bool isWarning = false,
  }) {
    if (!mounted) return;
    final messenger = ScaffoldMessenger.maybeOf(context);
    if (messenger == null) return;
    final color = isError
        ? const Color(0xFFB42318)
        : isWarning
            ? const Color(0xFFB45309)
            : const Color(0xFF2C8178);
    final icon = isError
        ? Icons.error_outline_rounded
        : isWarning
            ? Icons.warning_amber_rounded
            : Icons.check_circle_outline_rounded;
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          duration: const Duration(seconds: 6),
          backgroundColor: color,
          content: Row(
            children: [
              Icon(icon, color: Colors.white),
              const SizedBox(width: 10),
              Expanded(child: Text(value)),
            ],
          ),
        ),
      );
  }

  Future<void> showConnectionSettings() async {
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Connect to DocVault'),
        content: SizedBox(
          width: 420,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                  'These settings connect the app to your local document service.'),
              const SizedBox(height: 18),
              textField(baseUrlController, 'Backend URL'),
              const SizedBox(height: 12),
              textField(tokenController, 'API token', obscure: true),
            ],
          ),
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel')),
          FilledButton(
            onPressed: loading
                ? null
                : () {
                    Navigator.pop(context);
                    refreshAll();
                  },
            child: const Text('Connect'),
          ),
        ],
      ),
    );
  }

  Widget _navigationItem(String label, IconData icon, int page) {
    final selected = page == 9
        ? ![0, 1, 3, 4].contains(selectedIndex)
        : selectedIndex == page;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 3),
      child: Material(
        color: Colors.transparent,
        child: ListTile(
          selected: selected,
          selectedColor: const Color(0xFF2C8178),
          selectedTileColor: const Color(0xFFE5F3F0),
          shape:
              RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          leading: Icon(icon, size: 21),
          title: Text(label,
              style:
                  const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
          onTap: () => setState(() => selectedIndex = page),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF7FAF9),
      body: SafeArea(
        child: Stack(
          children: [
            Row(
              children: [
                Container(
                  width: 210,
                  decoration: const BoxDecoration(
                    color: Colors.white,
                    border: Border(right: BorderSide(color: Color(0xFFE8EAF1))),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.fromLTRB(22, 23, 18, 24),
                        child: Row(
                          children: [
                            ClipRRect(
                              borderRadius:
                                  const BorderRadius.all(Radius.circular(8)),
                              child: Image.asset(
                                'assets/docvault_icon.png',
                                width: 30,
                                height: 30,
                              ),
                            ),
                            const SizedBox(width: 10),
                            const Expanded(
                              child: Text(
                                'DocVault',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                    fontSize: 19, fontWeight: FontWeight.w800),
                              ),
                            ),
                          ],
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 22),
                        child: Text('WORKSPACE',
                            style: TextStyle(
                                fontSize: 10,
                                letterSpacing: 1.2,
                                color: Colors.grey[500],
                                fontWeight: FontWeight.w800)),
                      ),
                      const SizedBox(height: 8),
                      _navigationItem('Home', Icons.home_outlined, 0),
                      _navigationItem(
                          'Documents', Icons.description_outlined, 1),
                      _navigationItem(
                          'Review', Icons.fact_check_outlined, 4),
                      _navigationItem('Search', Icons.search_rounded, 5),
                      _navigationItem('More', Icons.grid_view_rounded, 9),
                      const Spacer(),
                      Padding(
                        padding: const EdgeInsets.fromLTRB(20, 12, 20, 18),
                        child: Row(
                          children: [
                            Icon(
                              Icons.circle,
                              size: 9,
                              color: status == null
                                  ? const Color(0xFF94A3B8)
                                  : const Color(0xFF16A34A),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                status == null
                                    ? 'Not connected'
                                    : 'Connected locally',
                                style: TextStyle(
                                    fontSize: 12, color: Colors.grey[700]),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  child: Column(
                    children: [
                      header(),
                      Expanded(
                        child: Padding(
                          padding: const EdgeInsets.fromLTRB(26, 22, 26, 22),
                          child: IndexedStack(
                            index: selectedIndex,
                            children: [
                              dashboardPage(),
                              documentsPage(),
                              categoriesPage(),
                              foldersPage(),
                              reviewPage(),
                              searchPage(),
                              expiryPage(),
                              activityPage(),
                              settingsPage(),
                              morePage(),
                              remindersPage(),
                              namingSettingsPage(),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            floatingAssistant(),
          ],
        ),
      ),
    );
  }

  Widget header() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 13),
      decoration: const BoxDecoration(
          color: Colors.white,
          border: Border(bottom: BorderSide(color: Color(0xFFE8EAF1)))),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(_pageTitle,
                    style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        color: Color(0xFF111827))),
                const SizedBox(height: 2),
                Text('Your private document workspace',
                    style: TextStyle(color: Colors.grey[600], fontSize: 12)),
              ],
            ),
          ),
          TextButton.icon(
            onPressed: showConnectionSettings,
            icon: Icon(
                status == null
                    ? Icons.link_rounded
                    : Icons.check_circle_outline,
                size: 18),
            label: Text(status == null ? 'Connect' : 'Connected'),
          ),
          const SizedBox(width: 8),
          IconButton(
            tooltip: 'Refresh',
            onPressed: loading ? null : refreshAll,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
    );
  }

  String get _pageTitle => switch (selectedIndex) {
        0 => 'Home',
        1 => 'Documents',
        2 => 'Categories',
        3 => 'Watched folders',
        4 => 'Review documents',
        5 => 'Search',
        6 => 'Expiry tracking',
        7 => 'Activity',
        8 => 'Settings',
        10 => 'Reminders',
        _ => 'More',
      };

  String _documentStatusLabel(String status) => switch (status) {
        'processed' => 'Filed automatically',
        'approved' => 'Saved with your confirmation',
        'needs_review' || 'review_recommended' => 'Ready for your review',
        'processing' => 'Still processing',
        'failed' => 'Processing failed',
        _ => status.replaceAll('_', ' '),
      };

  bool _isDriveDocument(Map<String, dynamic> document) {
    final originalPath = (document['original_path'] ?? '')
        .toString()
        .replaceAll('\\', '/')
        .toLowerCase();
    return originalPath.split('/').contains('drive_imports');
  }

  bool _matchesCategory(String docType, String category) {
    if (category == 'all') return true;
    final dt = docType.toLowerCase();
    switch (category) {
      case 'identity':
        return dt.contains('aadhaar') ||
            dt.contains('pan') ||
            dt.contains('passport') ||
            dt.contains('licence') ||
            dt.contains('license') ||
            dt.contains('voter') ||
            dt.contains('identity') ||
            dt.contains('caste') ||
            dt.contains('domicile');
      case 'education':
        return dt.contains('marksheet') ||
            dt.contains('degree') ||
            dt.contains('certificate') ||
            dt.contains('resume') ||
            dt.contains('college') ||
            dt.contains('leaving') ||
            dt.contains('academic') ||
            dt.contains('education');
      case 'financial':
        return dt.contains('bill') ||
            dt.contains('invoice') ||
            dt.contains('electricity') ||
            dt.contains('statement') ||
            dt.contains('salary') ||
            dt.contains('tax') ||
            dt.contains('financial');
      case 'medical':
        return dt.contains('medical') ||
            dt.contains('health') ||
            dt.contains('hospital') ||
            dt.contains('insurance') ||
            dt.contains('prescription');
      case 'other':
        return !_matchesCategory(dt, 'identity') &&
            !_matchesCategory(dt, 'education') &&
            !_matchesCategory(dt, 'financial') &&
            !_matchesCategory(dt, 'medical');
      default:
        return true;
    }
  }

  int _categoryCount(String category) {
    if (category == 'all') return documents.length;
    return documents.where((d) {
      if (d is! Map<String, dynamic>) return false;
      final dt = (d['document_type'] ?? 'other').toString();
      return _matchesCategory(dt, category);
    }).length;
  }

  List<dynamic> get _filteredDocuments {
    final sourceDocuments = searchApplied ? searchResults : documents;
    var filtered = sourceDocuments;
    if (documentSourceFilter != 'all') {
      filtered = filtered.where((document) {
        if (document is! Map<String, dynamic>) return false;
        final isDrive = _isDriveDocument(document);
        return documentSourceFilter == 'drive' ? isDrive : !isDrive;
      }).toList();
    }
    if (selectedCategoryFolder != 'all') {
      filtered = filtered.where((document) {
        if (document is! Map<String, dynamic>) return false;
        final dt = (document['document_type'] ?? 'other').toString();
        return _matchesCategory(dt, selectedCategoryFolder);
      }).toList();
    }
    return filtered;
  }

  Widget _processingStatusCard({
    required String title,
    required String detail,
    required String statusLabel,
    required IconData icon,
    required Color color,
    required VoidCallback onTap,
    String? currentFile,
  }) {
    return Expanded(
      child: Material(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(16),
          child: Container(
            constraints: const BoxConstraints(minHeight: 92),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFE5E7EB)),
            ),
            child: Row(
              children: [
                Container(
                  width: 40,
                  height: 40,
                  decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(icon, color: color, size: 21),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(title,
                          style: const TextStyle(
                              fontWeight: FontWeight.w800, fontSize: 13)),
                      const SizedBox(height: 3),
                      Text(detail,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style:
                              TextStyle(color: Colors.grey[700], fontSize: 12)),
                      if (currentFile != null && currentFile.isNotEmpty)
                        Text(
                          currentFile,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style:
                              TextStyle(color: Colors.grey[500], fontSize: 11),
                        ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                _miniBadge(
                  statusLabel,
                  color.withValues(alpha: 0.1),
                  color,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _processingOverview() {
    final localProcessing = documents.where((document) {
      return document is Map<String, dynamic> &&
          document['status'] == 'processing' &&
          !_isDriveDocument(document);
    }).toList();
    final activeDriveSources = driveSources
        .whereType<Map<String, dynamic>>()
        .where((source) =>
            source['sync_status'] == 'queued' ||
            source['sync_status'] == 'running')
        .toList();
    final processingCount = localProcessing.length;
    final driveProcessed = activeDriveSources.fold<int>(
      0,
      (total, source) =>
          total + ((source['sync_processed'] as num?)?.toInt() ?? 0),
    );
    final driveTotal = activeDriveSources.fold<int>(
      0,
      (total, source) => total + ((source['sync_total'] as num?)?.toInt() ?? 0),
    );
    final driveCurrentFile = activeDriveSources.length == 1
        ? activeDriveSources.first['sync_current_file']?.toString()
        : null;
    final connectedDriveFolders = driveSources.length;
    final driveDetail = status == null
        ? 'Connect to DocVault to see Drive sync'
        : activeDriveSources.isNotEmpty
            ? activeDriveSources
                    .any((source) => source['sync_status'] == 'running')
                ? driveTotal > 0
                    ? 'Processing $driveProcessed of $driveTotal files'
                    : 'Scanning approved Drive folders'
                : 'Drive sync is queued'
            : connectedDriveFolders > 0
                ? '$connectedDriveFolders approved ${connectedDriveFolders == 1 ? 'folder' : 'folders'} · idle'
                : 'No approved Drive folders';
    final driveStatus = status == null
        ? 'Offline'
        : activeDriveSources.isNotEmpty
            ? 'Syncing'
            : connectedDriveFolders > 0
                ? 'Ready'
                : 'Not set up';
    final localCurrentFile = processingCount == 1
        ? (localProcessing.first as Map<String, dynamic>)['current_filename']
            ?.toString()
        : null;

    return Row(
      children: [
        _processingStatusCard(
          title: 'On this device',
          detail: status == null
              ? 'Connect to DocVault to see local processing'
              : processingCount > 0
                  ? '$processingCount ${processingCount == 1 ? 'document' : 'documents'} processing locally'
                  : 'No local documents processing',
          statusLabel: status == null
              ? 'Offline'
              : processingCount > 0
                  ? 'Processing'
                  : 'Ready',
          icon: Icons.computer_outlined,
          color: const Color(0xFF2C8178),
          currentFile: localCurrentFile,
          onTap: () => setState(() {
            documentSourceFilter = 'local';
            selectedIndex = 1;
          }),
        ),
        if (connectedDriveFolders > 0) ...[
          const SizedBox(width: 12),
          _processingStatusCard(
            title: 'Google Drive',
            detail: driveDetail,
            statusLabel: driveStatus,
            icon: Icons.cloud_outlined,
            color: const Color(0xFF2563EB),
            currentFile: driveCurrentFile,
            onTap: () => setState(() => selectedIndex = 3),
          ),
        ],
      ],
    );
  }

  Widget dashboardPage() {
    final data = dashboardData ?? {};
    final recentDocs = data['recent_documents'] as List<dynamic>? ??
        documents.take(6).toList();
    final totalDocuments =
        data['documents'] ?? status?['documents'] ?? documents.length;
    final reviewCount =
        data['review'] ?? status?['review_items'] ?? reviewItems.length;
    final today = DateTime.now().toIso8601String().substring(0, 10);
    final dueReminders = reminderItems.where((item) {
      final reminder = item as Map<String, dynamic>;
      return (reminder['reminder_date']?.toString() ?? '9999-12-31')
              .compareTo(today) <=
          0;
    }).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (dueReminders.isNotEmpty) ...[
          Material(
            color: const Color(0xFFFFF7ED),
            borderRadius: BorderRadius.circular(14),
            child: ListTile(
              leading: const Icon(Icons.notifications_active_outlined,
                  color: Color(0xFFC2410C)),
              title: Text('${dueReminders.length} reminder(s) need attention'),
              subtitle: Text(
                  (dueReminders.first as Map<String, dynamic>)['message']
                          ?.toString() ??
                      'Open reminders to review due items.'),
              trailing: TextButton(
                onPressed: () => setState(() => selectedIndex = 10),
                child: const Text('Review'),
              ),
            ),
          ),
          const SizedBox(height: 12),
        ],
        Container(
          width: double.infinity,
          padding: const EdgeInsets.fromLTRB(24, 20, 24, 20),
          decoration: BoxDecoration(
            color: const Color(0xFFE5F3F0),
            borderRadius: BorderRadius.circular(18),
          ),
          child: Row(
            children: [
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Your documents, in order.',
                        style: TextStyle(
                            fontSize: 23,
                            fontWeight: FontWeight.w800,
                            color: Color(0xFF245A54))),
                    SizedBox(height: 5),
                    Text(
                        'Add a folder to sort documents automatically, or upload one to get started.',
                        style: TextStyle(color: Color(0xFF4B5563))),
                  ],
                ),
              ),
              const SizedBox(width: 18),
              FilledButton.icon(
                onPressed: loading ? null : pickFolder,
                icon: const Icon(Icons.create_new_folder_outlined),
                label: const Text('Choose a folder'),
              ),
              const SizedBox(width: 8),
              OutlinedButton.icon(
                onPressed: loading ? null : uploadDocument,
                icon: const Icon(Icons.upload_file_outlined),
                label: const Text('Upload'),
              ),
              const SizedBox(width: 8),
              OutlinedButton.icon(
                onPressed: loading ? null : scanDocument,
                icon: const Icon(Icons.document_scanner_outlined),
                label: const Text('Scan'),
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),
        Row(
          children: [
            _summaryCount(
                '$totalDocuments', 'documents', Icons.description_outlined),
            const SizedBox(width: 20),
            _summaryCount(
                '$reviewCount', 'to review', Icons.fact_check_outlined),
            const Spacer(),
            if (folders.isNotEmpty)
              Flexible(
                child: Text(
                  'Watching ${folders.length} ${folders.length == 1 ? 'folder' : 'folders'}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: Colors.grey[600], fontSize: 12),
                ),
              ),
          ],
        ),
        const SizedBox(height: 12),
        _processingOverview(),
        const SizedBox(height: 12),
        Expanded(
          child: _simplePanel(
            title: 'Recent documents',
            child: recentDocs.isEmpty
                ? _gettingStarted()
                : documentTable(recentDocs),
          ),
        ),
      ],
    );
  }

  Widget _summaryCount(String value, String label, IconData icon) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 17, color: const Color(0xFF2C8178)),
        const SizedBox(width: 7),
        Text(value,
            style: const TextStyle(
                fontWeight: FontWeight.w800, color: Color(0xFF111827))),
        const SizedBox(width: 4),
        Text(label, style: TextStyle(fontSize: 12, color: Colors.grey[600])),
      ],
    );
  }

  Widget _gettingStarted() {
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 480),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              padding: const EdgeInsets.all(16),
              decoration: const BoxDecoration(
                  color: Color(0xFFE5F3F0), shape: BoxShape.circle),
              child: const Icon(Icons.folder_open_outlined,
                  size: 32, color: Color(0xFF2C8178)),
            ),
            const SizedBox(height: 14),
            const Text('Start with a folder or a document',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
            const SizedBox(height: 8),
            Text(
              'Choose a local folder to watch for new documents, or upload a file. DocVault keeps your files on this computer.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.grey[600], height: 1.5),
            ),
          ],
        ),
      ),
    );
  }

  Widget morePage() {
    return Align(
      alignment: Alignment.topLeft,
      child: SizedBox(
        width: 760,
        child: ListView(
          children: [
            const Text(
              'Folders and reminders',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 12),
            Card(
              child: ListTile(
                leading: const Icon(Icons.folder_open_outlined),
                title: const Text('Watched folders'),
                subtitle:
                    const Text('Choose which local folders DocVault checks'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => setState(() => selectedIndex = 3),
              ),
            ),
            Card(
              child: ListTile(
                leading: const Icon(Icons.event_available_outlined),
                title: const Text('Expiry & reminders'),
                subtitle: const Text('See documents that may need attention'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => setState(() => selectedIndex = 6),
              ),
            ),
            const SizedBox(height: 20),
            const Text(
              'Security & Application Tools',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 12),
            Card(
              child: ListTile(
                leading: const Icon(Icons.qr_code_scanner_rounded, color: Color(0xFF2C8178)),
                title: const Text('Verify a printed copy'),
                subtitle: const Text('Scan or upload a photo of a printed page to verify its physical security mark'),
                trailing: const Icon(Icons.chevron_right),
                onTap: _verifyPrintedCopy,
              ),
            ),
            Card(
              child: ListTile(
                leading: const Icon(Icons.fact_check_outlined, color: Color(0xFF2C8178)),
                title: const Text('Identity consistency audit'),
                subtitle: const Text('Check for spelling variations and birthdate mismatches across all documents'),
                trailing: const Icon(Icons.chevron_right),
                onTap: _showConsistencyAuditDialog,
              ),
            ),
            Card(
              child: ListTile(
                leading: const Icon(Icons.collections_bookmark_outlined, color: Color(0xFF2C8178)),
                title: const Text('Application checklists & bundles'),
                subtitle: const Text('Track readiness and export single-click PDF packages for Passport, Loan & KYC'),
                trailing: const Icon(Icons.chevron_right),
                onTap: _showApplicationBundlesDialog,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget namingSettingsPage() {
    final types = documentSettings
        .whereType<Map<String, dynamic>>()
        .map((item) => item['document_type'].toString())
        .toList();
    final selectedTypeExists = types.contains(selectedNamingDocumentType);
    return Align(
      alignment: Alignment.topLeft,
      child: SizedBox(
        width: 760,
        child: _simplePanel(
          title: 'Automatic naming & vocabulary',
          child: types.isEmpty
              ? Center(
                  child: FilledButton.icon(
                    onPressed: loading ? null : loadNamingSettings,
                    icon: const Icon(Icons.refresh_rounded),
                    label: const Text('Load document types'),
                  ),
                )
              : ListView(
                  children: [
                    const Text(
                      'Templates use fields extracted from each document. Missing values fall back to the safe automatic filename. Separate custom recognition keywords with commas or new lines.',
                      style: TextStyle(color: Color(0xFF64748B), height: 1.4),
                    ),
                    const SizedBox(height: 18),
                    DropdownButtonFormField<String>(
                      initialValue: selectedTypeExists
                          ? selectedNamingDocumentType
                          : null,
                      decoration:
                          const InputDecoration(labelText: 'Document type'),
                      items: types
                          .map((type) => DropdownMenuItem(
                                value: type,
                                child: Text(type),
                              ))
                          .toList(),
                      onChanged: (value) {
                        if (value == null) return;
                        setState(() {
                          selectedNamingDocumentType = value;
                          _loadSelectedNamingSettings();
                        });
                      },
                    ),
                    const SizedBox(height: 14),
                    TextField(
                      controller: namingTemplateController,
                      decoration: const InputDecoration(
                        labelText: 'Filename template',
                        hintText:
                            'PAN_{number} or MarkSheet_{name}_{exam}_{year}',
                        helperText:
                            'Available fields depend on the selected document type.',
                      ),
                    ),
                    const SizedBox(height: 14),
                    TextField(
                      controller: keywordsController,
                      minLines: 4,
                      maxLines: 8,
                      decoration: const InputDecoration(
                        labelText: 'Extra recognition keywords',
                        hintText: 'permanent account number\nincome tax',
                        alignLabelWithHint: true,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Align(
                      alignment: Alignment.centerLeft,
                      child: FilledButton.icon(
                        onPressed: loading ? null : saveNamingSettings,
                        icon: const Icon(Icons.save_outlined),
                        label: const Text('Save for future documents'),
                      ),
                    ),
                  ],
                ),
        ),
      ),
    );
  }

  Future<void> showMfpSetup() async {
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Connect a multifunction printer'),
        content: const SizedBox(
          width: 480,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'DocVault runs on this Windows computer. It cannot install itself inside printer firmware, but it can automatically process scans sent from a network MFP.',
              ),
              SizedBox(height: 14),
              Text('1. In the MFP settings, configure Scan to Folder (SMB).'),
              SizedBox(height: 6),
              Text(
                '2. Point it to a shared folder on this computer that the MFP can write to.',
              ),
              SizedBox(height: 6),
              Text(
                '3. Add that same folder below. New scans are read, classified using their content and measured size, then named and filed automatically.',
              ),
              SizedBox(height: 6),
              Text(
                'MFP network and SMB setup varies by manufacturer. The scanner must write to a folder accessible to this computer.',
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
          FilledButton.icon(
            onPressed: () {
              Navigator.pop(context);
              pickFolder();
            },
            icon: const Icon(Icons.folder_open_outlined),
            label: const Text('Choose scan folder'),
          ),
        ],
      ),
    );
  }

  Widget _toolCard(String title, String description, IconData icon, int page) {
    return Material(
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
      child: InkWell(
        borderRadius: BorderRadius.circular(18),
        onTap: () {
          if (page == 11) {
            loadNamingSettings();
          } else {
            setState(() => selectedIndex = page);
          }
        },
        child: Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Row(
            children: [
              Container(
                width: 46,
                height: 46,
                decoration: BoxDecoration(
                  color: const Color(0xFFE5F3F0),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(icon, color: const Color(0xFF2C8178)),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title,
                        style: const TextStyle(
                            fontSize: 15, fontWeight: FontWeight.w800)),
                    const SizedBox(height: 4),
                    Text(description,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style:
                            TextStyle(fontSize: 12, color: Colors.grey[600])),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              const Icon(Icons.arrow_forward_rounded,
                  size: 18, color: Color(0xFF64748B)),
            ],
          ),
        ),
      ),
    );
  }

  
  String _categoryLabel(String id) {
    switch (id) {
      case 'identity':
        return 'Identity Proofs';
      case 'education':
        return 'Education & Marksheets';
      case 'financial':
        return 'Bills & Finance';
      case 'medical':
        return 'Medical & Health';
      case 'other':
        return 'Other Files';
      default:
        return 'All Items';
    }
  }

  Widget _buildCategoryFolderBar() {
    final categories = [
      (id: 'all', label: 'All Items', icon: Icons.folder_open_rounded, color: const Color(0xFF475569)),
      (id: 'identity', label: 'Identity Proofs', icon: Icons.badge_outlined, color: const Color(0xFF0D9488)),
      (id: 'education', label: 'Education & Marksheets', icon: Icons.school_outlined, color: const Color(0xFF7C3AED)),
      (id: 'financial', label: 'Bills & Finance', icon: Icons.receipt_long_outlined, color: const Color(0xFFD97706)),
      (id: 'medical', label: 'Medical & Health', icon: Icons.medical_services_outlined, color: const Color(0xFFE11D48)),
      (id: 'other', label: 'Other Files', icon: Icons.snippet_folder_outlined, color: const Color(0xFF64748B)),
    ];

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: categories.map((cat) {
          final isSelected = selectedCategoryFolder == cat.id;
          final count = _categoryCount(cat.id);
          return Padding(
            padding: const EdgeInsets.only(right: 10),
            child: Material(
              color: isSelected ? const Color(0xFFE5F3F0) : Colors.white,
              borderRadius: BorderRadius.circular(12),
              child: InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: () => setState(() => selectedCategoryFolder = cat.id),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: isSelected ? const Color(0xFF2C8178) : const Color(0xFFE2E8F0),
                      width: isSelected ? 1.5 : 1,
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(cat.icon, size: 18, color: isSelected ? const Color(0xFF2C8178) : cat.color),
                      const SizedBox(width: 8),
                      Text(
                        cat.label,
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                          color: isSelected ? const Color(0xFF1E293B) : const Color(0xFF475569),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: isSelected ? const Color(0xFF2C8178) : const Color(0xFFF1F5F9),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(
                          '$count',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: isSelected ? Colors.white : const Color(0xFF64748B),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  ({IconData icon, Color color}) _getFileIcon(String filename, String docType) {
    final lowerName = filename.toLowerCase();
    final dt = docType.toLowerCase();
    if (lowerName.endsWith('.pdf')) {
      return (icon: Icons.picture_as_pdf_outlined, color: const Color(0xFFE11D48));
    } else if (lowerName.endsWith('.jpg') || lowerName.endsWith('.jpeg') || lowerName.endsWith('.png')) {
      return (icon: Icons.image_outlined, color: const Color(0xFF2563EB));
    } else if (dt.contains('aadhaar') || dt.contains('pan') || dt.contains('passport') || dt.contains('licence')) {
      return (icon: Icons.badge_outlined, color: const Color(0xFF0D9488));
    } else if (dt.contains('marksheet') || dt.contains('degree') || dt.contains('certificate')) {
      return (icon: Icons.school_outlined, color: const Color(0xFF7C3AED));
    } else if (dt.contains('bill') || dt.contains('invoice') || dt.contains('electricity')) {
      return (icon: Icons.receipt_long_outlined, color: const Color(0xFFD97706));
    } else {
      return (icon: Icons.description_outlined, color: const Color(0xFF64748B));
    }
  }

  Widget documentGrid(List<dynamic> rows) {
    if (rows.isEmpty) {
      return Container(
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.82),
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0xFFE5E7EB)),
        ),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                padding: const EdgeInsets.all(18),
                decoration: const BoxDecoration(
                  color: Color(0xFFF1F5F9),
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.folder_open_rounded, size: 36, color: Color(0xFF64748B)),
              ),
              const SizedBox(height: 14),
              const Text(
                'No documents in this folder',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16, color: Color(0xFF1E293B)),
              ),
              const SizedBox(height: 6),
              const Text(
                'Upload a file, import from Drive, or clear active filters.',
                style: TextStyle(fontSize: 13, color: Color(0xFF64748B)),
              ),
            ],
          ),
        ),
      );
    }

    return Container(
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.82),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5E7EB)),
      ),
      padding: const EdgeInsets.all(12),
      child: GridView.builder(
        itemCount: rows.length,
        gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
          maxCrossAxisExtent: 260,
          mainAxisSpacing: 12,
          crossAxisSpacing: 12,
          childAspectRatio: 0.92,
        ),
        itemBuilder: (context, index) {
          final row = rows[index] as Map<String, dynamic>;
          final id = row['id'] as int;
          final fileName = row['current_filename']?.toString() ??
              row['filename']?.toString() ??
              'Document';
          final documentType = row['document_type']?.toString() ?? 'other';
          final statusText = row['status']?.toString() ?? '-';
          final isDriveDocument = _isDriveDocument(row);
          final sizeClass = row['size_class']?.toString() ?? '';
          final decision = row['decision']?.toString() ?? '';
          final isSelected = selectedDocumentId == id;

          final fileIcon = _getFileIcon(fileName, documentType);

          return Material(
            color: isSelected ? const Color(0xFFE5F3F0) : Colors.white,
            borderRadius: BorderRadius.circular(14),
            child: InkWell(
              borderRadius: BorderRadius.circular(14),
              onTap: () => selectDocument(id),
              child: Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: isSelected ? const Color(0xFF2C8178) : const Color(0xFFE2E8F0),
                    width: isSelected ? 2 : 1,
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 40,
                          height: 40,
                          decoration: BoxDecoration(
                            color: isSelected ? Colors.white : const Color(0xFFF1F5F9),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Icon(fileIcon.icon, color: fileIcon.color, size: 22),
                        ),
                        const Spacer(),
                        if (sizeClass.isNotEmpty && sizeClass != 'UNKNOWN')
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                            decoration: BoxDecoration(
                              color: const Color(0xFFF8FAFC),
                              borderRadius: BorderRadius.circular(6),
                              border: Border.all(color: const Color(0xFFCBD5E1)),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(Icons.aspect_ratio_rounded, size: 11, color: Color(0xFF475569)),
                                const SizedBox(width: 3),
                                Text(
                                  sizeClass,
                                  style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: Color(0xFF334155)),
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      fileName,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: Color(0xFF0F172A), height: 1.25),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      documentType.replaceAll('_', ' ').toUpperCase(),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Colors.grey[600]),
                    ),
                    const Spacer(),
                    Row(
                      children: [
                        Icon(
                          isDriveDocument ? Icons.cloud_outlined : Icons.computer_outlined,
                          size: 14,
                          color: isDriveDocument ? const Color(0xFF2563EB) : const Color(0xFF0D9488),
                        ),
                        const Spacer(),
                        decisionChip(decision, status: statusText),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Future<void> _showPhoneScannerDialog() async {
    await showDialog(
      context: context,
      builder: (context) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Row(
          children: [
            Icon(Icons.phone_android_rounded, color: Color(0xFF2C8178)),
            SizedBox(width: 10),
            Text('Mobile Document Scanner'),
          ],
        ),
        content: SizedBox(
          width: 480,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'DocVault operates local-first on your Wi-Fi network. You can capture identity cards or marksheets on your phone and file them into this desktop vault.',
                style: TextStyle(fontSize: 13, color: Color(0xFF475569), height: 1.4),
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.wifi_rounded, size: 16, color: Color(0xFF2C8178)),
                        SizedBox(width: 8),
                        Text('Local Host Address', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                      ],
                    ),
                    const SizedBox(height: 6),
                    SelectableText(
                      '${baseUrlController.text.trim()}/mobile?token=${tokenController.text.trim()}',
                      style: const TextStyle(fontSize: 12, fontFamily: 'monospace', color: Color(0xFF0F172A)),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              const Text(
                'Available Mobile Workflows:',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
              ),
              const SizedBox(height: 8),
              const ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                leading: Icon(Icons.cloud_upload_outlined, color: Color(0xFF2563EB)),
                title: Text('Google Drive Mobile Scan (Recommended)', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                subtitle: Text('Snap doc in Drive app -> Auto-synced and filed here.', style: TextStyle(fontSize: 12)),
              ),
              const ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                leading: Icon(Icons.camera_alt_outlined, color: Color(0xFF0D9488)),
                title: Text('Direct Document Upload', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                subtitle: Text('Upload camera photos or PDFs from this device.', style: TextStyle(fontSize: 12)),
              ),
            ],
          ),
        ),
        actions: [
          OutlinedButton.icon(
            onPressed: () {
              Navigator.pop(context);
              uploadDocument();
            },
            icon: const Icon(Icons.file_upload_outlined, size: 16),
            label: const Text('Upload photo / PDF'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  Widget documentsPage() {
    final visibleDocuments = _filteredDocuments;
    final availableTags = (categoryData?['tags'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map((tag) => tag['name'].toString())
        .toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            FilledButton.icon(
              onPressed: loading ? null : uploadDocument,
              icon: const Icon(Icons.upload_file_rounded),
              label: const Text('Upload document'),
            ),
            OutlinedButton.icon(
              onPressed: loading ? null : importMultipleDocuments,
              icon: const Icon(Icons.library_add_outlined),
              label: const Text('Import files'),
            ),
            OutlinedButton.icon(
              onPressed: loading ? null : processInbox,
              icon: const Icon(Icons.play_arrow_rounded),
              label: const Text('Process new files'),
            ),
            SizedBox(
              width: 270,
              child: TextField(
                controller: searchController,
                onSubmitted: (_) => search(),
                decoration: InputDecoration(
                  hintText: 'Search documents',
                  prefixIcon: const Icon(Icons.search_rounded, size: 19),
                  isDense: true,
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                      borderSide: const BorderSide(color: Color(0xFFE5E7EB))),
                ),
              ),
            ),
            FilledButton.icon(
              onPressed: loading ? null : search,
              icon: const Icon(Icons.search_rounded, size: 18),
              label: const Text('Search'),
            ),
            IconButton(
              tooltip: 'Clear search and filters',
              onPressed: loading ? null : resetSearch,
              icon: const Icon(Icons.filter_alt_off_outlined),
            ),
            OutlinedButton.icon(
              onPressed: _showPhoneScannerDialog,
              icon: const Icon(Icons.qr_code_scanner_rounded, size: 17),
              label: const Text('Phone scanner'),
            ),
          ],
        ),
        const SizedBox(height: 12),
        _buildCategoryFolderBar(),
        const SizedBox(height: 10),
        Row(
          children: [
            if (driveSources.isNotEmpty)
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'all', label: Text('All')),
                  ButtonSegment(
                      value: 'local',
                      label: Text('On this device'),
                      icon: Icon(Icons.computer_outlined)),
                  ButtonSegment(
                      value: 'drive',
                      label: Text('Google Drive'),
                      icon: Icon(Icons.cloud_outlined)),
                ],
                selected: {documentSourceFilter},
                showSelectedIcon: false,
                onSelectionChanged: (selection) {
                  setState(() => documentSourceFilter = selection.first);
                },
              ),
            if (driveSources.isNotEmpty) const SizedBox(width: 8),
            OutlinedButton.icon(
              onPressed: () => setState(() => showFilters = !showFilters),
              icon: Icon(showFilters ? Icons.close_rounded : Icons.tune_rounded, size: 16),
              label: const Text('Filters'),
            ),
            const SizedBox(width: 8),
            IconButton(
              tooltip: 'Grid view',
              icon: Icon(Icons.grid_view_rounded,
                  size: 20,
                  color: isGridView ? const Color(0xFF2C8178) : Colors.grey[400]),
              onPressed: () => setState(() => isGridView = true),
            ),
            IconButton(
              tooltip: 'List view',
              icon: Icon(Icons.view_list_rounded,
                  size: 20,
                  color: !isGridView ? const Color(0xFF2C8178) : Colors.grey[400]),
              onPressed: () => setState(() => isGridView = false),
            ),
            if (selectedCategoryFolder != 'all') ...[
              const SizedBox(width: 8),
              ActionChip(
                avatar: const Icon(Icons.close_rounded, size: 14),
                label: Text('Folder: ${_categoryLabel(selectedCategoryFolder)}'),
                onPressed: () => setState(() => selectedCategoryFolder = 'all'),
              ),
            ],
            const Spacer(),
            Text('${visibleDocuments.length} documents',
                style: TextStyle(fontSize: 12, color: Colors.grey[600])),
          ],
        ),
        if (showFilters) ...[
          const SizedBox(height: 10),
          Wrap(
            spacing: 10,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              SizedBox(
                width: 180,
                child: DropdownButtonFormField<String>(
                  initialValue: searchTag,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Tag',
                    isDense: true,
                  ),
                  items: [
                    const DropdownMenuItem(value: '', child: Text('Any tag')),
                    ...availableTags.map((tag) => DropdownMenuItem(
                          value: tag,
                          child: Text(tag,
                              maxLines: 1, overflow: TextOverflow.ellipsis),
                        )),
                  ],
                  onChanged: (value) => setState(() => searchTag = value ?? ''),
                ),
              ),
              SizedBox(
                width: 165,
                child: DropdownButtonFormField<String>(
                  initialValue: searchSize,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Physical size',
                    isDense: true,
                  ),
                  items: const [
                    DropdownMenuItem(value: '', child: Text('Any size')),
                    DropdownMenuItem(value: 'ID-1', child: Text('ID-1 card')),
                    DropdownMenuItem(value: 'A4', child: Text('A4')),
                    DropdownMenuItem(value: 'A5', child: Text('A5')),
                    DropdownMenuItem(value: 'UNKNOWN', child: Text('Unknown')),
                  ],
                  onChanged: (value) => setState(() => searchSize = value ?? ''),
                ),
              ),
              SizedBox(
                width: 150,
                child: DropdownButtonFormField<String>(
                  initialValue: searchFileType,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'File type',
                    isDense: true,
                  ),
                  items: const [
                    DropdownMenuItem(value: '', child: Text('Any type')),
                    DropdownMenuItem(value: 'pdf', child: Text('PDF')),
                    DropdownMenuItem(value: 'jpg', child: Text('JPG')),
                    DropdownMenuItem(value: 'jpeg', child: Text('JPEG')),
                    DropdownMenuItem(value: 'png', child: Text('PNG')),
                    DropdownMenuItem(value: 'tif', child: Text('TIF')),
                    DropdownMenuItem(value: 'tiff', child: Text('TIFF')),
                    DropdownMenuItem(value: 'docx', child: Text('DOCX')),
                    DropdownMenuItem(value: 'html', child: Text('HTML')),
                    DropdownMenuItem(value: 'txt', child: Text('TXT')),
                  ],
                  onChanged: (value) =>
                      setState(() => searchFileType = value ?? ''),
                ),
              ),
              OutlinedButton.icon(
                onPressed: () => chooseSearchDate(from: true),
                icon: const Icon(Icons.calendar_today_outlined, size: 16),
                label: Text(searchDateFrom == null
                    ? 'From date'
                    : _dateQueryValue(searchDateFrom)),
              ),
              OutlinedButton.icon(
                onPressed: () => chooseSearchDate(from: false),
                icon: const Icon(Icons.event_outlined, size: 16),
                label: Text(searchDateTo == null
                    ? 'To date'
                    : _dateQueryValue(searchDateTo)),
              ),
            ],
          ),
        ],
        const SizedBox(height: 8),
        Expanded(
          child: Row(
            children: [
              Expanded(
                flex: 3,
                child: isGridView
                    ? documentGrid(visibleDocuments)
                    : documentTable(visibleDocuments),
              ),
              const SizedBox(width: 16),
              Expanded(flex: 2, child: detailPanel()),
            ],
          ),
        ),
      ],
    );
  }

  Widget foldersPage() {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.8),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: const Color(0xFFE6EAF3)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Approved Folders',
                  style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.w800,
                      color: Color(0xFF111827)),
                ),
              ),
              FilledButton.icon(
                onPressed: pickFolder,
                icon: const Icon(Icons.add_rounded),
                label: const Text('Add Folder'),
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFF0F172A),
                  foregroundColor: Colors.white,
                  padding:
                      const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12)),
                ),
              ),
              const SizedBox(width: 8),
              OutlinedButton.icon(
                onPressed: showMfpSetup,
                icon: const Icon(Icons.print_outlined),
                label: const Text('Connect MFP'),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            'DocVault only watches folders approved here. Place supported files in these folders to trigger processing automatically.',
            style: TextStyle(color: Colors.grey[700], fontSize: 13),
          ),
          const SizedBox(height: 18),
          googleDrivePanel(),
          const SizedBox(height: 14),
          Expanded(
            child: folderItems.isEmpty && folders.isEmpty
                ? const Center(child: Text('No folders approved yet.'))
                : ListView.separated(
                    itemCount: folderItems.isNotEmpty
                        ? folderItems.length
                        : folders.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (context, index) {
                      final item = folderItems.isNotEmpty
                          ? folderItems[index] as Map<String, dynamic>
                          : <String, dynamic>{
                              'path': folders[index],
                              'status': 'enabled'
                            };
                      final folder = item['path']?.toString() ?? '';
                      final status = item['status']?.toString() ?? 'enabled';
                      final enabled = status == 'enabled';
                      return Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: const Color(0xFFF8FAFF),
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(
                              color: enabled
                                  ? const Color(0xFFC8E3DE)
                                  : const Color(0xFFF3D6D6)),
                        ),
                        child: Row(
                          children: [
                            Container(
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: enabled
                                    ? const Color(0xFFE5F3F0)
                                    : const Color(0xFFFFE4E6),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: Icon(
                                  enabled
                                      ? Icons.folder_open_outlined
                                      : Icons.pause_circle_outline,
                                  color: enabled
                                      ? const Color(0xFF2C8178)
                                      : const Color(0xFFB42318)),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(folder,
                                      style: const TextStyle(
                                          fontWeight: FontWeight.w800,
                                          color: Color(0xFF111827))),
                                  const SizedBox(height: 8),
                                  Wrap(
                                    spacing: 8,
                                    runSpacing: 8,
                                    children: [
                                      _miniBadge(
                                          enabled ? 'Watching' : 'Paused',
                                          enabled
                                              ? const Color(0xFFDCFCE7)
                                              : const Color(0xFFFFE4E6),
                                          enabled
                                              ? const Color(0xFF166534)
                                              : const Color(0xFFB42318)),
                                      _miniBadge(
                                          'Seen ${item['files_seen'] ?? 0}',
                                          const Color(0xFFE5F3F0),
                                          const Color(0xFF2C8178)),
                                      _miniBadge(
                                          'Queued ${item['files_queued'] ?? 0}',
                                          const Color(0xFFE5F3F0),
                                          const Color(0xFF2C8178)),
                                      _miniBadge(
                                          'Duplicates ${item['duplicate_skipped'] ?? 0}',
                                          const Color(0xFFFFF7ED),
                                          const Color(0xFFC2410C)),
                                      if ((item['last_scan_at'] ?? '')
                                          .toString()
                                          .isNotEmpty)
                                        _miniBadge(
                                            'Last scan ${item['last_scan_at']}',
                                            const Color(0xFFF1F5F9),
                                            const Color(0xFF475569)),
                                    ],
                                  ),
                                  if ((item['last_error'] ?? '')
                                      .toString()
                                      .isNotEmpty) ...[
                                    const SizedBox(height: 8),
                                    Text(item['last_error'].toString(),
                                        style: const TextStyle(
                                            color: Color(0xFFB42318),
                                            fontSize: 12)),
                                  ],
                                ],
                              ),
                            ),
                            const SizedBox(width: 12),
                            IconButton(
                              tooltip:
                                  'Preview organization without changing files',
                              icon: const Icon(Icons.preview_outlined),
                              onPressed: () => dryRunFolder(folder),
                            ),
                            Tooltip(
                              message: 'Include subfolders',
                              child: Switch(
                                value: item['recursive'] == true ||
                                    item['recursive'] == 1,
                                onChanged: (value) =>
                                    setFolderRecursive(folder, value),
                              ),
                            ),
                            IconButton(
                              tooltip: enabled
                                  ? 'Pause monitoring'
                                  : 'Resume monitoring',
                              icon: Icon(enabled
                                  ? Icons.pause_rounded
                                  : Icons.play_arrow_rounded),
                              onPressed: () => setFolderStatus(
                                  folder, enabled ? 'paused' : 'enabled'),
                            ),
                            IconButton(
                              tooltip: 'Remove folder',
                              icon: const Icon(Icons.delete_outline_rounded),
                              onPressed: () => removeFolder(folder),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
          ),
        ],
      ),
    );
  }

  Widget googleDrivePanel() {
    final available = driveData?['available'] == true;
    final configured = driveData?['configured'] == true;
    final connected = driveData?['connected'] == true;
    final credentialsPath = driveData?['credentials_path']?.toString() ??
        'config/google_credentials.json';
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFF8FAFF),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFDDE6F8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFE0F2FE),
                  borderRadius: BorderRadius.circular(12),
                ),
                child:
                    const Icon(Icons.cloud_outlined, color: Color(0xFF0369A1)),
              ),
              const SizedBox(width: 12),
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Google Drive',
                        style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w900,
                            color: Color(0xFF111827))),
                    SizedBox(height: 3),
                    Text(
                        'Sync approved folders locally. Drive file access is granted at sign-in; write-back stays off unless enabled per source.'),
                  ],
                ),
              ),
              _miniBadge(
                  available ? 'Dependencies OK' : 'Install dependencies',
                  available ? const Color(0xFFDCFCE7) : const Color(0xFFFFE4E6),
                  available
                      ? const Color(0xFF166534)
                      : const Color(0xFFB42318)),
              const SizedBox(width: 8),
              _miniBadge(
                  connected
                      ? 'Connected'
                      : configured
                          ? 'Ready to connect'
                          : 'Credentials missing',
                  connected
                      ? const Color(0xFFDCFCE7)
                      : configured
                          ? const Color(0xFFFFF7ED)
                          : const Color(0xFFFFE4E6),
                  connected
                      ? const Color(0xFF166534)
                      : configured
                          ? const Color(0xFFC2410C)
                          : const Color(0xFFB42318)),
            ],
          ),
          const SizedBox(height: 12),
          if (!configured)
            Text(
                'Place your Google OAuth desktop client JSON at $credentialsPath.',
                style: const TextStyle(color: Color(0xFFB45309), fontSize: 12)),
          const SizedBox(height: 10),
          Row(
            children: [
              OutlinedButton.icon(
                onPressed: loading || !available || !configured
                    ? null
                    : connectGoogleDrive,
                icon: const Icon(Icons.login_rounded),
                label: const Text('Connect Drive'),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: textField(driveFolderController,
                    'Paste Google Drive folder URL or folder ID'),
              ),
              const SizedBox(width: 10),
              FilledButton.icon(
                onPressed: loading || !connected ? null : addGoogleDriveFolder,
                icon: const Icon(Icons.cloud_upload_outlined),
                label: const Text('Add Drive Folder'),
              ),
              const SizedBox(width: 10),
              OutlinedButton.icon(
                onPressed: loading || !connected ? null : syncGoogleDrive,
                icon: const Icon(Icons.sync_rounded),
                label: const Text('Sync'),
              ),
            ],
          ),
          if (driveSources.isNotEmpty) ...[
            const SizedBox(height: 12),
            SizedBox(
              height: 340,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: driveSources.length,
                separatorBuilder: (_, __) => const SizedBox(width: 10),
                itemBuilder: (context, index) {
                  final source = driveSources[index] as Map<String, dynamic>;
                  final folderId = source['folder_id']?.toString() ?? '';
                  final enabled = source['status'] == 'enabled';
                  final syncStatus =
                      source['sync_status']?.toString() ?? 'idle';
                  final syncTotal = source['sync_total'] as int? ?? 0;
                  final syncProcessed = source['sync_processed'] as int? ?? 0;
                  final syncing =
                      syncStatus == 'queued' || syncStatus == 'running';
                  final progress = syncTotal == 0
                      ? null
                      : (syncProcessed / syncTotal).clamp(0.0, 1.0);
                  final lastError = source['last_error']?.toString() ?? '';
                  return Container(
                    width: 360,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                  source['name']?.toString() ?? folderId,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                      fontWeight: FontWeight.w900)),
                            ),
                            Switch(
                              value: enabled,
                              onChanged: (value) => setDriveSourceStatus(
                                  folderId, value ? 'enabled' : 'paused'),
                            ),
                          ],
                        ),
                        Text(folderId,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                                color: Colors.grey[600], fontSize: 11)),
                        const SizedBox(height: 5),
                        Row(
                          children: [
                            if (syncing) ...[
                              SizedBox(
                                width: 15,
                                height: 15,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  value:
                                      syncStatus == 'running' ? progress : null,
                                ),
                              ),
                              const SizedBox(width: 7),
                            ],
                            Expanded(
                              child: Text(
                                switch (syncStatus) {
                                  'queued' => 'Sync queued',
                                  'running' when syncTotal == 0 =>
                                    'Scanning Drive folder…',
                                  'running' =>
                                    'Processing $syncProcessed of $syncTotal',
                                  'completed' =>
                                    'Last sync completed · ${source['last_sync_at'] ?? ''}',
                                  'completed_with_errors' =>
                                    'Sync finished with errors · ${source['last_sync_at'] ?? ''}',
                                  'failed' => 'Sync failed',
                                  _ => 'Not syncing',
                                },
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w700,
                                  color: syncStatus == 'failed' ||
                                          syncStatus == 'completed_with_errors'
                                      ? const Color(0xFFB42318)
                                      : const Color(0xFF475569),
                                ),
                              ),
                            ),
                          ],
                        ),
                        if (syncing &&
                            (source['sync_current_file'] ?? '')
                                .toString()
                                .isNotEmpty)
                          Padding(
                            padding: const EdgeInsets.only(top: 3),
                            child: Text(
                              'Current: ${source['sync_current_file']}',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                  color: Colors.grey[600], fontSize: 10),
                            ),
                          ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 5,
                          children: [
                            _miniBadge(
                                'Seen ${source['files_seen'] ?? 0}',
                                const Color(0xFFE5F3F0),
                                const Color(0xFF2C8178)),
                            _miniBadge(
                                'Downloaded ${source['files_downloaded'] ?? 0}',
                                const Color(0xFFE5F3F0),
                                const Color(0xFF2C8178)),
                            _miniBadge(
                                'Dup ${source['duplicate_skipped'] ?? 0}',
                                const Color(0xFFFFF7ED),
                                const Color(0xFFC2410C)),
                            _miniBadge(
                                'Failed ${source['error_count'] ?? 0}',
                                const Color(0xFFFFE4E6),
                                const Color(0xFFB42318)),
                          ],
                        ),
                        Align(
                          alignment: Alignment.centerLeft,
                          child: TextButton.icon(
                            onPressed: () => showDriveFileResults(source),
                            icon: const Icon(Icons.receipt_long_outlined,
                                size: 16),
                            label: const Text('View file results'),
                            style: TextButton.styleFrom(
                              visualDensity: VisualDensity.compact,
                              padding:
                                  const EdgeInsets.symmetric(horizontal: 4),
                            ),
                          ),
                        ),
                        Row(
                          children: [
                            Expanded(
                              child: Material(
                                color: Colors.transparent,
                                child: SwitchListTile(
                                  dense: true,
                                  contentPadding: EdgeInsets.zero,
                                  title: const Text('Subfolders',
                                      style: TextStyle(fontSize: 11)),
                                  value: source['recursive'] == true ||
                                      source['recursive'] == 1,
                                  onChanged: (value) =>
                                      setDriveSourceRecursive(folderId, value),
                                ),
                              ),
                            ),
                            IconButton(
                              visualDensity: VisualDensity.compact,
                              tooltip: 'Remove Drive source',
                              icon: const Icon(Icons.delete_outline_rounded),
                              onPressed: () => removeDriveSource(folderId),
                            ),
                          ],
                        ),
                        Row(
                          children: [
                            Expanded(
                              child: Material(
                                color: Colors.transparent,
                                child: SwitchListTile(
                                  dense: true,
                                  contentPadding: EdgeInsets.zero,
                                  title: const Text('Auto-organize in Drive',
                                      style: TextStyle(fontSize: 11)),
                                  value: source['writeback_enabled'] == true ||
                                      source['writeback_enabled'] == 1,
                                  onChanged: (value) =>
                                      setDriveSourceWriteback(folderId, value),
                                ),
                              ),
                            ),
                          ],
                        ),
                        if (lastError.isNotEmpty &&
                            (syncStatus == 'failed' ||
                                syncStatus == 'completed_with_errors'))
                          Text(
                            lastError,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                                color: Color(0xFFB42318), fontSize: 10),
                          ),
                      ],
                    ),
                  );
                },
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget reviewPage() {
    return Row(
      children: [
        Expanded(flex: 3, child: documentTable(reviewItems)),
        const SizedBox(width: 16),
        Expanded(flex: 2, child: detailPanel(showActions: true)),
      ],
    );
  }

  Widget categoriesPage() {
    final types = categoryData?['document_types'] as List<dynamic>? ?? [];
    final tags = categoryData?['tags'] as List<dynamic>? ?? [];
    return Row(
      children: [
        Expanded(
            child: _categoryList(
                'Document Types', types, Icons.description_outlined)),
        const SizedBox(width: 16),
        Expanded(child: _categoryList('Tags', tags, Icons.sell_outlined)),
      ],
    );
  }

  Widget searchPage() {
    final tags = (categoryData?['tags'] as List<dynamic>? ?? [])
        .whereType<Map<String, dynamic>>()
        .map((tag) => tag['name'].toString())
        .toList();
    final dateFromLabel =
        searchDateFrom == null ? 'From date' : _dateQueryValue(searchDateFrom);
    final dateToLabel =
        searchDateTo == null ? 'To date' : _dateQueryValue(searchDateTo);
    return Column(
      children: [
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: const Color(0xFFE5E7EB)),
          ),
          child: Column(
            children: [
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: searchController,
                      onSubmitted: (_) => search(),
                      decoration: const InputDecoration(
                        hintText: 'Search names, document text, or details',
                        prefixIcon: Icon(Icons.search_rounded),
                        isDense: true,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  FilledButton.icon(
                    onPressed: loading ? null : search,
                    icon: const Icon(Icons.search),
                    label: const Text('Search'),
                  ),
                  const SizedBox(width: 8),
                  OutlinedButton(
                    onPressed: loading ? null : resetSearch,
                    child: const Text('Reset'),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 10,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  SizedBox(
                    width: 180,
                    child: DropdownButtonFormField<String>(
                      initialValue: searchTag,
                      decoration: const InputDecoration(
                        labelText: 'Tag',
                        isDense: true,
                      ),
                      items: [
                        const DropdownMenuItem(
                            value: '', child: Text('Any tag')),
                        ...tags.map((tag) => DropdownMenuItem(
                              value: tag,
                              child: Text(tag,
                                  maxLines: 1, overflow: TextOverflow.ellipsis),
                            )),
                      ],
                      onChanged: (value) =>
                          setState(() => searchTag = value ?? ''),
                    ),
                  ),
                  SizedBox(
                    width: 140,
                    child: DropdownButtonFormField<String>(
                      initialValue: searchSize,
                      decoration: const InputDecoration(
                        labelText: 'Physical size',
                        isDense: true,
                      ),
                      items: const [
                        DropdownMenuItem(value: '', child: Text('Any size')),
                        DropdownMenuItem(
                            value: 'ID-1', child: Text('ID-1 card')),
                        DropdownMenuItem(value: 'A4', child: Text('A4')),
                        DropdownMenuItem(value: 'A5', child: Text('A5')),
                        DropdownMenuItem(
                            value: 'UNKNOWN', child: Text('Unknown')),
                      ],
                      onChanged: (value) =>
                          setState(() => searchSize = value ?? ''),
                    ),
                  ),
                  SizedBox(
                    width: 140,
                    child: DropdownButtonFormField<String>(
                      initialValue: searchFileType,
                      decoration: const InputDecoration(
                        labelText: 'File type',
                        isDense: true,
                      ),
                      items: const [
                        DropdownMenuItem(value: '', child: Text('Any type')),
                        DropdownMenuItem(value: 'pdf', child: Text('PDF')),
                        DropdownMenuItem(value: 'jpg', child: Text('JPG')),
                        DropdownMenuItem(value: 'png', child: Text('PNG')),
                        DropdownMenuItem(value: 'docx', child: Text('DOCX')),
                        DropdownMenuItem(value: 'txt', child: Text('TXT')),
                      ],
                      onChanged: (value) =>
                          setState(() => searchFileType = value ?? ''),
                    ),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => chooseSearchDate(from: true),
                    icon: const Icon(Icons.calendar_today_outlined, size: 16),
                    label: Text(dateFromLabel),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => chooseSearchDate(from: false),
                    icon: const Icon(Icons.event_outlined, size: 16),
                    label: Text(dateToLabel),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Align(
                alignment: Alignment.centerLeft,
                child: SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'all', label: Text('All sources')),
                    ButtonSegment(
                        value: 'local', label: Text('On this device')),
                    ButtonSegment(value: 'drive', label: Text('Google Drive')),
                  ],
                  selected: {documentSourceFilter},
                  showSelectedIcon: false,
                  onSelectionChanged: (value) =>
                      setState(() => documentSourceFilter = value.first),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerLeft,
          child: Text('${searchResults.length} results',
              style: TextStyle(fontSize: 12, color: Colors.grey[600])),
        ),
        const SizedBox(height: 8),
        Expanded(
          child: Row(
            children: [
              Expanded(flex: 3, child: documentTable(searchResults)),
              const SizedBox(width: 16),
              Expanded(flex: 2, child: detailPanel()),
            ],
          ),
        ),
      ],
    );
  }

  Widget expiryPage() {
    final data = expiryData ?? {};
    final buckets = data['buckets'] as Map<String, dynamic>? ?? {};
    final expiringDocs = data['documents'] as List<dynamic>? ?? [];
    return Column(
      children: [
        Row(
          children: [
            const Expanded(
              child: Text(
                'We’ll show documents with dates coming up soon.',
                style: TextStyle(color: Color(0xFF64748B)),
              ),
            ),
            TextButton.icon(
              onPressed: () => setState(() => selectedIndex = 10),
              icon: const Icon(Icons.notifications_none_rounded),
              label: Text('View reminders (${reminderItems.length})'),
            ),
            const SizedBox(width: 8),
            OutlinedButton.icon(
              onPressed: loading ? null : createExpiryReminders,
              icon: const Icon(Icons.add_alert_outlined),
              label: const Text('Create reminders'),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            _summaryCount(
                '${buckets['expired'] ?? 0}', 'expired', Icons.error_outline),
            const SizedBox(width: 20),
            _summaryCount('${buckets['critical_7_days'] ?? 0}', 'within 7 days',
                Icons.warning_amber_outlined),
            const SizedBox(width: 20),
            _summaryCount('${buckets['upcoming_30_days'] ?? 0}',
                'within 30 days', Icons.event_outlined),
            const SizedBox(width: 20),
            _summaryCount('${buckets['upcoming_90_days'] ?? 0}',
                'within 90 days', Icons.calendar_month_outlined),
          ],
        ),
        const SizedBox(height: 16),
        Expanded(child: _expiryList(expiringDocs)),
      ],
    );
  }

  Widget remindersPage() {
    return _simplePanel(
      title: 'Upcoming reminders',
      child: reminderItems.isEmpty
          ? const Center(child: Text('No pending reminders.'))
          : ListView.separated(
              itemCount: reminderItems.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final reminder = reminderItems[index] as Map<String, dynamic>;
                final id = reminder['id'] as int;
                return Material(
                  color: const Color(0xFFF8FAFF),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12)),
                  clipBehavior: Clip.antiAlias,
                  child: ListTile(
                    leading: const Icon(Icons.notifications_outlined),
                    title: Text(reminder['message']?.toString() ?? 'Reminder'),
                    subtitle: Text(
                        '${reminder['reminder_date'] ?? ''}${reminder['current_filename'] == null ? '' : ' · ${reminder['current_filename']}'}'),
                    trailing: Wrap(
                      spacing: 4,
                      children: [
                        IconButton(
                          tooltip: 'Complete reminder',
                          onPressed: () => updateReminder(id, 'completed'),
                          icon: const Icon(Icons.check_circle_outline),
                        ),
                        IconButton(
                          tooltip: 'Dismiss reminder',
                          onPressed: () => updateReminder(id, 'dismissed'),
                          icon: const Icon(Icons.close_rounded),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }

  Widget assistantPage() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: _simplePanel(
            title: 'Document assistant',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Expanded(
                      child: Text(
                        'Answers use documents indexed on this computer and include matching excerpts. '
                        'Local search works without an AI model. Optional generated answers require '
                        'a local Ollama model and DOCVAULT_LOCAL_GENERATION_ENABLED.',
                      ),
                    ),
                    TextButton.icon(
                      onPressed: assistantBusy || chatMessages.isEmpty
                          ? null
                          : clearChat,
                      icon: const Icon(Icons.delete_sweep_outlined),
                      label: const Text('New chat'),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Expanded(
                  child: chatMessages.isEmpty
                      ? const Center(
                          child: Text(
                            'Ask something about your processed documents.\n'
                            'For example: “When does my passport expire?”',
                            textAlign: TextAlign.center,
                          ),
                        )
                      : ListView.builder(
                          controller: chatScrollController,
                          itemCount:
                              chatMessages.length + (assistantBusy ? 1 : 0),
                          itemBuilder: (context, index) {
                            if (index == chatMessages.length) {
                              return const Padding(
                                padding: EdgeInsets.all(12),
                                child: Row(
                                  children: [
                                    SizedBox(
                                      width: 16,
                                      height: 16,
                                      child: CircularProgressIndicator(
                                          strokeWidth: 2),
                                    ),
                                    SizedBox(width: 10),
                                    Text('Searching your documents…'),
                                  ],
                                ),
                              );
                            }
                            final item = chatMessages[index];
                            final isUser = item['role'] == 'user';
                            final sources =
                                item['sources'] as List<dynamic>? ?? [];
                            return Align(
                              alignment: isUser
                                  ? Alignment.centerRight
                                  : Alignment.centerLeft,
                              child: Container(
                                constraints:
                                    const BoxConstraints(maxWidth: 760),
                                margin: const EdgeInsets.symmetric(vertical: 6),
                                padding: const EdgeInsets.all(14),
                                decoration: BoxDecoration(
                                  color: isUser
                                      ? const Color(0xFFE5F3F0)
                                      : Colors.white,
                                  borderRadius: BorderRadius.circular(14),
                                  border: Border.all(
                                    color: item['error'] == true
                                        ? const Color(0xFFFECACA)
                                        : const Color(0xFFE5E7EB),
                                  ),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      isUser ? 'You' : 'DocVault',
                                      style: const TextStyle(
                                          fontWeight: FontWeight.w800),
                                    ),
                                    const SizedBox(height: 6),
                                    SelectableText(
                                      item['content']?.toString() ?? '',
                                    ),
                                    if (sources.isNotEmpty) ...[
                                      const SizedBox(height: 12),
                                      const Text(
                                        'Sources',
                                        style: TextStyle(
                                            fontWeight: FontWeight.w800),
                                      ),
                                      const SizedBox(height: 4),
                                      for (final sourceValue in sources)
                                        if (sourceValue is Map<String, dynamic>)
                                          Padding(
                                            padding:
                                                const EdgeInsets.only(top: 6),
                                            child: Container(
                                              width: double.infinity,
                                              padding: const EdgeInsets.all(10),
                                              decoration: BoxDecoration(
                                                color: const Color(0xFFF8FAFC),
                                                borderRadius:
                                                    BorderRadius.circular(9),
                                              ),
                                              child: Column(
                                                crossAxisAlignment:
                                                    CrossAxisAlignment.start,
                                                children: [
                                                  Text(
                                                    '[${sourceValue['document_id']}] '
                                                    '${sourceValue['filename'] ?? 'Document'}',
                                                    style: const TextStyle(
                                                        fontWeight:
                                                            FontWeight.w700),
                                                  ),
                                                  const SizedBox(height: 3),
                                                  Text(
                                                    sourceValue['excerpt']
                                                            ?.toString() ??
                                                        '',
                                                  ),
                                                ],
                                              ),
                                            ),
                                          ),
                                    ],
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: questionController,
                        minLines: 1,
                        maxLines: 4,
                        maxLength: 500,
                        onSubmitted: (_) => askDocuments(),
                        decoration: const InputDecoration(
                          hintText: 'Ask a question about your documents…',
                          counterText: '',
                          border: OutlineInputBorder(),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    FilledButton.icon(
                      onPressed: assistantBusy ? null : askDocuments,
                      icon: const Icon(Icons.send_rounded),
                      label: const Text('Ask'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget activityPage() {
    return _activityPanel(activityItems);
  }

  Widget settingsPage() {
    return Align(
      alignment: Alignment.topLeft,
      child: SizedBox(
        width: 820,
        child: _simplePanel(
          title: 'Settings & connections',
          child: ListView(
            children: [
              _settingsTile('Connected service', baseUrlController.text),
              _settingsTile(
                  'Access protection', 'Private, token-protected access'),
              _settingsTile('How files are handled',
                  'Text recognition and sorting happen on this computer'),
              _settingsTile('Privacy',
                  'Files and credentials are protected for this Windows account'),
              const Divider(),
              Material(
                color: Colors.transparent,
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Email import and sending'),
                  subtitle: Text(emailData['configured'] == true
                      ? 'Set up · email import ${emailData['imap_enabled'] == true ? 'on' : 'off'}'
                      : 'Not configured'),
                  trailing: OutlinedButton(
                    onPressed: configureEmail,
                    child: const Text('Set up'),
                  ),
                ),
              ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  OutlinedButton.icon(
                    onPressed: emailData['configured'] == true &&
                            !testingEmailConnection
                        ? testEmail
                        : null,
                    icon: testingEmailConnection
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.wifi_tethering_outlined),
                    label: Text(testingEmailConnection
                        ? 'Testing connection…'
                        : 'Check email connection'),
                  ),
                  OutlinedButton.icon(
                    onPressed: emailData['imap_enabled'] == true
                        ? syncEmailIntake
                        : null,
                    icon: const Icon(Icons.move_to_inbox_outlined),
                    label: const Text('Check for email documents'),
                  ),
                  OutlinedButton.icon(
                    onPressed:
                        emailData['configured'] == true ? addEmailRule : null,
                    icon: const Icon(Icons.rule_outlined),
                    label: const Text('Add an email rule'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _miniBadge(String label, Color background, Color foreground) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: TextStyle(
            color: foreground, fontSize: 12, fontWeight: FontWeight.w800),
      ),
    );
  }

  Widget _simplePanel({required String title, required Widget child}) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.84),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5E7EB)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title,
              style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  color: Color(0xFF111827))),
          const SizedBox(height: 14),
          Expanded(child: child),
        ],
      ),
    );
  }

  Widget _categoryList(String title, List<dynamic> rows, IconData icon) {
    return _simplePanel(
      title: title,
      child: rows.isEmpty
          ? const Center(child: Text('No category data yet.'))
          : ListView.separated(
              itemCount: rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final row = rows[index] as Map<String, dynamic>;
                return Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF8FAFF),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                  ),
                  child: Row(
                    children: [
                      Icon(icon, color: const Color(0xFF2C8178)),
                      const SizedBox(width: 12),
                      Expanded(
                          child: Text(row['name']?.toString() ?? 'Unknown',
                              style: const TextStyle(
                                  fontWeight: FontWeight.w700))),
                      Text('${row['count'] ?? 0}',
                          style: const TextStyle(fontWeight: FontWeight.w900)),
                    ],
                  ),
                );
              },
            ),
    );
  }

  Widget _expiryList(List<dynamic> rows) {
    return _simplePanel(
      title: 'Expiry Tracking',
      child: rows.isEmpty
          ? const Center(child: Text('No expiry dates found yet.'))
          : ListView.separated(
              itemCount: rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final row = rows[index] as Map<String, dynamic>;
                return Material(
                  color: const Color(0xFFF8FAFF),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14)),
                  clipBehavior: Clip.antiAlias,
                  child: ListTile(
                    leading: const Icon(Icons.event_available_outlined,
                        color: Color(0xFF2C8178)),
                    title:
                        Text(row['current_filename']?.toString() ?? 'Document'),
                    subtitle: Text(
                        '${row['document_type'] ?? 'other'} · ${row['expiry_date'] ?? '-'} · ${row['bucket'] ?? '-'}'),
                    trailing: Text('${row['days_remaining'] ?? '-'} days'),
                  ),
                );
              },
            ),
    );
  }

  Widget _activityPanel(List<dynamic> rows) {
    return _simplePanel(
      title: 'Activity Timeline',
      child: rows.isEmpty
          ? const Center(child: Text('No activity yet.'))
          : ListView.separated(
              itemCount: rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final row = rows[index] as Map<String, dynamic>;
                final action = row['action']?.toString() ?? 'activity';
                final filename = row['current_filename']?.toString() ??
                    row['new_filename']?.toString() ??
                    row['old_filename']?.toString() ??
                    'Document';
                final timestamp = row['timestamp']?.toString() ?? '';
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: const Color(0xFFE5F3F0),
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: const Icon(Icons.bolt_outlined,
                          size: 18, color: Color(0xFF2C8178)),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(action.replaceAll('_', ' '),
                              style:
                                  const TextStyle(fontWeight: FontWeight.w800)),
                          const SizedBox(height: 3),
                          Text(filename,
                              style: TextStyle(
                                  color: Colors.grey[700], fontSize: 12)),
                          if (timestamp.isNotEmpty)
                            Text(timestamp,
                                style: TextStyle(
                                    color: Colors.grey[500], fontSize: 11)),
                        ],
                      ),
                    ),
                  ],
                );
              },
            ),
    );
  }

  Widget _settingsTile(String title, String value) {
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFF8FAFF),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          Text(value, style: TextStyle(color: Colors.grey[700])),
        ],
      ),
    );
  }

  Widget documentTable(List<dynamic> rows) {
    if (rows.isEmpty) {
      return Container(
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.82),
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0xFFE5E7EB)),
        ),
        child: const Center(
          child: Text('No documents yet. Upload a file or approve a folder.'),
        ),
      );
    }

    return Container(
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.82),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5E7EB)),
      ),
      child: ListView.separated(
        padding: const EdgeInsets.all(8),
        itemCount: rows.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final row = rows[index] as Map<String, dynamic>;
          final id = row['id'] as int;
          final fileName = row['current_filename']?.toString() ??
              row['filename']?.toString() ??
              'Document';
          final documentType = row['document_type']?.toString() ?? 'other';
          final statusText = row['status']?.toString() ?? '-';
          final isDriveDocument = _isDriveDocument(row);
          final sourceLabel =
              isDriveDocument ? 'Google Drive' : 'On this device';
          final displayStatus =
              statusText == 'approved' ? 'confirmed by you' : statusText;
          final confidence =
              row['classification_confidence'] ?? row['confidence'] ?? 0;
          final decision = row['decision']?.toString() ?? '';

          return Material(
            color: selectedDocumentId == id
                ? const Color(0xFFE5F3F0)
                : Colors.white,
            borderRadius: BorderRadius.circular(14),
            child: InkWell(
              borderRadius: BorderRadius.circular(14),
              onTap: () => selectDocument(id),
              child: Container(
                padding: const EdgeInsets.all(14),
                child: Row(
                  children: [
                    Container(
                      width: 46,
                      height: 46,
                      decoration: BoxDecoration(
                        color: const Color(0xFFE5F3F0),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.insert_drive_file_outlined,
                          color: Color(0xFF2C8178)),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(fileName,
                              style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                  color: Color(0xFF111827))),
                          const SizedBox(height: 6),
                          Row(
                            children: [
                              _miniBadge(
                                sourceLabel,
                                isDriveDocument
                                    ? const Color(0xFFEFF6FF)
                                    : const Color(0xFFE5F3F0),
                                isDriveDocument
                                    ? const Color(0xFF2563EB)
                                    : const Color(0xFF2C8178),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  '$documentType · $displayStatus · confidence $confidence',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                      color: Colors.grey[600], fontSize: 12),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 12),
                    decisionChip(decision, status: statusText),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget detailPanel({bool showActions = false}) {
    final doc = selectedDocument;
    if (doc == null) {
      return Container(
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.82),
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0xFFE5E7EB)),
        ),
        child: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
                'Select a document to see OCR, fields, and review actions.'),
          ),
        ),
      );
    }

    final fields = doc['fields'] as List<dynamic>? ?? [];
    final tags = doc['tags'] as List<dynamic>? ?? [];
    final fileName = doc['current_filename']?.toString() ?? 'Document';
    final docStatus = doc['status']?.toString() ?? '';
    final needsReview =
        docStatus == 'needs_review' || docStatus == 'review_recommended';

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.88),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5E7EB)),
      ),
      child: SingleChildScrollView(
        padding: const EdgeInsets.only(bottom: 96),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    fileName,
                    style: const TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        color: Color(0xFF111827)),
                  ),
                ),
                decisionChip(doc['decision']?.toString() ?? '',
                    status: doc['status']?.toString()),
              ],
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                Chip(label: Text(doc['document_type']?.toString() ?? 'other')),
                Chip(
                  label: Text(
                    doc['status'] == 'approved'
                        ? 'confirmed by you'
                        : doc['status']?.toString() ?? '-',
                  ),
                ),
              ],
            ),
            if ((doc['size_class'] ?? '').toString().isNotEmpty ||
                doc['size_width_mm'] is num) ...[
              const SizedBox(height: 6),
              Text(
                'Measured size: ${doc['size_width_mm'] is num && doc['size_height_mm'] is num ? '${(doc['size_width_mm'] as num).toStringAsFixed(1)} × ${(doc['size_height_mm'] as num).toStringAsFixed(1)} mm' : 'unknown'} · ${doc['size_class'] ?? 'unclassified'}',
                style: TextStyle(color: Colors.grey[700], fontSize: 12),
              ),
            ],
            if (tags.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 6,
                runSpacing: 2,
                children: tags
                    .map((tag) => Chip(
                          visualDensity: VisualDensity.compact,
                          label: Text(tag.toString()),
                        ))
                    .toList(),
              ),
            ],
            const SizedBox(height: 18),
            _sectionTitle('Document Preview'),
            const SizedBox(height: 10),
            Container(
              height: 240,
              width: double.infinity,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: const Color(0xFFF8FAFC),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: const Color(0xFFE2E8F0)),
              ),
              child: Image.network(
                api.uri(
                  '/api/documents/${doc['id']}/preview',
                  {
                    'reveal': revealedAadhaarDocumentId == doc['id']
                        ? 'true'
                        : 'false',
                  },
                ).toString(),
                headers: api.headers,
                fit: BoxFit.contain,
                loadingBuilder: (context, child, progress) => progress == null
                    ? child
                    : const Center(child: CircularProgressIndicator()),
                errorBuilder: (context, error, stackTrace) => const Padding(
                  padding: EdgeInsets.all(16),
                  child: Text('Document preview is unavailable.'),
                ),
              ),
            ),
            const SizedBox(height: 18),
            _sectionTitle('Extracted Fields'),
            const SizedBox(height: 10),
            if (fields.isEmpty)
              const Text('No fields were extracted from this document.')
            else
              Wrap(
                spacing: 10,
                runSpacing: 10,
                children: fields.map((field) {
                  final item = field as Map<String, dynamic>;
                  final label = item['field_name']?.toString() ?? 'Field';
                  final value = item['field_value']?.toString() ?? '-';
                  return Container(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 12, vertical: 10),
                    constraints:
                        const BoxConstraints(minWidth: 150, maxWidth: 220),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF8FAFF),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(label,
                            style: TextStyle(
                                color: Colors.grey[600],
                                fontSize: 11,
                                fontWeight: FontWeight.w600)),
                        const SizedBox(height: 4),
                        Text(value,
                            style: const TextStyle(
                                color: Color(0xFF111827),
                                fontWeight: FontWeight.w700)),
                      ],
                    ),
                  );
                }).toList(),
              ),
            if (doc['contains_aadhaar'] == true ||
                fields.any((field) =>
                    (field as Map<String, dynamic>)['field_name'] ==
                    'aadhaar_number')) ...[
              const SizedBox(height: 10),
              OutlinedButton.icon(
                onPressed: revealedAadhaarDocumentId == doc['id']
                    ? hideSelectedAadhaar
                    : revealSelectedAadhaar,
                icon: Icon(revealedAadhaarDocumentId == doc['id']
                    ? Icons.visibility_off_outlined
                    : Icons.visibility_outlined),
                label: Text(revealedAadhaarDocumentId == doc['id']
                    ? 'Hide Aadhaar and source preview'
                    : 'Reveal Aadhaar and source preview'),
              ),
              if (revealedAadhaarDocumentId == doc['id'] &&
                  revealedAadhaar != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: SelectableText('Aadhaar: $revealedAadhaar'),
                ),
            ],
            const SizedBox(height: 18),
            if (needsReview) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFFFFBEB),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFFFDE68A)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Review Needed',
                      style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w800,
                          color: Color(0xFF92400E)),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(
                          child: FilledButton.icon(
                            onPressed: approveSelected,
                            icon: const Icon(Icons.check_circle_rounded,
                                size: 18),
                            label: const Text('Approve'),
                            style: FilledButton.styleFrom(
                              backgroundColor: const Color(0xFF10B981),
                              foregroundColor: Colors.white,
                              padding:
                                  const EdgeInsets.symmetric(vertical: 12),
                              shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(10)),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        OutlinedButton.icon(
                          onPressed: editSelectedMetadata,
                          icon: const Icon(
                              Icons.drive_file_rename_outline_rounded,
                              size: 18),
                          label: const Text('Edit filing'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
            ],
            _sectionTitle('Actions'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (!needsReview)
                  OutlinedButton.icon(
                    onPressed: editSelectedMetadata,
                    icon: const Icon(Icons.drive_file_rename_outline_rounded,
                        size: 17),
                    label: const Text('Edit'),
                  ),
                OutlinedButton.icon(
                  onPressed: emailData['configured'] == true
                      ? emailSelected
                      : configureEmail,
                  icon: const Icon(Icons.email_outlined, size: 17),
                  label: Text(emailData['configured'] == true
                      ? 'Email'
                      : 'Set up email'),
                ),
                OutlinedButton.icon(
                  onPressed: downloadSelected,
                  icon: const Icon(Icons.download_outlined, size: 17),
                  label: const Text('Save copy'),
                ),
                PopupMenuButton<String>(
                  tooltip: 'More actions',
                  onSelected: (value) {
                    switch (value) {
                      case 'print':
                        printSelected();
                      case 'watermark':
                        _showPurposeShareDialog(doc['id'] as int, fileName);
                      case 'tags':
                        editSelectedTags();
                      case 'zip':
                        exportSelectedArchive();
                      case 'merge':
                        mergeDocuments();
                      case 'reprocess':
                        reprocessSelected();
                    }
                  },
                  itemBuilder: (context) => const [
                    PopupMenuItem(
                      value: 'print',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.print_outlined),
                        title: Text('Print with QR mark'),
                      ),
                    ),
                    PopupMenuItem(
                      value: 'watermark',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.verified_user_outlined),
                        title: Text('Share KYC watermark'),
                      ),
                    ),
                    PopupMenuItem(
                      value: 'tags',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.sell_outlined),
                        title: Text('Edit tags'),
                      ),
                    ),
                    PopupMenuItem(
                      value: 'zip',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.archive_outlined),
                        title: Text('Export ZIP'),
                      ),
                    ),
                    PopupMenuItem(
                      value: 'merge',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.picture_as_pdf_outlined),
                        title: Text('Merge to PDF'),
                      ),
                    ),
                    PopupMenuItem(
                      value: 'reprocess',
                      child: ListTile(
                        dense: true,
                        leading: Icon(Icons.refresh_rounded),
                        title: Text('Reprocess'),
                      ),
                    ),
                  ],
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 12, vertical: 9),
                    decoration: BoxDecoration(
                      border: Border.all(color: const Color(0xFFCBD5E1)),
                      borderRadius: BorderRadius.circular(20),
                      color: const Color(0xFFF8FAFC),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.more_horiz_rounded, size: 18),
                        SizedBox(width: 6),
                        Text('More',
                            style: TextStyle(
                                fontSize: 13, fontWeight: FontWeight.w600)),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _sectionTitle(String title) {
    return Text(
      title,
      style: const TextStyle(
          fontSize: 15, fontWeight: FontWeight.w800, color: Color(0xFF111827)),
    );
  }

  Widget decisionChip(String decision, {String? status}) {
    final label = switch (status) {
      'processing' => 'PROCESSING',
      'failed' => 'FAILED',
      'approved' || 'corrected' => 'CONFIRMED',
      _ => decision.isEmpty ? 'UNCLASSIFIED' : decision.toUpperCase(),
    };
    final color = switch (label) {
      'GREEN' => const Color(0xFF18864B),
      'YELLOW' => const Color(0xFFA66F00),
      'RED' => const Color(0xFFB42318),
      'CONFIRMED' => const Color(0xFF2C8178),
      _ => const Color(0xFF64748B),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style:
            TextStyle(color: color, fontSize: 11, fontWeight: FontWeight.w800),
      ),
    );
  }

  Widget textField(TextEditingController controller, String hint,
      {bool obscure = false}) {
    return TextField(
      controller: controller,
      obscureText: obscure,
      style: const TextStyle(fontSize: 14),
      decoration: InputDecoration(
        hintText: hint,
        filled: true,
        fillColor: Colors.white,
        isDense: true,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Color(0xFFE5E7EB)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Color(0xFFE5E7EB)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Color(0xFF2C8178)),
        ),
      ),
    );
  }
}
