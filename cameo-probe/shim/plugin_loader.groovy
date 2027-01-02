/*
 * plugin_loader.groovy: DEVELOPMENT ONLY. Loads the bridge plugin into a running Cameo without installing it.
 *
 * Build the plugin (cameo-plugin/build.py), run this macro, test, change something, build, run it again:
 * each run replaces the copy that this macro loaded before. plugin_loader_stop.groovy only stops it.
 * The final version belongs in Cameo's plugins folder; while it is installed there, this macro refuses to run.
 *
 * The plugin shows a token in the message window, and answers only requests that carry it. It stays the same until Cameo closes.
 * Give it only to the programs that shall use the bridge. The plugin listens on 127.0.0.1 only and stops itself after cfg.autoStopMinutes. Use a disposable project.
 */
import java.nio.file.Files
import java.nio.file.Path
import java.security.MessageDigest
import javax.swing.JFileChooser
import javax.swing.UIManager

// ---- configuration: edit here --------------------------------------------------------------
def cfg = [
    jar            : "",            // full path of cameo-mcp-bridge.jar; empty: the environment variable
                                    // CAMEO_DEV_PLUGIN_JAR, else a file dialog, remembered until Cameo closes
    sha256         : "",            // load only a jar with this SHA-256; empty: any, and its hash is shown
    api            : "",            // "1" to "10" or "12", the version to serve; empty: as Cameo was started, else 1
    readOnly       : false,         // true: the bridge reads the project but refuses every change
    newToken       : false,         // true: this run makes a new token, and the old one stops working. Set it back to false
    autoStopMinutes: 240
]
// --------------------------------------------------------------------------------------------
def CLASS_NAME = "cameomcp.BridgePlugin"
def KEY = "cameo.dev.plugin"        // a handle for the whole JVM, as in probe_shim.groovy
def JAR_KEY = "cameo.dev.plugin.jar"

def say = { Object text ->
    String line = "Cameo dev plugin: " + text
    println line
    try { com.nomagic.magicdraw.core.Application.getInstance().getGUILog().log(line) } catch (Throwable ignored) { }
    return line
}

// Keep in step with plugin_loader_stop.groovy.
def stopHolder = { Object holder ->
    if (holder instanceof Map) {
        try { holder.timer?.cancel() } catch (Throwable ignored) { }
        try { holder.plugin?.close() } catch (Throwable ignored) { }
        try { holder.loader?.close() } catch (Throwable ignored) { }
        try { if (holder.copy != null) { Files.deleteIfExists(holder.copy) } } catch (Throwable ignored) { }
    }
}

if (!(cfg.api in ["", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "12"])) {
    throw new IllegalArgumentException("cfg.api must be empty, \"1\" to \"10\" or \"12\"")
}

// ---- which jar -----------------------------------------------------------------------------
String chosen = cfg.jar ?: System.getenv("CAMEO_DEV_PLUGIN_JAR") ?: UIManager.get(JAR_KEY)
if (!chosen) {
    def dialog = new JFileChooser()
    dialog.setDialogTitle("Choose cameo-mcp-bridge.jar (in cameo-plugin/dist/cameo.mcp.bridge)")
    if (dialog.showOpenDialog(null) != JFileChooser.APPROVE_OPTION) { return say("nothing chosen, nothing loaded") }
    chosen = dialog.getSelectedFile().getAbsolutePath()
}
def source = new File(chosen)
if (!source.isAbsolute() || !source.isFile()) {
    UIManager.put(JAR_KEY, null)
    throw new FileNotFoundException("not the full path of a jar: " + chosen)
}

