package cameomcp;

import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The route catalogue (CL-HSK-002, 5.2.1 and 5.4) and what each route does. */
final class Api {
    static final String PLUGIN_VERSION = "0.6.0-alpha.1";
    /**
     * 1 unless {@code -Dcameo.mcp.api} asks for more: 2 adds relationships and diagrams, 3 the editing of what exists,
     * 4 the editing of diagrams, and pictures of them, 5 traces, flows and Cameo's validation, 6 release 0.2: search, more
     * relationships and more properties, 7 release 0.3: the other structure diagrams and what lies inside a shape, 8 release 0.4:
     * behavior diagrams, 9 release 0.5: labels, many settings at once, and texts, 10 release 0.6: importing requirements,
     * 12 its second part: tables (11 added nothing to the plugin).
     * See LIVE-TEST.md for the versions that have run in a live Cameo.
     */
    static final int VERSION = List.of("2", "3", "4", "5", "6", "7", "8", "9", "10", "12").contains(System.getProperty("cameo.mcp.api", ""))
            ? Integer.parseInt(System.getProperty("cameo.mcp.api")) : 1;
    private final Switches switches = new Switches();
    private final Changes changes = new Changes();

    static final List<String> ELEMENT_TYPES = List.of(
            "Package", "Profile", "Stereotype", "Class", "Block", "Property", "FlowProperty", "Port", "Interface",
            "Activity", "UseCase", "Actor", "StateMachine", "Region", "State", "Pseudostate", "InitialState",
            "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "DataType", "Signal", "Enumeration",
            "Component", "Comment", "Constraint", "CallBehaviorAction", "OpaqueAction", "ActivityPartition",
            "InitialNode", "ActivityFinalNode", "FlowFinalNode", "DecisionNode", "MergeNode", "ForkNode",
            "JoinNode", "InputPin", "OutputPin", "Operation");

    static List<String> elementTypes() {
        List<String> types = new ArrayList<>(ELEMENT_TYPES);
        if (VERSION >= 8) {
            types.addAll(List.of("Interaction", "Lifeline"));             // CL-ELM-005
        }
        return types;
    }

    static final Set<String> SYSML_TYPES = Set.of(
            "Block", "Requirement", "ConstraintBlock", "InterfaceBlock", "ValueType", "FlowProperty");

    private interface Handler {
        Map<String, Object> handle(String id, byte[] body);
    }

    private record Route(String method, String path, Handler handler) {
    }

    /** A literal route is listed before a template that would also match it, so that it wins. */
    private final List<Route> routes = new ArrayList<>();
    private final EdtWriter writer = new EdtWriter();
    private final Reads reads = new Reads(writer);

