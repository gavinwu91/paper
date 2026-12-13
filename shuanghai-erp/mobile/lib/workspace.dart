import 'package:flutter/material.dart';

import 'erp_api.dart';
import 'models.dart';

String messageFor(Object error) => error is ApiException ? error.message : '暂时无法完成操作，请重试';

class Workspace extends StatefulWidget {
  const Workspace({
    super.key, required this.api, required this.account, required this.onLogout, required this.onChangePassword,
  });
  final ErpApi api;
  final Account account;
  final Future<void> Function() onLogout;
  final VoidCallback onChangePassword;

  @override
  State<Workspace> createState() => _WorkspaceState();
}

class _WorkspaceState extends State<Workspace> {
  int _selected = 0;
  bool _leaving = false;

  Future<void> _logout() async {
    if (_leaving) return;
    setState(() => _leaving = true);
    try { await widget.onLogout(); }
    catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(messageFor(error))));
    } finally { if (mounted) setState(() => _leaving = false); }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(const ['库存查询', '采购与销售', '我的账号'][_selected]),
    ),
    body: SafeArea(
      top: false, bottom: false,
      child: switch (_selected) {
        0 => _StockScreen(api: widget.api),
        1 => _OrdersScreen(api: widget.api),
        _ => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Card(
              child: ListTile(
                leading: const Icon(Icons.account_circle_outlined),
                title: Text(widget.account.username),
                subtitle: Text('${widget.account.administrator ? '管理员' : '员工'}\n${widget.api.base.authority}'),
                isThreeLine: true,
              ),
            ),
            const SizedBox(height: 16),
            OutlinedButton(onPressed: _leaving ? null : widget.onChangePassword, child: const Text('修改密码')),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: _leaving ? null : _logout, child: Text(_leaving ? '正在退出…' : '退出登录')),
          ],
        ),
      },
    ),
    bottomNavigationBar: NavigationBar(
      selectedIndex: _selected,
      onDestinationSelected: (index) => setState(() => _selected = index),
      destinations: const [
        NavigationDestination(icon: Icon(Icons.inventory_2_outlined), selectedIcon: Icon(Icons.inventory_2), label: '库存'),
        NavigationDestination(icon: Icon(Icons.receipt_long_outlined), selectedIcon: Icon(Icons.receipt_long), label: '单据'),
        NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: '我的'),
      ],
    ),
  );
}

class _StockScreen extends StatefulWidget {
  const _StockScreen({required this.api});
  final ErpApi api;

  @override
  State<_StockScreen> createState() => _StockScreenState();
}

class _StockScreenState extends State<_StockScreen> {
  late Future<({List<StockItem> items, List<BillingEntity> companies})> _data = _load();
  String _query = '';

  Future<({List<StockItem> items, List<BillingEntity> companies})> _load() async {
    final results = await Future.wait<Object>([widget.api.stock(), widget.api.companies()]);
    return (items: results[0] as List<StockItem>, companies: results[1] as List<BillingEntity>);
  }

  Future<void> _refresh() async {
    final next = _load();
    setState(() => _data = next);
    try { await next; } catch (_) { /* The FutureBuilder renders the error. */ }
  }

  @override
  Widget build(BuildContext context) => Column(
    children: [
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 6, 16, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('共用库存', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 4),
            const Text('剩余量为库房共用余额，累计出货按公司抬头统计。'),
            const SizedBox(height: 12),
            TextField(
              onChanged: (value) => setState(() => _query = value.trim().toLowerCase()),
              decoration: const InputDecoration(
                labelText: '搜索商品', hintText: '编码、名称或规格', prefixIcon: Icon(Icons.search), border: OutlineInputBorder(),
              ),
            ),
          ],
        ),
      ),
      Expanded(
        child: FutureBuilder(
          future: _data,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) return const _Loading();
            if (snapshot.hasError) return _StateMessage(messageFor(snapshot.error!), retry: _refresh);
            final data = snapshot.data!;
            final items = data.items.where((item) => [item.sku, item.name, item.spec]
              .any((value) => value.toLowerCase().contains(_query))).toList();
            return RefreshIndicator(
              onRefresh: _refresh,
              child: items.isEmpty
                ? ListView(physics: const AlwaysScrollableScrollPhysics(), children: [
                    _StateMessage(_query.isEmpty ? '暂无库存商品' : '没有匹配的商品'),
                  ])
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    itemCount: items.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    itemBuilder: (context, index) {
                      final item = items[index];
                      return _StockCard(item: item, companies: data.companies, onTap: () {
                        Navigator.of(context).push<void>(MaterialPageRoute(builder: (_) => _MovementsPage(api: widget.api, item: item)));
                      });
                    },
                  ),
            );
          },
        ),
      ),
    ],
  );
}

