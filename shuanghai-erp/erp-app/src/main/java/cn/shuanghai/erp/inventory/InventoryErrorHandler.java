package cn.shuanghai.erp.inventory;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class InventoryErrorHandler {
    record ErrorMessage(String message) {}

    @ExceptionHandler(InventoryException.class)
    public ResponseEntity<ErrorMessage> inventoryError(InventoryException ex) {
        HttpStatus status = switch (ex.kind) {
            case INVALID -> HttpStatus.BAD_REQUEST;
            case NOT_FOUND -> HttpStatus.NOT_FOUND;
            case CONFLICT -> HttpStatus.CONFLICT;
        };
        return ResponseEntity.status(status).body(new ErrorMessage(ex.getMessage()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ErrorMessage> invalidBody(HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().body(new ErrorMessage("提交格式不正确，请检查输入"));
    }
}
