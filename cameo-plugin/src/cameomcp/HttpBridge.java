package cameomcp;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

/** The HTTP server on 127.0.0.1 (A-003) and the reply envelope (G-001). */
final class HttpBridge {
    private static final Pattern OWN_HOST =
            Pattern.compile("(127\\.0\\.0\\.1|localhost)(:[0-9]{1,5})?", Pattern.CASE_INSENSITIVE);

    private static final int MAX_BODY = 1_048_576;

    private final HttpServer server;
    private final Connections connections;
    private final Api api;
    private final Token token;

    private HttpBridge(HttpServer server, Connections connections, Api api, Token token) {
        this.server = server;
        this.connections = connections;
        this.api = api;
        this.token = token;
    }

    static HttpBridge start(int port, Token token) throws IOException {
        InetAddress loopback = InetAddress.getByAddress(new byte[] {127, 0, 0, 1});
        HttpServer server = HttpServer.create(new InetSocketAddress(loopback, port), 0);
        Connections connections = new Connections();
        HttpBridge bridge = new HttpBridge(server, connections, new Api(port), token);
        server.createContext("/", bridge::serve);
        server.setExecutor(connections);
        server.start();
        return bridge;
    }

    void stop() {
        api.stop();
        server.stop(0);
        connections.stop();
    }

    private static String rawPath(HttpExchange exchange) {
        // getRawPath would take the first segment of "//a/b" for a host name.
        String target = exchange.getRequestURI().toString();
        if (!target.startsWith("/")) {
            return exchange.getRequestURI().getRawPath();
        }
        int query = target.indexOf('?');
        return query < 0 ? target : target.substring(0, query);
    }

    /** G-020: a web page can point a host name of its own at this computer, but not hide that name. */
    static boolean isOwnHost(String host) {
        return host != null && OWN_HOST.matcher(host).matches();
    }

    /** G-021. A chunked request declares no size, so what arrives is counted too. */
    private static byte[] body(HttpExchange exchange) throws IOException {
        String declared = exchange.getRequestHeaders().getFirst("Content-Length");
        if (declared != null && Long.parseLong(declared.trim()) > MAX_BODY) {
            throw ApiError.invalid("too_large");
        }
        byte[] body = exchange.getRequestBody().readNBytes(MAX_BODY + 1);
        if (body.length > MAX_BODY) {
            throw ApiError.invalid("too_large");
        }
        return body;
    }

    /** G-021: a client that is still sending would otherwise lose the reply when the connection closes. */
    private static void discardRest(HttpExchange exchange) throws IOException {
        byte[] rest = new byte[65_536];
        int left = 2 * MAX_BODY;
        for (int n = 0; n >= 0 && left > 0; left -= n) {
            n = exchange.getRequestBody().read(rest);
        }
    }

    private void serve(HttpExchange exchange) {
        boolean entered = connections.enter();
        try (exchange) {
            int status = 200;
            Object reply;
            try {
                if (!entered) {
                    throw ApiError.busy();
                }
                if (!isOwnHost(exchange.getRequestHeaders().getFirst("Host"))) {
                    throw ApiError.invalid("host");
                }
                if (!token.is(exchange.getRequestHeaders().getFirst(Token.HEADER))) {
                    throw ApiError.unauthorized();
                }
                byte[] body;
                try {
                    body = body(exchange);
                    connections.received();
                } catch (IOException e) {
                    Log.dropped();      // the client's doing, not a failure; nobody is left to get a reply
                    return;
                }
                reply = Json.object("ok", true, "data", api.call(exchange.getRequestMethod(), rawPath(exchange),
                        exchange.getRequestHeaders().getFirst("Content-Type"), body));
            } catch (Throwable failure) {
                ApiError error;
                if (failure instanceof ApiError refusal) {
                    error = refusal;
                } else {
                    Log.say("request failed: " + exchange.getRequestMethod() + " " + exchange.getRequestURI(),
                            failure);
                    error = ApiError.internal();
                }
                status = error.status;
                reply = Json.object("ok", false, "error",
                        Json.object("code", error.code, "message", error.getMessage(), "details", error.details));
            }
            byte[] bytes = Json.write(reply).getBytes(StandardCharsets.UTF_8);
            connections.replying();
            exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
            if (exchange.getRequestMethod().equals("HEAD")) {
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            exchange.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
                out.flush();
                if (entered) {
                    entered = false;
                    connections.leave();
                }
                discardRest(exchange);
            }
        } catch (IOException e) {
            Log.say("could not reply: " + e.getMessage());
        } finally {
            if (entered) {
                connections.leave();
            }
        }
    }
}