class _StockCard extends StatelessWidget {
  const _StockCard({required this.item, required this.companies, required this.onTap});
  final StockItem item;
  final List<BillingEntity> companies;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final caseText = item.caseUnits > 0
      ? '${item.quantity ~/ item.caseUnits} 箱 ${item.quantity % item.caseUnits} ${item.baseUnit}' : '';
    return Card.outlined(
      margin: EdgeInsets.zero,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(item.name, style: theme.textTheme.titleMedium)),
              const Icon(Icons.chevron_right),
            ]),
            Text([item.sku, item.spec].where((value) => value.isNotEmpty).join(' · ')),
            const SizedBox(height: 12),
            Text('剩余 ${item.quantity} ${item.baseUnit}', style: theme.textTheme.titleLarge?.copyWith(color: theme.colorScheme.primary)),
            if (caseText.isNotEmpty) Text('折合 $caseText'),
            if (companies.isNotEmpty) const Divider(height: 20),
            Wrap(spacing: 20, runSpacing: 8, children: [
              for (final company in companies)
                Text('${company.shortName}出货 ${item.shippedByEntity[company.code] ?? 0} ${item.baseUnit}'),
            ]),
          ]),
        ),
      ),
    );
  }
}

class _MovementsPage extends StatelessWidget {
  const _MovementsPage({required this.api, required this.item});
  final ErpApi api;
  final StockItem item;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('库存变动')),
    body: SafeArea(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
          child: Text('${item.name} · ${item.sku}', style: Theme.of(context).textTheme.titleMedium),
        ),
        Expanded(child: _PagedResults<StockMovement>(
          fetch: (beforeId) => api.movements(item.productId, beforeId: beforeId),
          id: (entry) => entry.orderId,
          empty: '该商品暂无库存变动',
          row: (context, entry) {
            final direction = entry.quantityChange > 0 ? '+' : '';
            return ListTile(
              title: Text('${entry.kind.number(entry.orderId)} · ${entry.kind.label}  $direction${entry.quantityChange} ${entry.baseUnit}'),
              subtitle: Text([
                '${entry.entityName} · ${entry.partnerName}',
                chinaTime(entry.createdAt),
                if (entry.voidedAt != null) '作废冲回 ${-entry.quantityChange} ${entry.baseUnit} · ${chinaTime(entry.voidedAt!)}',
              ].join('\n')),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => _openOrder(context, api, entry.orderId),
            );
          },
        )),
      ]),
    ),
  );
}

class _OrdersScreen extends StatefulWidget {
  const _OrdersScreen({required this.api});
  final ErpApi api;

  @override
  State<_OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends State<_OrdersScreen> {
  OrderKind _kind = OrderKind.purchase;

  @override
  Widget build(BuildContext context) {
    final kind = _kind;
    return Column(children: [
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 6, 16, 12),
        child: SegmentedButton<OrderKind>(
          segments: OrderKind.values.map((item) => ButtonSegment(value: item, label: Text(item.label))).toList(),
          selected: {kind},
          onSelectionChanged: (selected) => setState(() => _kind = selected.single),
        ),
      ),
      Expanded(child: _PagedResults<StockOrder>(
        key: ValueKey(kind), fetch: (beforeId) => widget.api.orders(kind, beforeId: beforeId),
        id: (order) => order.id, empty: '暂无${kind.label}单',
        row: (context, order) => ListTile(
          title: Text('${order.number} · ${order.partnerName}'),
          subtitle: Text('${order.entityName}\n${chinaTime(order.createdAt)} · ${order.voidedAt == null ? '已过账' : '已作废'}'),
          isThreeLine: true,
          trailing: Text(money(order.total)),
          onTap: () => _openOrder(context, widget.api, order.id),
        ),
      )),
    ]);
  }
}

void _openOrder(BuildContext context, ErpApi api, int id) {
  Navigator.of(context).push<void>(MaterialPageRoute(builder: (_) => _OrderPage(api: api, id: id)));
}

class _OrderPage extends StatefulWidget {
  const _OrderPage({required this.api, required this.id});
  final ErpApi api;
  final int id;

