typedef Json = Map<String, dynamic>;

class Account {
  const Account(this.username, this.administrator, this.mustChangePassword);

  factory Account.fromJson(Json json) => Account(
    json['username'] as String,
    json['administrator'] as bool,
    json['mustChangePassword'] as bool,
  );

  final String username;
  final bool administrator;
  final bool mustChangePassword;
}

class BillingEntity {
  const BillingEntity(this.code, this.name);

  factory BillingEntity.fromJson(Json json) => BillingEntity(
    json['code'] as String,
    json['name'] as String,
  );

  final String code;
  final String name;

  String get shortName => switch (code) {
    'haisheng' => '海盛鼎铭',
    'haizhilian' => '海之恋',
    _ => name,
  };
}

class StockItem {
  const StockItem({
    required this.productId,
    required this.sku,
    required this.name,
    required this.spec,
    required this.baseUnit,
    required this.caseUnits,
    required this.quantity,
    required this.shippedByEntity,
  });

  factory StockItem.fromJson(Json json) => StockItem(
    productId: json['productId'] as int,
    sku: json['sku'] as String,
    name: json['name'] as String,
    spec: json['spec'] as String,
    baseUnit: json['baseUnit'] as String,
    caseUnits: json['caseUnits'] as int,
    quantity: json['quantity'] as int,
    shippedByEntity: Map<String, int>.from(json['shippedByEntity'] as Map),
  );

  final int productId;
  final String sku, name, spec, baseUnit;
  final int caseUnits, quantity;
  final Map<String, int> shippedByEntity;
}

enum OrderKind {
  purchase('PURCHASE', '采购入库', 'CG'),
  sale('SALE', '销售出库', 'XS');

  const OrderKind(this.apiValue, this.label, this.prefix);
  final String apiValue, label, prefix;

  static OrderKind fromJson(Object? value) => values.firstWhere(
    (kind) => kind.apiValue == value,
    orElse: () => throw const FormatException('未知单据类型'),
  );

  String number(int id) => '$prefix-${id.toString().padLeft(6, '0')}';
}

class StockMovement {
  const StockMovement({
    required this.orderId,
    required this.kind,
    required this.entityName,
    required this.partnerName,
    required this.baseUnit,
    required this.quantityChange,
    required this.createdAt,
    required this.voidedAt,
  });

  factory StockMovement.fromJson(Json json) => StockMovement(
    orderId: json['orderId'] as int,
    kind: OrderKind.fromJson(json['kind']),
    entityName: json['entityName'] as String,
    partnerName: json['partnerName'] as String,
    baseUnit: json['baseUnit'] as String,
    quantityChange: json['quantityChange'] as int,
    createdAt: DateTime.parse(json['createdAt'] as String),
    voidedAt: _time(json['voidedAt']),
  );

  final int orderId, quantityChange;
  final OrderKind kind;
  final String entityName, partnerName, baseUnit;
  final DateTime createdAt;
  final DateTime? voidedAt;
}

class StockOrder {
  const StockOrder({
    required this.id,
    required this.kind,
    required this.entityName,
    required this.partnerName,
    required this.warehouse,
    required this.total,
    required this.note,
    required this.createdAt,
    required this.voidedAt,
  });

  factory StockOrder.fromJson(Json json) => StockOrder(
    id: json['id'] as int,
    kind: OrderKind.fromJson(json['kind']),
    entityName: json['entityName'] as String,
    partnerName: json['partnerName'] as String,
    warehouse: json['warehouse'] as String,
    total: json['total'] as num,
    note: json['note'] as String,
    createdAt: DateTime.parse(json['createdAt'] as String),
    voidedAt: _time(json['voidedAt']),
  );

  final int id;
  final OrderKind kind;
  final String entityName, partnerName, warehouse, note;
  final num total;
  final DateTime createdAt;
  final DateTime? voidedAt;
  String get number => kind.number(id);
}

class OrderLine {
  const OrderLine(this.name, this.spec, this.quantity, this.unit, this.price);

  factory OrderLine.fromJson(Json json) => OrderLine(
    json['name'] as String,
    json['spec'] as String,
    json['quantity'] as int,
    json['unitLabel'] as String,
    json['unitPrice'] as num,
  );

  final String name, spec, unit;
  final int quantity;
  final num price;
}

class OrderDetail {
  const OrderDetail(this.order, this.lines);

  factory OrderDetail.fromJson(Json json) => OrderDetail(
    StockOrder.fromJson(json['order'] as Json),
    (json['lines'] as List).cast<Json>().map(OrderLine.fromJson).toList(),
  );

  final StockOrder order;
  final List<OrderLine> lines;
}

DateTime? _time(Object? value) => value == null ? null : DateTime.parse(value as String);

String chinaTime(DateTime time) {
  final local = time.toUtc().add(const Duration(hours: 8));
  return local.toIso8601String().substring(0, 16).replaceFirst('T', ' ');
}

String money(num amount) => '¥${amount.toStringAsFixed(2)}';
