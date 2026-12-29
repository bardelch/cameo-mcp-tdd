package cameomcp;

import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The route catalogue of api_version 1 (CL-HSK-002 5.2.1) and what each route does. */
final class Api {
    static final String PLUGIN_VERSION = "0.1.0";
    static final int VERSION = 1;

    static final List<String> ELEMENT_TYPES = List.of(
            "Package", "Profile", "Stereotype", "Class", "Block", "Property", "FlowProperty", "Port", "Interface",
            "Activity", "UseCase", "Actor", "StateMachine", "Region", "State", "Pseudostate", "InitialState",
            "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "DataType", "Signal", "Enumeration",
            "Component", "Comment", "Constraint", "CallBehaviorAction", "OpaqueAction", "ActivityPartition",
            "InitialNode", "ActivityFinalNode", "FlowFinalNode", "DecisionNode", "MergeNode", "ForkNode",
            "JoinNode", "InputPin", "OutputPin", "Operation");

    static final Set<String> SYSML_TYPES = Set.of(
            "Block", "Requirement", "ConstraintBlock", "InterfaceBlock", "ValueType", "FlowProperty");

    private interface Handler {
        Map<String, Object> handle(String id, byte[] body);
    }

    private record Route(String method, String path, Handler handler) {
    }

    /** A literal route is listed before a template that would also match it, so that it wins. */
    private final List<Route> routes = new ArrayList<>();
    private final Reads reads = new Reads();
    private final EdtWriter writer = new EdtWriter();

    Api(int port) {
        add("GET", "/api/v1/status", (id, body) -> reads.status(port));
        add("GET", "/api/v1/capabilities", (id, body) -> capabilities());
        add("GET", "/api/v1/project", (id, body) -> reads.project());
        add("POST", "/api/v1/elements", (id, body) -> {
            Requests.Create request = Requests.create(body);
            return writer.run(() -> Writes.create(request));
        });
        add("POST", "/api/v1/elements/query", (id, body) -> reads.query(Requests.query(body)));
        add("GET", "/api/v1/elements/{id}", (id, body) -> reads.element(id));
        add("POST", "/api/v1/elements/{id}/delete", (id, body) -> {
            Requests.Delete request = Requests.delete(body);
            return request.allowWrite()
                    ? writer.run(() -> Writes.delete(id, request.projectId()))
                    : reads.preview(id, request.projectId());
        });
    }

    private void add(String method, String path, Handler handler) {
        routes.add(new Route(method, path, handler));
    }

    void stop() {
        writer.stop();
    }

    private Map<String, Object> capabilities() {
        List<Object> list = new ArrayList<>();
        for (Route route : routes) {
            list.add(Json.object("method", route.method(), "path", route.path()));
        }
        return Json.object("plugin_version", PLUGIN_VERSION, "api_version", VERSION,
                "min_client_api_version", 1, "routes", list, "element_types", ELEMENT_TYPES);
    }

    /**
     * Routes and runs one request: routing first, then the content type, then the clause (G-011, G-013).
     *
     * @param rawPath the path as sent, still percent-encoded and without a query
     */
    Map<String, Object> call(String method, String rawPath, String contentType, byte[] body) throws IOException {
        String[] parts = rawPath.split("/", -1);
        for (int i = 0; i < parts.length; i++) {
            // URLDecoder reads "+" as a space, which in a path it is not.
            parts[i] = URLDecoder.decode(parts[i].replace("+", "%2B"), StandardCharsets.UTF_8);
        }
        // The first template that matches owns the path, whatever the method.
        for (Route route : routes) {
            String[] template = route.path().split("/", -1);
            if (template.length != parts.length) {
                continue;
            }
            String id = null;
            boolean matches = true;
            for (int i = 0; i < template.length && matches; i++) {
                if (template[i].equals("{id}")) {
                    id = parts[i];
                    matches = !id.isEmpty();
                } else {
                    matches = template[i].equals(parts[i]);
                }
            }
            if (!matches) {
                continue;
            }
            if (!route.method().equals(method)) {
                throw ApiError.methodNotAllowed();
            }
            if (body.length > 0 && !isJson(contentType)) {
                throw ApiError.invalid("content_type");
            }
            return route.handler().handle(id, body);
        }
        throw ApiError.routeNotFound();
    }

    private static boolean isJson(String contentType) {
        return contentType != null && contentType.split(";", 2)[0].trim().equalsIgnoreCase("application/json");
    }
}
