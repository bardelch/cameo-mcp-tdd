package testplugin;

import java.util.Arrays;
import java.util.List;

/** Deliberate mistakes, switched on with -Dtestplugin.faults=a,b. Each breaks one rule that layer J must catch. */
final class Faults {
    private static final List<String> ON = Arrays.asList(System.getProperty("testplugin.faults", "").split(","));

    private Faults() {
    }

    static boolean on(String fault) {
        return ON.contains(fault);
    }
}
