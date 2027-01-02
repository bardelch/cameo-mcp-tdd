package testplugin;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.plugins.Plugin;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.swing.SwingUtilities;

/** The authors' Phase 1 plugin: HTTP, routes and status. It exists to test the layer-J suite, not to be shipped. */
public final class TestPlugin extends Plugin {
    static final String[][] ROUTES = {
        {"GET", "/api/v1/status"}, {"GET", "/api/v1/capabilities"}, {"GET", "/api/v1/project"}, {"POST", "/api/v1/elements"},
        {"POST", "/api/v1/elements/query"}, {"GET", "/api/v1/elements/{id}"}, {"POST", "/api/v1/elements/{id}/delete"},
    };
    private static final Pattern JAR = Pattern.compile("core-(\\d+(?:\\.\\d+)*)-(\\d+)-[0-9a-f]+\\.jar");
    /** 2 adds the relationships and diagrams of api_version 2. */
    static final int API = Integer.getInteger("testplugin.api", 1);
    private static final String[][] ROUTES_2 = {{"POST", "/api/v1/relationships"}, {"POST", "/api/v1/relationships/query"},
        {"POST", "/api/v1/diagrams"}, {"POST", "/api/v1/diagrams/query"}, {"GET", "/api/v1/diagrams/{id}"},
        {"POST", "/api/v1/diagrams/{id}/shapes"}, {"POST", "/api/v1/diagrams/{id}/paths"}};
    private static final String[][] ROUTES_3 = {{"GET", "/api/v1/elements/{id}/specification"}, {"POST", "/api/v1/elements/{id}/specification"},
        {"POST", "/api/v1/elements/{id}/stereotypes"}, {"POST", "/api/v1/elements/{id}/profiles"}, {"GET", "/api/v1/transitions/{id}"},
        {"POST", "/api/v1/transitions/{id}"}, {"GET", "/api/v1/states/{id}/behaviors"}, {"POST", "/api/v1/states/{id}/behaviors"},
        {"POST", "/api/v1/elements/tree"}, {"POST", "/api/v1/project/save"}};
    private static final String[][] ROUTES_4 = {{"GET", "/api/v1/ui"}, {"POST", "/api/v1/diagrams/{id}/image"},
        {"POST", "/api/v1/diagrams/{id}/shapes/move"}, {"POST", "/api/v1/diagrams/{id}/paths/route"}, {"POST", "/api/v1/diagrams/{id}/remove"},
        {"POST", "/api/v1/diagrams/{id}/layout"}, {"POST", "/api/v1/diagrams/{id}/display"}, {"POST", "/api/v1/diagrams/{id}/display/query"}};
    private static final String[][] ROUTES_5 = {{"POST", "/api/v1/validation/suites/query"}, {"POST", "/api/v1/validation/run"}};
    private static final String[][] ROUTES_7 = {{"POST", "/api/v1/diagrams/{id}/shapes/reparent"}};
    private static final String[][] ROUTES_8 = {{"POST", "/api/v1/diagrams/{id}/swimlanes"}};
    private static final String[][] ROUTES_6 = {{"POST", "/api/v1/elements/search/query"}, {"GET", "/api/v1/elements/{id}/details"},
        {"POST", "/api/v1/profiles/query"}, {"POST", "/api/v1/stereotypes/query"}};
    private final Elements elements = new Elements();
    private Relationships relationships;
    private final Diagrams diagrams = new Diagrams();
    private final Tidying tidying = new Tidying(diagrams);
    private Editing editing;
    private HttpServer server;
    private String token;
    private ExecutorService threads;
    private final java.util.concurrent.ScheduledExecutorService clock = Executors.newSingleThreadScheduledExecutor();
    private final ThreadLocal<java.util.concurrent.Future<?>> late = new ThreadLocal<>();
    private final java.util.concurrent.Semaphore places = new java.util.concurrent.Semaphore(16);
    private int port;

