import 'dart:convert';
import 'dart:io';

import 'package:erp_mobile/erp_api.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('validates the server URL and keeps the API on the selected origin', () {
    expect(ErpApi.parseBase('https://erp.example.com/warehouse/').path, '/warehouse/api/');
    expect(ErpApi.parseBase('https://erp.example.com/api/').path, '/api/');
    expect(() => ErpApi.parseBase('https://user@erp.example.com'), throwsA(isA<ApiException>()));
    expect(() => ErpApi.parseBase('http://erp.example.com', allowLocalHttp: true), throwsA(isA<ApiException>()));
    expect(() => ErpApi.parseBase('http://10.0.2.2:5175'), throwsA(isA<ApiException>()));
    expect(ErpApi.parseBase('http://10.0.2.2:5175', allowLocalHttp: true).port, 5175);
  });

  test('login rotates the session, reads shared stock and reports expiry', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() => server.close(force: true));
    var ended = 0;
    var expired = false;
    var acceptedLogin = false;
    var csrfCount = 0;
    server.listen((request) async {
      String? session;
      for (final cookie in request.cookies) {
        if (cookie.name == 'ERPSESSION') session = cookie.value;
      }
      switch (request.uri.path) {
        case '/api/auth/csrf':
          csrfCount++;
          request.response.cookies.add(Cookie('ERPSESSION', session ?? 'anonymous-session')..path = '/');
          _json(request, {'headerName': 'X-CSRF-TOKEN', 'token': 'csrf-$csrfCount'});
        case '/api/auth/login':
          final form = Uri.splitQueryString(await utf8.decoder.bind(request).join());
          acceptedLogin = request.method == 'POST' && session == 'anonymous-session' &&
            request.headers.value('X-CSRF-TOKEN') == 'csrf-1' && form['username'] == 'test-user' && form['password'] == 'test only +&';
          if (acceptedLogin) {
            request.response.cookies.add(Cookie('ERPSESSION', 'authenticated-session')..path = '/');
            request.response.statusCode = HttpStatus.noContent;
          } else {
            request.response.statusCode = HttpStatus.unauthorized;
          }
        case '/api/auth/session':
          if (session == 'authenticated-session') {
            _json(request, {'username': 'test-user', 'administrator': false, 'mustChangePassword': false});
          } else {
            _json(request, {'code': 'UNAUTHENTICATED'}, status: 401);
          }
        case '/api/stock':
          if (session != 'authenticated-session' || expired) {
            _json(request, {'code': 'UNAUTHENTICATED', 'message': '请先登录'}, status: 401);
          } else if (request.uri.queryParameters['warehouse'] != 'SHARED') {
            _json(request, {'message': '库存账错误'}, status: 400);
          } else {
            _json(request, [{'productId': 1, 'sku': 'P1', 'name': '卷纸', 'spec': '', 'baseUnit': '包', 'caseUnits': 20, 'quantity': 115, 'shippedByEntity': {'haisheng': 20, 'haizhilian': 65}}]);
          }
        default:
          request.response.statusCode = HttpStatus.notFound;
      }
      await request.response.close();
    });
    final api = ErpApi(ErpApi.parseBase('http://127.0.0.1:${server.port}', allowLocalHttp: true), onSessionEnded: () => ended++);
    addTearDown(api.close);
    final account = await api.login('test-user', 'test only +&');
    expect(acceptedLogin, isTrue);
    expect(account.username, 'test-user');
    final item = (await api.stock()).single;
    expect(item.quantity, 115);
    expect(item.shippedByEntity, {'haisheng': 20, 'haizhilian': 65});
    expired = true;
    await expectLater(api.stock(), throwsA(isA<ApiException>().having((error) => error.status, 'status', 401)));
    expect(ended, 1);
  });
}

void _json(HttpRequest request, Object value, {int status = 200}) {
  request.response.statusCode = status;
  request.response.headers.contentType = ContentType.json;
  request.response.write(jsonEncode(value));
}
