package cameomcp;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * What stays off until whoever starts Cameo switches it on (G-025), with a system property that is exactly "true".
 * Read once, when the plugin starts: no request, and nothing that runs in Cameo later, can switch anything on.
 */
final class Switches {
    static final String SAVE_PROJECT = "save_project";
    static final String RUNNABLE_TEXT = "runnable_text";
    static final String MODEL_SUITES = "model_suites";
    static final String TABLE_SCRIPTS = "table_scripts";
    static final String MATRIX_EXPRESSIONS = "matrix_expressions";

    /** What each switch allows, for the person at Cameo. Fixed words only: nothing from a request may appear in Cameo's window. */
    private static final Map<String, String> REFUSED = Map.of(
            SAVE_PROJECT, "to save the project. A save cannot be undone",
            RUNNABLE_TEXT, "to write text that Cameo could run as a script",
            MODEL_SUITES, "to run a validation suite that did not come with Cameo. Its rules can hold scripts",
            TABLE_SCRIPTS, "to read a table whose queries, filters or columns could run scripts stored in the model",
            MATRIX_EXPRESSIONS, "to read a matrix that uses more than Cameo's direct Satisfy criterion");

    private final Map<String, Object> on = new LinkedHashMap<>();
    private final Set<String> told = ConcurrentHashMap.newKeySet();

    Switches() {
        for (String name : Api.VERSION >= 12 ? List.of(SAVE_PROJECT, RUNNABLE_TEXT, MODEL_SUITES, TABLE_SCRIPTS, MATRIX_EXPRESSIONS)
                : Api.VERSION >= 5 ? List.of(SAVE_PROJECT, RUNNABLE_TEXT, MODEL_SUITES)
                : List.of(SAVE_PROJECT, RUNNABLE_TEXT)) {
            on.put(name, "true".equals(System.getProperty("cameo.mcp.allow." + name)));
        }
    }

    Map<String, Object> asMap() {
        return new LinkedHashMap<>(on);
    }

    void require(String name) {
        if (!isOn(name)) {
            tell(name);
            throw ApiError.switchedOff(name);
        }
    }

    boolean isOn(String name) {
        return Boolean.TRUE.equals(on.get(name));
    }

    /** Tells the person at Cameo what was refused because this is off; once, so that no client can fill the window. */
    void tell(String name) {
        if (told.add(name)) {
            Log.tell("refused " + REFUSED.get(name) + ". This is off for safety. To allow it, start Cameo with -Dcameo.mcp.allow."
                    + name + "=true, and only for models you trust. This is said once until the plugin is loaded again");
        }
    }
}