    @Override
    public boolean isSupported() {
        return true;
    }

    @Override
    public void init() {
        editing = new Editing();
        relationships = new Relationships(editing);
        try {
            String wanted = System.getProperty("cameo.mcp.port", "18740");
            if (Faults.on("bad_port_means_default")) {
                port = Integer.getInteger("cameo.mcp.port", 18740);
            } else {
                port = Integer.parseInt(wanted);
                if (port < 1 || port > 65535) {
                    throw new IllegalArgumentException("not a port: " + wanted);
                }
            }
            token = token();
            server = HttpServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port), 0);
        } catch (java.io.IOException | RuntimeException e) {
            if (Faults.on("init_throws")) {
                throw new IllegalStateException(e);
            }
            System.err.println("The bridge is not running: " + e);
            return;
        }
        threads = Executors.newCachedThreadPool();
        server.setExecutor(task -> threads.execute(() -> {
            late.set(dropLater(10));
            try {
                task.run();
            } finally {
                late.get().cancel(false);
            }
        }));
        server.createContext("/", this::handle);
        server.start();
        com.nomagic.magicdraw.core.Application.getInstance().getGUILog().log("The bridge listens on 127.0.0.1:" + port + ", token=" + token);
        if (Faults.on("token_in_the_log")) {
            System.err.println("The token is " + token);
        }
    }

    /** G-029: kept for the whole JVM, else given, else made up. */
    private static String token() {
        Object kept = Faults.on("token_not_kept") ? null : javax.swing.UIManager.get("testplugin.token");
        String text = kept != null ? kept.toString() : System.getProperty("cameo.mcp.token");
        if (text == null || Faults.on("bad_token_is_replaced") && text.length() < 16) {
            text = Faults.on("token_can_be_guessed") ? "0".repeat(36) : java.util.UUID.randomUUID().toString();
        }
        if (!text.matches("[A-Za-z0-9._-]{16,200}")) {
            throw new IllegalArgumentException("cameo.mcp.token has a wrong form");
        }
        javax.swing.UIManager.put("testplugin.token", text);
        return text;
    }

    @Override
    public boolean close() {
        if (server != null && !Faults.on("close_keeps_serving")) {
            server.stop(0);
            threads.shutdownNow();
            clock.shutdownNow();
        }
        return true;
    }

    /** G-024: interrupting a thread that reads from a connection, or writes to it, closes that connection. */
    private java.util.concurrent.Future<?> dropLater(int seconds) {
        return clock.schedule(Thread.currentThread()::interrupt, seconds, java.util.concurrent.TimeUnit.SECONDS);
    }

    /** G-021. A chunked request declares no size, so what arrives is counted too. */
    private static byte[] body(HttpExchange exchange) throws java.io.IOException {
        String declared = exchange.getRequestHeaders().getFirst("Content-Length");
        if (declared != null && Long.parseLong(declared.trim()) > 1_048_576) {
            throw ApiError.invalid("too_large");
        }
        byte[] body = exchange.getRequestBody().readNBytes(1_048_576 + 1);
        if (body.length > 1_048_576) {
            throw ApiError.invalid("too_large");
        }
        return body;
    }

    /** G-021: a client that is still sending would otherwise lose the reply when the connection closes. */
    private static void discardRest(HttpExchange exchange) throws java.io.IOException {
        byte[] rest = new byte[65_536];
        int left = 2 * 1_048_576;
        for (int n = 0; n >= 0 && left > 0; left -= n) {
            n = exchange.getRequestBody().read(rest);
        }
    }

    private void handle(HttpExchange exchange) throws java.io.IOException {
        boolean entered = places.tryAcquire();
        try {
            handle(exchange, entered);
        } finally {
            if (entered) {
                places.release();
            }
        }
    }

    private void handle(HttpExchange exchange, boolean entered) throws java.io.IOException {
        Map<String, Object> reply = new LinkedHashMap<>();
        int status = 200;
        try {
            if (!entered) {
                throw new ApiError(503, "BUSY");                                          // G-024
            }
            String host = exchange.getRequestHeaders().getFirst("Host");
            if (host == null || !host.toLowerCase(java.util.Locale.ROOT).matches("(127\\.0\\.0\\.1|localhost)(:[0-9]{1,5})?")) {
                throw ApiError.invalid("host");                                           // G-020
            }
            String given = exchange.getRequestHeaders().getFirst("X-Cameo-Bridge-Token");
            if (given == null || !java.security.MessageDigest.isEqual(given.getBytes(StandardCharsets.UTF_8), token.getBytes(StandardCharsets.UTF_8))) {
                throw new ApiError(401, "UNAUTHORIZED");                                  // G-029
            }
            byte[] body = body(exchange);
            late.get().cancel(false);
            if (Faults.on("waiting_writes_are_free")) {
                places.release();
            }
            Object data = route(exchange, body);
            reply.put("ok", true);
            reply.put("data", data);
        } catch (Throwable t) {
            ApiError error = t instanceof ApiError ? (ApiError) t : new ApiError(500, "INTERNAL_ERROR");
            if (t != error) {
                t.printStackTrace();
            }
            status = error.status;
            Map<String, Object> inner = new LinkedHashMap<>();
            inner.put("code", error.code);
            inner.put("message", error.code);
            inner.put("details", error.details);
            reply.put("ok", false);
            reply.put("error", inner);
        }
        if (entered && Faults.on("waiting_writes_are_free")) {
            places.acquireUninterruptibly();
        }
        late.get().cancel(false);
        late.set(dropLater(30));
        byte[] bytes = Json.write(reply).getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        exchange.getResponseBody().write(bytes);
        exchange.getResponseBody().flush();
        discardRest(exchange);
        exchange.close();
    }

    /** G-011: the raw path is split first and decoded afterwards; a literal route wins over one with an ID. */
    private Object route(HttpExchange exchange, byte[] body) throws Exception {
        String[] segments = exchange.getRequestURI().getRawPath().split("/", -1);
        for (int i = 0; i < segments.length; i++) {
            segments[i] = URLDecoder.decode(segments[i].replace("+", "%2B"), StandardCharsets.UTF_8);
        }
        String template = null;
        boolean wrongMethod = false;
        for (String[] route : routes()) {
            String[] parts = route[1].split("/");
            boolean same = parts.length == segments.length;
            for (int i = 0; same && i < parts.length; i++) {
                same = parts[i].equals("{id}") ? !segments[i].isEmpty() : parts[i].equals(segments[i]);
            }
            if (same) {
                if (template != null && !template.equals(route[1])) {
                    continue;                                             // the literal route came first
                }
                template = route[1];
                wrongMethod = !route[0].equals(exchange.getRequestMethod());
                if (!wrongMethod) {
                    break;
                }
            }
        }
        if (wrongMethod) {
            throw new ApiError(405, "METHOD_NOT_ALLOWED");
        }
        if (template == null) {
            throw new ApiError(404, "ROUTE_NOT_FOUND");
        }
        String type = exchange.getRequestHeaders().getFirst("Content-Type");
        if (body.length > 0 && !(type == null ? "" : type).split(";")[0].trim().equalsIgnoreCase("application/json")) {
            throw ApiError.invalid("content_type");
        }
        boolean get = exchange.getRequestMethod().equals("GET");
        String readOnly = System.getProperty("cameo.mcp.read_only");
        if (!get && (Faults.on("read_only_needs_true") ? "true".equals(readOnly) : readOnly != null && !readOnly.equals("false"))
                && !template.matches(".*/(query|tree|image|run)") && !(Faults.on("read_only_allows_previews") && template.endsWith("/delete"))) {
            throw new ApiError(403, "READ_ONLY_MODE");                                    // G-030
        }
        switch (template) {
            case "/api/v1/diagrams/{id}/labels/query":
                return read(() -> Mending.query(segments[4], body));
            case "/api/v1/diagrams/{id}/labels/reset":
                return Mending.reset(segments[4], body);
            case "/api/v1/diagrams/{id}/display/batch":
                return Mending.batch(segments[4], body);
            case "/api/v1/requirements/import":
                return Importing.run(body);
            case "/api/v1/tables":
                return Tabling.create(body);
            case "/api/v1/tables/{id}":
                return read(() -> Tabling.describe(Elements.openProject(), segments[4]));
            case "/api/v1/tables/{id}/rows":
                return Tabling.rows(segments[4]);
            case "/api/v1/matrices":
                return Crossing.create(body);
            case "/api/v1/matrices/{id}":
                return Crossing.look(segments[4]);
            case "/api/v1/matrices/{id}/cells":
                return Crossing.cells(segments[4]);
            case "/api/v1/texts/replace":
                return Mending.replace(body);
            case "/api/v1/ui":
                return tidying.screen();
            case "/api/v1/diagrams/{id}/image":
                return tidying.image(segments[4], body);
            case "/api/v1/diagrams/{id}/shapes/move":
                return tidying.move(segments[4], body);
            case "/api/v1/diagrams/{id}/swimlanes":
                return Acting.addLanes(diagrams, segments[4], body);
            case "/api/v1/diagrams/{id}/shapes/reparent":
                return tidying.reparent(segments[4], body);
            case "/api/v1/diagrams/{id}/paths/route":
                return tidying.route(segments[4], body);
            case "/api/v1/diagrams/{id}/remove":
                return tidying.remove(segments[4], body);
            case "/api/v1/diagrams/{id}/layout":
                return tidying.layout(segments[4], body);
            case "/api/v1/diagrams/{id}/display":
                return tidying.setDisplay(segments[4], body);
            case "/api/v1/diagrams/{id}/display/query":
                return read(() -> tidying.display(segments[4], body));
            case "/api/v1/elements/{id}/specification":
                return get ? read(() -> editing.specification(segments[4])) : editing.setSpecification(segments[4], body);
            case "/api/v1/elements/{id}/stereotypes":
                return editing.applyStereotype(segments[4], body);
            case "/api/v1/elements/{id}/profiles":
                return editing.applyProfile(segments[4], body);
            case "/api/v1/transitions/{id}":
                return get ? read(() -> editing.transition(segments[4])) : editing.setTransition(segments[4], body);
            case "/api/v1/states/{id}/behaviors":
                return get ? read(() -> editing.behaviors(segments[4])) : editing.setBehaviors(segments[4], body);
            case "/api/v1/elements/tree":
                return read(() -> elements.tree(body));
            case "/api/v1/elements/search/query":
                return read(() -> Finding.search(body));
            case "/api/v1/elements/{id}/details":
                return read(() -> Finding.details(segments[4]));
            case "/api/v1/profiles/query":
                return read(() -> Finding.profiles(body));
            case "/api/v1/stereotypes/query":
                return read(() -> Finding.stereotypes(body));
            case "/api/v1/project/save":
                return editing.save(body);
            case "/api/v1/status":
                return status();
            case "/api/v1/capabilities":
                return capabilities();
            case "/api/v1/project":
                return read(elements::project);
            case "/api/v1/elements":
                return elements.create(body);
            case "/api/v1/relationships":
                return relationships.create(body);
            case "/api/v1/relationships/query":
                return read(() -> relationships.query(body));
            case "/api/v1/diagrams":
                return diagrams.create(body);
            case "/api/v1/diagrams/query":
                return read(() -> diagrams.query(body));
            case "/api/v1/diagrams/{id}":
                return read(() -> diagrams.get(segments[4]));
            case "/api/v1/diagrams/{id}/shapes":
                return diagrams.addShape(segments[4], body);
            case "/api/v1/diagrams/{id}/paths":
                return diagrams.addPath(segments[4], body);
            case "/api/v1/validation/suites/query":
                return new Checking(editing).suites(body);
            case "/api/v1/validation/run":
                return new Checking(editing).run(body);
            case "/api/v1/elements/query":
                return read(() -> elements.query(body));
            case "/api/v1/elements/{id}":
                return read(() -> elements.get(segments[4]));
            default:
                return elements.delete(segments[4], body);
        }
    }

    private static List<String[]> routes() {
        List<String[]> routes = new java.util.ArrayList<>(Arrays.asList(ROUTES));
        if (API >= 2) {
            routes.addAll(Arrays.asList(ROUTES_2));
        }
        if (API >= 3) {
            routes.addAll(0, Arrays.asList(ROUTES_3));                    // literal ones before /elements/{id}
        }
        if (API >= 4) {
            routes.addAll(Arrays.asList(ROUTES_4));
        }
        if (API >= 5) {
            routes.addAll(Arrays.asList(ROUTES_5));
        }
        if (API >= 6) {
            routes.addAll(0, Arrays.asList(ROUTES_6));
        }
        if (API >= 7) {
            routes.addAll(Arrays.asList(ROUTES_7));
        }
        if (API >= 8) {
            routes.addAll(Arrays.asList(ROUTES_8));
        }
        if (API >= 9) {
            routes.addAll(Arrays.asList(Mending.ROUTES));
        }
        if (API >= 10) {
            routes.addAll(Arrays.asList(Importing.ROUTES));
        }
        if (API >= 12) {
            routes.addAll(Arrays.asList(Tabling.ROUTES));
            routes.addAll(Arrays.asList(Crossing.ROUTES));
        }
        return routes;
    }

    private static Object read(java.util.concurrent.Callable<Object> work) throws Exception {
        if (!Faults.on("reads_on_edt")) {
            return work.call();
        }
        java.util.concurrent.FutureTask<Object> task = new java.util.concurrent.FutureTask<>(work);
        SwingUtilities.invokeLater(task);
        try {
            return task.get();
        } catch (java.util.concurrent.ExecutionException e) {
            throw e.getCause() instanceof Exception ? (Exception) e.getCause() : e;
        }
    }

    private Map<String, Object> status() throws Exception {
        if (Faults.on("status_on_edt")) {
            SwingUtilities.invokeAndWait(() -> { });
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("plugin_version", "test-0.1.0");
        data.put("api_version", API);
        data.put("cameo_version", cameoVersion());
        data.put("project_open", Application.getInstance().getProject() != null);
        data.put("port", port);
        return data;
    }

    /** CL-HSK-001 B6: from the name of the jar that holds Application, or null. */
    private static String cameoVersion() {
        try {
            String path = Paths.get(Application.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toString();
            Matcher m = JAR.matcher(Faults.on("version_from_path") ? path : Paths.get(path).getFileName().toString());
            boolean found = Faults.on("version_from_path") || Faults.on("version_from_part_of_name") ? m.find() : m.matches();
            return found ? m.group(1) + "-" + m.group(2) : null;
        } catch (Exception e) {
            if (Faults.on("version_error_escapes")) {
                throw new IllegalStateException(e);
            }
            return null;
        }
    }

    private Map<String, Object> capabilities() {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("plugin_version", "test-0.1.0");
        data.put("api_version", API);
        data.put("min_client_api_version", 1);
        List<Object> routes = new java.util.ArrayList<>();
        for (String[] route : routes()) {
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("method", route[0]);
            one.put("path", route[1]);
            routes.add(one);
        }
        data.put("routes", routes);
        data.put("element_types", Arrays.asList(Elements.TYPES));
        if (API >= 2) {
            data.put("relationship_types", Linking.allTypes());
            data.put("diagram_types", Structure.diagramTypes());
        }
        if (API >= 3) {
            data.put("switches", editing.switches());
        }
        return data;
    }
}
