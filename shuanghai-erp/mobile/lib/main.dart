import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'erp_api.dart';
import 'models.dart';
import 'workspace.dart';

void main() => runApp(const ErpApp());

class ErpApp extends StatefulWidget {
  const ErpApp({super.key});

  @override
  State<ErpApp> createState() => _ErpAppState();
}

class _ErpAppState extends State<ErpApp> {
  static const _serverDefault = String.fromEnvironment('ERP_API_BASE_URL');
  final _navigator = GlobalKey<NavigatorState>();
  ErpApi? _api;
  Account? _account;
  String _server = _serverDefault;
  String? _notice;
  bool _changeRequested = false;

  Future<void> _login(String server, String username, String password) async {
    final base = ErpApi.parseBase(server, allowLocalHttp: kDebugMode && ErpApi.localHttpAllowed);
    late final ErpApi candidate;
    candidate = ErpApi(base, onSessionEnded: () {
      if (identical(_api, candidate)) _endSession('会话已过期，请重新登录');
    });
    try {
      final account = await candidate.login(username, password);
      if (!mounted) { candidate.close(); return; }
      setState(() {
        _api = candidate;
        _account = account;
        _server = server;
        _notice = null;
      });
    } catch (_) {
      candidate.close();
      rethrow;
    }
  }

  void _endSession(String? notice) {
    if (!mounted) return;
    _navigator.currentState?.popUntil((route) => route.isFirst);
    _api?.close();
    setState(() {
      _api = null;
      _account = null;
      _changeRequested = false;
      _notice = notice;
    });
  }

  Future<void> _logout() async {
    final api = _api;
    if (api == null) return;
    await api.logout();
    if (identical(_api, api)) _endSession(null);
  }

  Future<void> _changePassword(String current, String next) async {
    final api = _api;
    if (api == null) return;
    await api.changePassword(current, next);
    if (identical(_api, api)) _endSession('密码已修改，请用新密码登录');
  }

  @override
  void dispose() {
    _api?.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final account = _account;
    return MaterialApp(
      navigatorKey: _navigator,
      debugShowCheckedModeBanner: false,
      title: '双海进销存',
      locale: const Locale('zh', 'CN'),
      supportedLocales: const [Locale('zh', 'CN')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff125f53)),
      ),
      home: account == null
        ? _LoginScreen(server: _server, notice: _notice, onLogin: _login)
        : account.mustChangePassword || _changeRequested
          ? _PasswordScreen(
              requiredChange: account.mustChangePassword,
              onSave: _changePassword,
              onExit: account.mustChangePassword ? _logout : () async {
                if (mounted) setState(() => _changeRequested = false);
              },
            )
          : Workspace(
              api: _api!, account: account, onLogout: _logout,
              onChangePassword: () => setState(() => _changeRequested = true),
            ),
    );
  }
}

class _LoginScreen extends StatefulWidget {
  const _LoginScreen({required this.server, required this.notice, required this.onLogin});
  final String server;
  final String? notice;
  final Future<void> Function(String, String, String) onLogin;

  @override
  State<_LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<_LoginScreen> {
  final _form = GlobalKey<FormState>();
  late final _server = TextEditingController(text: widget.server);
  final _username = TextEditingController();
  final _password = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    if (_busy || !_form.currentState!.validate()) return;
    FocusScope.of(context).unfocus();
    setState(() { _busy = true; _error = null; });
    try {
      await widget.onLogin(_server.text.trim(), _username.text.trim(), _password.text);
    } catch (error) {
      if (mounted) setState(() => _error = messageFor(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _server.dispose(); _username.dispose(); _password.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => _AccessLayout(
    title: '员工登录',
    child: Form(
      key: _form,
      child: AutofillGroup(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (widget.notice != null) _Feedback(widget.notice!, error: false),
            TextFormField(
              enabled: !_busy, controller: _server, keyboardType: TextInputType.url,
              textInputAction: TextInputAction.next, autocorrect: false,
              decoration: const InputDecoration(labelText: 'ERP 服务地址', hintText: 'https://erp.example.com', border: OutlineInputBorder()),
              validator: (value) {
                try {
                  ErpApi.parseBase(value ?? '', allowLocalHttp: kDebugMode && ErpApi.localHttpAllowed);
                  return null;
                } on ApiException catch (error) { return error.message; }
              },
            ),
            const SizedBox(height: 14),
            TextFormField(
              enabled: !_busy, controller: _username, textInputAction: TextInputAction.next,
              autocorrect: false, autofillHints: const [AutofillHints.username],
              decoration: const InputDecoration(labelText: '账号', border: OutlineInputBorder()),
              validator: (value) => (value ?? '').trim().isEmpty ? '请输入账号' : null,
            ),
            const SizedBox(height: 14),
            TextFormField(
              enabled: !_busy, controller: _password, obscureText: true,
              autofillHints: const [AutofillHints.password],
              decoration: const InputDecoration(labelText: '密码', border: OutlineInputBorder()),
              validator: (value) => (value ?? '').isEmpty ? '请输入密码' : null,
              onFieldSubmitted: (_) => _submit(),
            ),
            const SizedBox(height: 16),
            if (_error != null) _Feedback(_error!),
            FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? '正在登录…' : '登录')),
          ],
        ),
      ),
    ),
  );
}