    Api(int port) {
        add("GET", "/api/v1/status", (id, body) -> reads.status(port, VERSION));
        add("GET", "/api/v1/capabilities", (id, body) -> capabilities());
        add("GET", "/api/v1/project", (id, body) -> reads.project());
        add("POST", "/api/v1/elements", (id, body) -> {
            Requests.Create request = Requests.create(body, VERSION);
            return writer.run(() -> Writes.create(request));
        });
        add("POST", "/api/v1/elements/query", (id, body) -> reads.query(Requests.query(body)));
        if (VERSION >= 3) {
            add("POST", "/api/v1/elements/tree", (id, body) -> reads.tree(Edits.tree(body)));
        }
        add("GET", "/api/v1/elements/{id}", (id, body) -> reads.element(id));
        add("POST", "/api/v1/elements/{id}/delete", (id, body) -> {
            Requests.Delete request = Requests.delete(body);
            return request.allowWrite()
                    ? writer.run(() -> Writes.delete(id, request))
                    : reads.preview(id, request.projectId());
        });
        if (VERSION >= 2) {
            add("POST", "/api/v1/relationships", (id, body) -> {
                Requests.Relate request = Requests.relate(body, VERSION);
                return writer.run(() -> Writes.relate(request, VERSION, switches));
            });
            add("POST", "/api/v1/relationships/query", (id, body) -> reads.related(Requests.related(body), VERSION));
            add("POST", "/api/v1/diagrams", (id, body) -> {
                Requests.Draw request = Requests.draw(body);
                return writer.run(() -> Drawing.create(request));
            });
            add("POST", "/api/v1/diagrams/query", (id, body) -> reads.diagrams(Requests.drawn(body)));
            add("GET", "/api/v1/diagrams/{id}", (id, body) -> reads.diagram(id));
            add("POST", "/api/v1/diagrams/{id}/shapes", (id, body) -> {
                Requests.Shape request = Requests.shape(body, VERSION);
                return writer.run(() -> Drawing.addShape(id, request));
            });
            add("POST", "/api/v1/diagrams/{id}/paths", (id, body) -> {
                Requests.Path request = Requests.path(body, VERSION);
                return writer.run(() -> Drawing.addPath(id, request));
            });
        }
        if (VERSION >= 3) {
            addEditing();
        }
        if (VERSION >= 4) {
            addTidying();
        }
        if (VERSION >= 5) {
            add("POST", "/api/v1/validation/suites/query", (id, body) -> reads.suites(Validation.query(body)));
            add("POST", "/api/v1/validation/run", (id, body) -> {
                Validation.Run request = Validation.request(body);
                return writer.run(() -> Validation.run(request, switches));
            });
        }
        if (VERSION >= 6) {
            add("POST", "/api/v1/elements/search/query", (id, body) -> reads.search(Search.query(body)));
            add("GET", "/api/v1/elements/{id}/details", (id, body) -> reads.about(id, Details::describe));
            add("POST", "/api/v1/profiles/query", (id, body) -> reads.profiles(Catalogue.profiles(body)));
            add("POST", "/api/v1/stereotypes/query", (id, body) -> reads.kinds(Catalogue.stereotypes(body)));
        }
        if (VERSION >= 7) {
            add("POST", "/api/v1/diagrams/{id}/shapes/reparent", (id, body) -> {
                Tidy.Reparent request = Tidy.reparent(body);
                return writer.run(() -> Tidying.reparent(id, request));
            });
        }
        if (VERSION >= 8) {
            add("POST", "/api/v1/diagrams/{id}/swimlanes", (id, body) -> {
                Behaviors.Request request = Tidy.swimlanes(body);
                return writer.run(() -> Behaviors.addLanes(id, request));
            });
        }
        if (VERSION >= 9) {
            add("POST", "/api/v1/diagrams/{id}/labels/query", (id, body) -> reads.labels(id, Tidy.labels(body, false).items()));
            add("POST", "/api/v1/diagrams/{id}/labels/reset", (id, body) -> {
                Tidy.Items<String> request = Tidy.labels(body, true);
                return writer.run(() -> Repairs.reset(id, request));
            });
            add("POST", "/api/v1/diagrams/{id}/display/batch", (id, body) -> {
                Tidy.Items<Tidy.Setting> request = Tidy.batch(body);
                return writer.run(() -> Display.setAll(id, request));
            });
            add("POST", "/api/v1/texts/replace", (id, body) -> {
                Repairs.Texts request = Repairs.texts(body);
                return request.allowWrite() ? writer.run(() -> Repairs.replace(request)) : reads.texts(request);
            });
        }
        if (VERSION >= 10) {
            add("POST", "/api/v1/requirements/import", (id, body) -> {
                Imports.Request request = Imports.request(body);
                return request.allowWrite() ? writer.run(() -> Imports.run(request)) : reads.imports(request);
            });
        }
        if (VERSION >= 12) {
            addTables();
        }
    }

    private void addTables() {
        add("POST", "/api/v1/tables", (id, body) -> {
            Tables.Request request = Tables.request(body);
            return writer.run(() -> Tables.create(request, switches));
        });
        add("GET", "/api/v1/tables/{id}", (id, body) -> reads.table(id, switches));
        add("GET", "/api/v1/tables/{id}/rows", (id, body) -> writer.look(() -> Tables.rows(id, switches)));
        add("POST", "/api/v1/matrices", (id, body) -> {
            Matrices.Request request = Matrices.request(body);
            return writer.run(() -> Matrices.create(request, switches));
        });
        add("GET", "/api/v1/matrices/{id}", (id, body) -> writer.look(() -> Matrices.describe(Model.open(), id, switches)));
        add("GET", "/api/v1/matrices/{id}/cells", (id, body) -> writer.look(() -> Matrices.cells(id, switches)));
    }