  @override
  State<_OrderPage> createState() => _OrderPageState();
}

class _OrderPageState extends State<_OrderPage> {
  late Future<OrderDetail> _detail = widget.api.order(widget.id);

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('单据详情')),
    body: SafeArea(child: FutureBuilder<OrderDetail>(
      future: _detail,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) return const _Loading();
        if (snapshot.hasError) return _StateMessage(messageFor(snapshot.error!), retry: () {
          setState(() => _detail = widget.api.order(widget.id));
        });
        final detail = snapshot.data!;
        final order = detail.order;
        final warehouse = switch (order.warehouse) {
          'SHARED' => '共用库存', 'HAISHENG' => '海盛鼎铭库存', 'HAIZHILIAN' => '海之恋库存', _ => order.warehouse,
        };
        return ListView(padding: const EdgeInsets.all(16), children: [
          Text('${order.kind.label} · ${order.number}', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 8),
          Text(order.entityName),
          Text('${order.kind == OrderKind.purchase ? '供应商' : '客户'} · ${order.partnerName}'),
          Text('$warehouse · ${chinaTime(order.createdAt)}'),
          Text(order.voidedAt == null ? '已过账' : '已作废 · ${chinaTime(order.voidedAt!)}'),
          if (order.note.isNotEmpty) ...[const SizedBox(height: 8), Text('备注：${order.note}')],
          const Divider(height: 24),
          for (final line in detail.lines)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(line.name),
              subtitle: Text([line.spec, '${line.quantity} ${line.unit} × ${money(line.price)}'].where((value) => value.isNotEmpty).join(' · ')),
            ),
          const Divider(),
          Text('合计 ${money(order.total)}', style: Theme.of(context).textTheme.titleMedium),
        ]);
      },
    )),
  );
}

class _PagedResults<T> extends StatefulWidget {
  const _PagedResults({super.key, required this.fetch, required this.id, required this.empty, required this.row});
  final Future<List<T>> Function(int? beforeId) fetch;
  final int Function(T) id;
  final String empty;
  final Widget Function(BuildContext, T) row;

  @override
  State<_PagedResults<T>> createState() => _PagedResultsState<T>();
}

class _PagedResultsState<T> extends State<_PagedResults<T>> {
  static const _pageSize = 100;
  List<T> _items = [];
  String? _error;
  bool _busy = false;
  bool _more = false;
  bool _retryAppend = false;

  @override
  void initState() { super.initState(); _load(); }

  Future<void> _load({bool append = false}) async {
    if (_busy) return;
    setState(() { _busy = true; _error = null; });
    try {
      final items = await widget.fetch(append ? widget.id(_items.last) : null);
      if (!mounted) return;
      setState(() {
        _items = append ? [..._items, ...items] : items;
        _more = items.length == _pageSize;
      });
    } catch (error) {
      if (mounted) setState(() { _error = messageFor(error); _retryAppend = append; });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_busy && _items.isEmpty) return const _Loading();
    if (_error != null && _items.isEmpty) return _StateMessage(_error!, retry: _load);
    final footer = _more || _error != null;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: _items.isEmpty ? 1 : _items.length + (footer ? 1 : 0),
        itemBuilder: (context, index) {
          if (_items.isEmpty) return _StateMessage(widget.empty);
          if (index < _items.length) return widget.row(context, _items[index]);
          return Padding(
            padding: const EdgeInsets.all(16),
            child: Column(children: [
              if (_error != null) Text(_error!),
              TextButton(
                onPressed: _busy ? null : () => _load(append: _error == null ? _more : _retryAppend),
                child: Text(_busy ? '正在读取…' : _error != null ? '重试' : '加载更早单据'),
              ),
            ]),
          );
        },
      ),
    );
  }
}

class _Loading extends StatelessWidget {
  const _Loading();
  @override
  Widget build(BuildContext context) => const Center(child: CircularProgressIndicator(semanticsLabel: '正在读取'));
}

class _StateMessage extends StatelessWidget {
  const _StateMessage(this.message, {this.retry});
  final String message;
  final VoidCallback? retry;

  @override
  Widget build(BuildContext context) => Center(child: Padding(
    padding: const EdgeInsets.all(24),
    child: Column(mainAxisSize: MainAxisSize.min, children: [
      Text(message, textAlign: TextAlign.center),
      if (retry != null) TextButton(onPressed: retry, child: const Text('重试')),
    ]),
  ));
}
