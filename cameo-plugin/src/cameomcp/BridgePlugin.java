package cameomcp;

import com.nomagic.magicdraw.plugins.Plugin;

/** The plugin as Cameo sees it (contract A-006). */
public class BridgePlugin extends Plugin {

    private static final int DEFAULT_PORT = 18740;
    private HttpBridge bridge;

    public BridgePlugin() {
    }

    /** Never throws: a bridge that cannot start must not disturb Cameo. */
    @Override
    public void init() {
        try {
            String text = System.getProperty("cameo.mcp.port");
            int port = DEFAULT_PORT;
            if (text != null) {
                port = text.matches("[0-9]{1,5}") ? Integer.parseInt(text) : 0;
                if (port < 1 || port > 65535) {
                    Log.say("cameo.mcp.port is not a whole number from 1 to 65535: \"" + text + "\". Nothing is served.");
                    return;
                }
            }
            Token token = Token.get();
            bridge = HttpBridge.start(port, token);
            Log.say("listening on 127.0.0.1:" + port);
            Log.window("listening on 127.0.0.1:" + port + ", token=" + token.shown());
        } catch (Throwable failure) {
            Log.say("could not start. Nothing is served.", failure);
        }
    }

    @Override
    public boolean close() {
        try {
            if (bridge != null) {
                bridge.stop();
                bridge = null;
            }
        } catch (Throwable failure) {
            Log.say("could not stop cleanly.", failure);
        }
        return true;
    }

    @Override
    public boolean isSupported() {
        return true;
    }
}