    private void addTidying() {
        add("GET", "/api/v1/ui", (id, body) -> writer.look(Screen::state));
        add("POST", "/api/v1/diagrams/{id}/image", (id, body) -> {
            Tidy.Image request = Tidy.image(body);
            return Screen.reply(id, request, writer.run(() -> Screen.draw(id, request)));
        });
        add("POST", "/api/v1/diagrams/{id}/shapes/move", (id, body) -> {
            Tidy.Items<Tidy.Move> request = Tidy.moves(body);
            return writer.run(() -> Tidying.move(id, request));
        });
        add("POST", "/api/v1/diagrams/{id}/paths/route", (id, body) -> {
            Tidy.Items<Tidy.Route> request = Tidy.routes(body);
            return writer.run(() -> Tidying.route(id, request));
        });
        add("POST", "/api/v1/diagrams/{id}/remove", (id, body) -> {
            Tidy.Items<String> request = Tidy.removals(body);
            return writer.run(() -> Tidying.remove(id, request));
        });
        add("POST", "/api/v1/diagrams/{id}/layout", (id, body) -> {
            Tidy.Layout request = Tidy.layout(body);
            return request.allowWrite() ? writer.run(() -> Tidying.layout(id, request)) : reads.layout(id, request);
        });
        add("POST", "/api/v1/diagrams/{id}/display/query", (id, body) -> reads.display(id, Tidy.displayQuery(body)));
        add("POST", "/api/v1/diagrams/{id}/display", (id, body) -> {
            Tidy.Display request = Tidy.display(body);
            return writer.run(() -> Display.set(id, request));
        });
    }

    private void addEditing() {
        add("GET", "/api/v1/elements/{id}/specification",
                (id, body) -> reads.about(id, Specifications::describe));
        add("POST", "/api/v1/elements/{id}/specification", (id, body) -> {
            Edits.Specification request = Edits.specification(body);
            return writer.run(() -> Specifications.set(id, request, switches));
        });
        add("POST", "/api/v1/elements/{id}/stereotypes", (id, body) -> {
            Edits.Stereotype request = Edits.stereotype(body, VERSION);
            return writer.run(() -> Tags.apply(id, request));
        });
        add("POST", "/api/v1/elements/{id}/profiles", (id, body) -> {
            Edits.Profile request = Edits.profile(body, VERSION);
            return writer.run(() -> Tags.applyProfile(id, request));
        });
        add("GET", "/api/v1/transitions/{id}", (id, body) ->
                reads.about(id, (model, element) -> Machines.describe(Machines.transition(model, element))));
        add("POST", "/api/v1/transitions/{id}", (id, body) -> {
            Edits.Transition request = Edits.transition(body);
            return writer.run(() -> Machines.set(id, request, switches));
        });
        add("GET", "/api/v1/states/{id}/behaviors", (id, body) ->
                reads.about(id, (model, element) -> Machines.describe(Machines.state(model, element))));
        add("POST", "/api/v1/states/{id}/behaviors", (id, body) -> {
            Edits.Behaviors request = Edits.behaviors(body);
            return writer.run(() -> Machines.set(id, request, switches));
        });
        add("POST", "/api/v1/project/save", (id, body) -> {
            Edits.Save request = Edits.save(body);
            return request.allowWrite()
                    ? writer.run(() -> Saving.save(request, switches))
                    : Saving.preview(request, switches);
        });
    }

    private void add(String method, String path, Handler handler) {
        routes.add(new Route(method, path, handler));
    }

    void stop() {
        changes.stop();
        writer.stop();
    }

    private Map<String, Object> capabilities() {
        List<Object> list = new ArrayList<>();
        for (Route route : routes) {
            list.add(Json.object("method", route.method(), "path", route.path()));
        }
        Map<String, Object> capabilities = Json.object("plugin_version", PLUGIN_VERSION, "api_version", VERSION,
                "min_client_api_version", 1, "routes", list, "element_types", elementTypes());
        if (VERSION >= 2) {
            capabilities.put("relationship_types", Relations.types(VERSION));
            capabilities.put("diagram_types", DiagramTypes.all(VERSION));
        }
        if (VERSION >= 3) {
            capabilities.put("switches", switches.asMap());
        }
        return capabilities;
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
        // The first template that matches owns the path, whatever the method; it may be there once for each method.
        String owner = null;
        for (Route route : routes) {
            if (owner != null && !owner.equals(route.path())) {
                continue;
            }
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
            owner = route.path();
            if (!route.method().equals(method)) {
                continue;
            }
            if (body.length > 0 && !isJson(contentType)) {
                throw ApiError.invalid("content_type");
            }
            changes.require(method, route.path());
            Map<String, Object> reply = route.handler().handle(id, body);
            changes.done(method, route.path(), reply);
            return reply;
        }
        throw owner == null ? ApiError.routeNotFound() : ApiError.methodNotAllowed();
    }

    private static boolean isJson(String contentType) {
        return contentType != null && contentType.split(";", 2)[0].trim().equalsIgnoreCase("application/json");
    }
}
