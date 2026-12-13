import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'models.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.status, this.code});

  final String message;
  final int? status;
  final String? code;
  @override
  String toString() => message;
}

class ErpApi {
  ErpApi(this.base, {this.onSessionEnded})
    : _client = HttpClient()..connectionTimeout = const Duration(seconds: 10);

  static const localHttpAllowed = bool.fromEnvironment('ERP_ALLOW_LOCAL_HTTP');
  static const _timeout = Duration(seconds: 15);
  static const _sessionName = 'ERPSESSION';
  final Uri base;
  final HttpClient _client;
  final void Function()? onSessionEnded;
  Cookie? _session;
  Future<({String header, String token})>? _csrfRequest;

  static Uri parseBase(String input, {bool allowLocalHttp = false}) {
    final uri = Uri.tryParse(input.trim());
    if (uri == null || uri.host.isEmpty || uri.userInfo.isNotEmpty || uri.hasQuery || uri.hasFragment) {
      throw const ApiException('请输入完整的服务地址，例如 https://erp.example.com');
    }
    final local = ['10.0.2.2', '127.0.0.1', 'localhost', '::1'].contains(uri.host);
    if (uri.scheme != 'https' && !(allowLocalHttp && local && uri.scheme == 'http')) {
      throw const ApiException('服务地址需要使用 HTTPS');
    }
    var path = uri.path.replaceFirst(RegExp(r'/+$'), '');
    if (!path.endsWith('/api')) path += '/api';
    return uri.replace(path: '$path/');
  }

  Future<Account> login(String username, String password) async {
    await _request(
      'POST', 'auth/login',
      body: Uri(queryParameters: {'username': username, 'password': password}).query,
      contentType: ContentType('application', 'x-www-form-urlencoded', charset: 'utf-8'),
    );
    _csrfRequest = null;
    return account();
  }

  Future<Account> account() => _object('auth/session', Account.fromJson);

  Future<void> logout() async {
    await _request('POST', 'auth/logout');
    _forgetSession();
  }

  Future<void> changePassword(String current, String next) async {
    await _request(
      'POST', 'auth/password',
      body: jsonEncode({'currentPassword': current, 'newPassword': next}),
      contentType: ContentType.json,
    );
    _forgetSession();
  }

  Future<List<BillingEntity>> companies() => _list('billing-entities', BillingEntity.fromJson);

  Future<List<StockItem>> stock() => _list('stock?warehouse=SHARED', StockItem.fromJson);

  Future<List<StockMovement>> movements(int productId, {int? beforeId}) => _list(
    'stock/movements?warehouse=SHARED&productId=$productId${_cursor(beforeId)}',
    StockMovement.fromJson,
  );

  Future<List<StockOrder>> orders(OrderKind kind, {int? beforeId}) => _list(
    'stock-orders?kind=${kind.apiValue}${_cursor(beforeId)}', StockOrder.fromJson,
  );

  Future<OrderDetail> order(int id) => _object('stock-orders/$id', OrderDetail.fromJson);

  static String _cursor(int? id) => id == null ? '' : '&beforeId=$id';

  Future<T> _object<T>(String path, T Function(Json) decode) async {
    final result = await _request('GET', path);
    try { return decode(result as Json); }
    on TypeError { throw const ApiException('服务器返回了无法识别的数据'); }
    on FormatException { throw const ApiException('服务器返回了无法识别的数据'); }
  }

  Future<List<T>> _list<T>(String path, T Function(Json) decode) async {
    final result = await _request('GET', path);
    try { return (result as List).cast<Json>().map(decode).toList(); }
    on TypeError { throw const ApiException('服务器返回了无法识别的数据'); }
    on FormatException { throw const ApiException('服务器返回了无法识别的数据'); }
  }

  Future<({String header, String token})> _loadCsrf() => _object(
    'auth/csrf', (json) => (header: json['headerName'] as String, token: json['token'] as String),
  );

  Future<({String header, String token})> _csrf() async {
    final request = _csrfRequest ??= _loadCsrf();
    try { return await request; }
    catch (_) {
      if (identical(_csrfRequest, request)) _csrfRequest = null;
      rethrow;
    }
  }

  Future<Object?> _request(
    String method, String path, {String? body, ContentType? contentType, bool retry = true}
  ) async {
    final csrf = method == 'GET' ? null : await _csrf();
    final target = base.resolve(path);
    HttpClientRequest? request;
    try {
      request = await _client.openUrl(method, target).timeout(_timeout);
      request.followRedirects = false;
      request.headers.set(HttpHeaders.acceptHeader, 'application/json');
      final session = _session;
      if (session != null && (!session.secure || target.scheme == 'https')) request.cookies.add(session);
      if (csrf != null) request.headers.set(csrf.header, csrf.token);
      if (body != null) {
        request.headers.contentType = contentType;
        request.add(utf8.encode(body));
      }
      final response = await request.close().timeout(_timeout);
      _updateSession(response.cookies);
      final text = await utf8.decoder.bind(response.timeout(_timeout)).join();
      if (response.statusCode >= 300 && response.statusCode < 400) {
        throw const ApiException('服务返回了跳转，请填写最终 HTTPS 地址');
      }
      Object? data;
      if (text.isNotEmpty) {
        try { data = jsonDecode(text); } on FormatException { data = null; }
      }
      if (response.statusCode >= 200 && response.statusCode < 300) {
        if (response.statusCode != 204 && data == null) throw const ApiException('服务器返回了无法识别的数据');
        return data;
      }
      final error = data is Json ? data : const <String, dynamic>{};
      final code = error['code'] is String ? error['code'] as String : null;
      if (response.statusCode == 403 && code == 'CSRF' && retry && method != 'GET') {
        _csrfRequest = null;
        return _request(method, path, body: body, contentType: contentType, retry: false);
      }
      if (response.statusCode == 401 && path != 'auth/login') {
        _forgetSession();
        onSessionEnded?.call();
      }
      final message = error['message'];
      throw ApiException(
        message is String && message.isNotEmpty ? message : '请求失败（${response.statusCode}）',
        status: response.statusCode, code: code,
      );
    } on TimeoutException {
      request?.abort();
      throw const ApiException('连接或响应超时，请检查网络后重试');
    } on HandshakeException {
      throw const ApiException('无法验证服务器证书，请检查 HTTPS 地址和证书');
    } on SocketException {
      throw const ApiException('无法连接 ERP 服务，请检查地址和网络');
    } on HttpException {
      throw const ApiException('ERP 服务连接中断，请重试');
    }
  }

  void _updateSession(List<Cookie> cookies) {
    for (final cookie in cookies) {
      if (cookie.name != _sessionName) continue;
      final domain = cookie.domain;
      if (domain != null && domain.toLowerCase() != base.host.toLowerCase()) continue;
      final expires = cookie.expires;
      if (cookie.value.isEmpty || (cookie.maxAge ?? 1) <= 0 || (expires != null && !expires.isAfter(DateTime.now()))) {
        _forgetSession();
      } else {
        if (_session?.value != cookie.value) _csrfRequest = null;
        _session = cookie;
      }
    }
  }

  void _forgetSession() {
    _session = null;
    _csrfRequest = null;
  }

  void close() {
    _forgetSession();
    _client.close(force: true);
  }
}
