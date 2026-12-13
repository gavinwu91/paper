package cn.shuanghai.erp.inventory;

import java.util.Arrays;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import static cn.shuanghai.erp.inventory.InventoryModels.*;

@RestController
@RequestMapping("/api")
public class InventoryController {
    private final CatalogService catalog;
    private final StockService inventory;

    public InventoryController(CatalogService catalog, StockService inventory) {
        this.catalog = catalog;
        this.inventory = inventory;
    }

    @GetMapping("/partners")
    public List<Partner> partners(@RequestParam PartnerKind kind) {
        return catalog.partners(kind);
    }

    @PostMapping("/partners")
    @ResponseStatus(HttpStatus.CREATED)
    public Partner addPartner(@RequestParam PartnerKind kind, @RequestBody PartnerInput request) {
        return catalog.savePartner(kind, null, request);
    }

    @PutMapping("/partners/{id}")
    public Partner updatePartner(@PathVariable long id, @RequestParam PartnerKind kind,
                                 @RequestBody PartnerInput request) {
        return catalog.savePartner(kind, id, request);
    }

    @GetMapping("/products")
    public List<Product> products() {
        return catalog.products();
    }

    @PostMapping("/products")
    @ResponseStatus(HttpStatus.CREATED)
    public Product addProduct(@RequestBody ProductInput request) {
        return catalog.saveProduct(null, request);
    }

    @PutMapping("/products/{id}")
    public Product updateProduct(@PathVariable long id, @RequestBody ProductInput request) {
        return catalog.saveProduct(id, request);
    }

    record WarehouseOption(Warehouse code, String label, String entityCode) {}

    @GetMapping("/warehouses")
    public List<WarehouseOption> warehouses(@RequestParam(required = false) String entityCode) {
        return Arrays.stream(Warehouse.values())
                .filter(warehouse -> entityCode == null || warehouse.accepts(entityCode))
                .map(warehouse -> new WarehouseOption(warehouse, warehouse.label, warehouse.ownerCode()))
                .toList();
    }

    @GetMapping("/stock")
    public List<Stock> stock(@RequestParam Warehouse warehouse) {
        return inventory.stock(warehouse);
    }

    @GetMapping("/stock/movements")
    public List<StockMovement> movements(@RequestParam Warehouse warehouse, @RequestParam long productId,
                                         @RequestParam(required = false) Long beforeId) {
        if (productId < 1 || (beforeId != null && beforeId < 1)) {
            throw InventoryException.invalid("请选择有效的商品和单据编号");
        }
        return inventory.movements(warehouse, productId, beforeId);
    }

    @GetMapping("/stock-orders")
    public List<Order> orders(@RequestParam OrderKind kind, @RequestParam(required = false) Long beforeId) {
        return inventory.orders(kind, beforeId);
    }

    @GetMapping("/stock-orders/{id}")
    public OrderDetail order(@PathVariable long id) {
        return inventory.detail(id);
    }

    @PostMapping("/stock-orders")
    @ResponseStatus(HttpStatus.CREATED)
    public OrderDetail createOrder(@RequestBody OrderInput request) {
        return inventory.create(request);
    }

    @PostMapping("/stock-orders/{id}/void")
    public OrderDetail voidOrder(@PathVariable long id) {
        return inventory.voidOrder(id);
    }
}