class _PasswordScreen extends StatefulWidget {
  const _PasswordScreen({required this.requiredChange, required this.onSave, required this.onExit});
  final bool requiredChange;
  final Future<void> Function(String, String) onSave;
  final Future<void> Function() onExit;

  @override
  State<_PasswordScreen> createState() => _PasswordScreenState();
}

class _PasswordScreenState extends State<_PasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _repeat = TextEditingController();
  bool _busy = false;
  String? _error;

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    FocusScope.of(context).unfocus();
    setState(() { _busy = true; _error = null; });
    try { await action(); }
    catch (error) { if (mounted) setState(() => _error = messageFor(error)); }
    finally { if (mounted) setState(() => _busy = false); }
  }

  @override
  void dispose() {
    _current.dispose(); _next.dispose(); _repeat.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => _AccessLayout(
    title: '修改密码',
    child: Form(
      key: _form,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (widget.requiredChange) const _Feedback('请先修改初始密码，再登录办理业务。', error: false),
          TextFormField(
            enabled: !_busy, controller: _current, obscureText: true,
            decoration: const InputDecoration(labelText: '当前密码', border: OutlineInputBorder()),
            validator: (value) => (value ?? '').isEmpty ? '请输入当前密码' : null,
          ),
          const SizedBox(height: 14),
          TextFormField(
            enabled: !_busy, controller: _next, obscureText: true,
            autofillHints: const [AutofillHints.newPassword],
            decoration: const InputDecoration(labelText: '新密码', helperText: '使用 15–128 个字符', border: OutlineInputBorder()),
            validator: (value) {
              final text = value ?? '';
              return text.trim().isEmpty || text.runes.length < 15 || text.runes.length > 128
                ? '请输入 15–128 个字符' : null;
            },
          ),
          const SizedBox(height: 10),
          TextFormField(
            enabled: !_busy, controller: _repeat, obscureText: true,
            decoration: const InputDecoration(labelText: '确认新密码', border: OutlineInputBorder()),
            validator: (value) => value != _next.text ? '两次输入的新密码不同' : null,
          ),
          const SizedBox(height: 16),
          if (_error != null) _Feedback(_error!),
          FilledButton(
            onPressed: _busy ? null : () {
              if (_form.currentState!.validate()) _run(() => widget.onSave(_current.text, _next.text));
            },
            child: Text(_busy ? '正在处理…' : '保存新密码'),
          ),
          TextButton(onPressed: _busy ? null : () => _run(widget.onExit), child: Text(widget.requiredChange ? '退出登录' : '取消')),
        ],
      ),
    ),
  );
}

class _AccessLayout extends StatelessWidget {
  const _AccessLayout({required this.title, required this.child});
  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text('双海进销存', style: theme.textTheme.titleMedium?.copyWith(color: theme.colorScheme.primary)),
                  const SizedBox(height: 8),
                  Text(title, style: theme.textTheme.headlineMedium),
                  const SizedBox(height: 24),
                  child,
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Feedback extends StatelessWidget {
  const _Feedback(this.message, {this.error = true});
  final String message;
  final bool error;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Text(message, style: TextStyle(color: error ? Theme.of(context).colorScheme.error : null)),
    ),
  );
}
