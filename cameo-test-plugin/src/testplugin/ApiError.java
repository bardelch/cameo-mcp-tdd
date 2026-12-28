package testplugin;

import java.util.LinkedHashMap;
import java.util.Map;

/** A refusal with its contract code (G-001, G-002). */
final class ApiError extends RuntimeException {
    private static final long serialVersionUID = 1L;
    final int status;
    final String code;
    final transient Map<String, Object> details = new LinkedHashMap<>();

    ApiError(int status, String code, Object... details) {
        super(code);
        this.status = status;
        this.code = code;
        for (int i = 0; i < details.length; i += 2) {
            this.details.put((String) details[i], details[i + 1]);
        }
    }

    static ApiError invalid(String reason) {
        return new ApiError(400, "INVALID_REQUEST", "reason", reason);
    }

    static ApiError invalid(String reason, String field) {
        return new ApiError(400, "INVALID_REQUEST", "field", field, "reason", reason);
    }
}