// ---- load it, while the copy from the last run still serves --------------------------------
// The jar is read once and a private copy is loaded: what was hashed is what runs, and the next build can replace the jar.
byte[] bytes = source.getBytes()
String hash = MessageDigest.getInstance("SHA-256").digest(bytes).encodeHex().toString()
if (cfg.sha256 && !hash.equalsIgnoreCase(cfg.sha256.trim())) {
    throw new SecurityException("the jar's SHA-256 is " + hash + ", not the one in cfg.sha256; nothing loaded")
}
Path copy = Files.createTempFile("cameo-dev-plugin-", ".jar")
copy.toFile().deleteOnExit()
Files.write(copy, bytes)
def base = Class.forName("com.nomagic.magicdraw.plugins.Plugin", false, com.nomagic.magicdraw.core.Application.class.getClassLoader())
// Cameo's tables and matrices are plugins of its own, which its core cannot see. This macro can, so it lends the bridge those two, and nothing else.
ClassLoader macros = this.class.getClassLoader()
ClassLoader seen = new ClassLoader(base.getClassLoader()) {
    protected Class findClass(String name) throws ClassNotFoundException {
        if (name.startsWith("com.nomagic.generictable.") || name.startsWith("com.nomagic.magicdraw.dependencymatrix.")) { return macros.loadClass(name) }
        throw new ClassNotFoundException(name)
    }
}
def loader = new URLClassLoader([copy.toUri().toURL()] as URL[], seen)
["com.nomagic.generictable.GenericTableManager", "com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager"].each { String name ->
    try { Class.forName(name, false, loader) } catch (Throwable t) { say("Cameo's " + name + " was not found, so tables or matrices will not work: " + t) }
}
def fresh = [loader: loader, copy: copy]
def plugin
try {
    Class type = Class.forName(CLASS_NAME, false, loader)
    if (!type.getClassLoader().is(loader)) { throw new IllegalStateException(CLASS_NAME + " is already part of Cameo") }
    if (!base.isAssignableFrom(type)) { throw new IllegalStateException(CLASS_NAME + " is no Cameo plugin") }
    plugin = type.getDeclaredConstructor().newInstance()
} catch (Throwable t) {
    stopHolder(fresh)
    throw new IllegalStateException("this jar cannot be loaded; what ran before still runs: " + t, t)
}

// ---- replace the last copy -----------------------------------------------------------------
stopHolder(UIManager.get(KEY))
UIManager.put(KEY, null)

int port = (System.getProperty("cameo.mcp.port") ?: "18740") as int
def loopback = InetAddress.getByName("127.0.0.1")
boolean free = false
for (int i = 0; i < 20 && !free; i++) {
    try { new ServerSocket(port, 1, loopback).close(); free = true } catch (IOException ignored) { Thread.sleep(100) }
}
if (!free) {
    stopHolder(fresh)
    throw new IllegalStateException("port " + port + " is taken: is the plugin installed in Cameo's plugins folder, or another Cameo running? Nothing loaded")
}

String before = System.getProperty("cameo.mcp.api")
String readOnlyBefore = System.getProperty("cameo.mcp.read_only")
if (cfg.newToken) { UIManager.put("cameo.mcp.bridge.token", UUID.randomUUID().toString()) }     // the plugin takes the one that is there
try {
    if (cfg.readOnly) { System.setProperty("cameo.mcp.read_only", "true") }                     // it can only be made stricter here
    if (cfg.api) { System.setProperty("cameo.mcp.api", cfg.api) }        // the plugin reads it once, in init()
    plugin.init()
} finally {
    if (cfg.readOnly) { readOnlyBefore == null ? System.clearProperty("cameo.mcp.read_only") : System.setProperty("cameo.mcp.read_only", readOnlyBefore) }
    if (cfg.api) { before == null ? System.clearProperty("cameo.mcp.api") : System.setProperty("cameo.mcp.api", before) }
}
fresh.plugin = plugin

// init() never throws, so ask the plugin itself.
String status
try {
    def ask = new URL("http://127.0.0.1:" + port + "/api/v1/status").openConnection(Proxy.NO_PROXY)
    ask.setConnectTimeout(3000)
    ask.setReadTimeout(5000)
    def token = UIManager.get("cameo.mcp.bridge.token")         // where the plugin keeps it; a build before 0.1.0-alpha.2 has none
    if (token) { ask.setRequestProperty("X-Cameo-Bridge-Token", token as String) }
    status = ask.getInputStream().getText("UTF-8")
} catch (Throwable t) {
    stopHolder(fresh)
    throw new IllegalStateException("the plugin was loaded but does not answer, so it was stopped again: " + t, t)
}

def timer = new Timer("cameo-dev-plugin-autostop", true)
fresh.timer = timer
timer.schedule({
    def current = UIManager.get(KEY)
    if (current instanceof Map && current.plugin.is(plugin)) {
        UIManager.put(KEY, null)
        stopHolder(fresh)
        say("stopped itself after " + cfg.autoStopMinutes + " minutes")
    }
} as TimerTask, (cfg.autoStopMinutes as long) * 60000L)
UIManager.put(KEY, fresh)
UIManager.put(JAR_KEY, chosen)

return say("loaded, built " + new Date(source.lastModified()) + ", SHA-256 " + hash + "\n" + status)
