package cameomcp;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * What stays off until whoever starts Cameo switches it on (G-025), with a system property that is exactly "true".
 * Read once, when the plugin starts: no request, and nothing that runs in Cameo later, can switch anything on.
 */
final class Switches {
    static final String SAVE_PROJECT = "save_project";
    static final String RUNNABLE_TEXT = "runnable_text";
    static final String MODEL_SUITES = "model_suites";

    private final Map<String, Object> on = new LinkedHashMap<>();

    Switches() {
        for (String name : Api.VERSION >= 5 ? List.of(SAVE_PROJECT, RUNNABLE_TEXT, MODEL_SUITES)
                : List.of(SAVE_PROJECT, RUNNABLE_TEXT)) {
            on.put(name, "true".equals(System.getProperty("cameo.mcp.allow." + name)));
        }
    }

    Map<String, Object> asMap() {
        return new LinkedHashMap<>(on);
    }

    void require(String name) {
        if (!Boolean.TRUE.equals(on.get(name))) {
            throw ApiError.switchedOff(name);
        }
    }
}
