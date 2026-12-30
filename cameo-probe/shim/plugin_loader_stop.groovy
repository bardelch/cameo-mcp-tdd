/* plugin_loader_stop.groovy: stops the plugin that plugin_loader.groovy loaded. An installed plugin is not touched. */
import java.nio.file.Files
import javax.swing.UIManager

def KEY = "cameo.dev.plugin"
def holder = UIManager.get(KEY)
String line = "Cameo dev plugin: nothing was loaded by plugin_loader.groovy"
if (holder instanceof Map) {
    UIManager.put(KEY, null)
    try { holder.timer?.cancel() } catch (Throwable ignored) { }
    boolean closed = false
    try { closed = holder.plugin.close() } catch (Throwable ignored) { }
    try { holder.loader?.close() } catch (Throwable ignored) { }
    try { if (holder.copy != null) { Files.deleteIfExists(holder.copy) } } catch (Throwable ignored) { }
    line = closed ? "Cameo dev plugin: stopped" : "Cameo dev plugin: could not be stopped cleanly; restart Cameo"
}
println line
try { com.nomagic.magicdraw.core.Application.getInstance().getGUILog().log(line) } catch (Throwable ignored) { }
return line
