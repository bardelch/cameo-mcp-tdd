/*
 * text_scan.groovy: a mock-up, to learn what is worth building. Could a check for suspicious text read a whole model in good time, and how often would it
 * be wrong? Counts the texts of the open project that hold HTML, hidden characters or mixed alphabets (G-022, G-031, D-133).
 *
 * READ ONLY: changes nothing in the project, and needs no tunnel, no token and no plugin. Best on a real model, with what it uses.
 * The result holds counts and times, never a name or a text of the model. Press "Copy result" and paste it wherever it is wanted.
 * It reads in short turns, so that Cameo stays usable. Closing the window stops it.
 */
import java.awt.BorderLayout
import java.awt.datatransfer.StringSelection
import java.awt.event.ActionListener
import java.util.regex.Pattern
import javax.swing.*
import com.nomagic.magicdraw.core.Application
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement

int MOST = 2000000                  // elements; more are not read, and the result says so
def application = Application.getInstance()
def project = application.getProject()
if (project == null) { return "Open a project first, then run this macro again." }

// Java's \b and \w know only ASCII here, which is right for HTML.
def RULES = [
    "begins with <html>"            : Pattern.compile("\\A\\s*<html", Pattern.CASE_INSENSITIVE),
    "an HTML tag or comment"        : Pattern.compile("<[A-Za-z/!]"),
    "a tag with an address"         : Pattern.compile("<[A-Za-z][^<>]{0,500}?\\b(?:src|href|background|data|action)\\s*=", Pattern.CASE_INSENSITIVE),
    "a tag with a web address"      : Pattern.compile("<[A-Za-z][^<>]{0,500}?=\\s*[\"']?\\s*(?:https?:|ftp:|file:|//|\\\\\\\\)", Pattern.CASE_INSENSITIVE),
    "a link to an element (mdel:)"  : Pattern.compile("\\bmdel:", Pattern.CASE_INSENSITIVE),
    "escapes such as &lt;"          : Pattern.compile("&(?:amp|lt|gt|quot|#039|#39|apos|nbsp);"),
    "a < that the name rule refuses": Pattern.compile("<[A-Za-z/!]"),
    "& or a quote"                  : Pattern.compile("[&\"']"),
    "direction-changing characters" : Pattern.compile("[\\x{202A}-\\x{202E}\\x{2066}-\\x{2069}]"),
    "invisible tag characters"      : Pattern.compile("[\\x{E0000}-\\x{E007F}]"),
    "zero-width characters"         : Pattern.compile("[\\x{200B}-\\x{200F}\\x{2060}-\\x{2064}\\x{FEFF}]"),
    "a soft hyphen"                 : Pattern.compile("\\x{00AD}"),
    "a line end or tab"             : Pattern.compile("[\\t\\r\\n]"),
    "two alphabets in one word"     : Pattern.compile("\\p{IsLatin}[\\p{IsCyrillic}\\p{IsGreek}]|[\\p{IsCyrillic}\\p{IsGreek}]\\p{IsLatin}")
]
def NAMES_ONLY = ["a < that the name rule refuses", "a line end or tab"] as Set
def KINDS = ["name", "comment", "tag"]
def tagged = null
try { tagged = Class.forName("com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue", true, Comment.getClassLoader()) } catch (Throwable ignored) { }

def texts = [:].withDefault { 0 }   // "own name" -> how many
def hits = [:].withDefault { 0 }    // "own name <rule>" -> how many
long longest = 0L, characters = 0L
def look = { String whose, String kind, String text ->
    if (text == null || text.isEmpty()) { return }
    texts[whose + " " + kind]++; characters += text.length(); longest = Math.max(longest, (long) text.length())
    RULES.each { rule, pattern -> if ((kind == "name" || !(rule in NAMES_ONLY)) && pattern.matcher(text).find()) { hits[whose + " " + kind + " " + rule]++ } }
}
def todo = new ArrayDeque([project.getPrimaryModel()])
long read = 0L, work = 0L, started = System.nanoTime(), slowest = 0L
def unreadable = [:].withDefault { 0 }
def ended = null
def turn = { long most ->           // reads for about this many nanoseconds
    long from = System.nanoTime()
    while (!todo.isEmpty() && read < MOST && System.nanoTime() - from < most) {
        def e = todo.pop(); read++
        try {
            String whose = e.isEditable() ? "own" : "library"
            if (e instanceof Comment) { look(whose, "comment", e.getBody()) }
            else if (e instanceof NamedElement) { look(whose, "name", e.getName()) }
            if (tagged != null && tagged.isInstance(e)) { e.getValue().each { look(whose, "tag", it == null ? null : String.valueOf(it)) } }
            todo.addAll(e.getOwnedElement())
        } catch (Exception x) { unreadable[x.getClass().getSimpleName()]++ }
    }
    long took = System.nanoTime() - from; work += took; slowest = Math.max(slowest, took)
    if (ended == null && (todo.isEmpty() || read >= MOST)) { ended = todo.isEmpty() ? "complete" : "stopped at " + MOST + " elements" }
    return ended != null
}
// Would a real HTML parser be there without bringing one?
def parser = { String name -> try { Class.forName(name, false, Application.getClassLoader()); "yes" } catch (Throwable t) { "no" } }
def report = {
    def lines = ["Text scan, " + (ended ?: "not finished") + ", Java " + System.getProperty("java.version")]
    lines << "elements: " + read + "; reading took " + Math.round(work / 1.0e6d) + " ms, with pauses " + Math.round((System.nanoTime() - started) / 1.0e6d) + " ms; longest turn " + Math.round(slowest / 1.0e6d) + " ms"
    lines << "characters: " + characters + "; longest text " + longest << "not readable: " + (unreadable.isEmpty() ? "none" : unreadable.toString()) << "text tags looked at: " + (tagged == null ? "no" : "yes")
    ["own", "library"].each { whose ->
        lines << "" << whose + ": " + KINDS.collect { texts.getOrDefault(whose + " " + it, 0) + " " + it + "s" }.join(", ")
        RULES.keySet().each { rule -> def n = KINDS.collect { hits.getOrDefault(whose + " " + it + " " + rule, 0) }; if (n.sum() > 0) { lines << "  " + rule + ": " + n[0] + " names, " + n[1] + " comments, " + n[2] + " tags" } }
    }
    lines << "" << "HTML parsers in Cameo: jsoup " + parser("org.jsoup.Jsoup") + ", OWASP sanitizer " + parser("org.owasp.html.PolicyFactory") + ", Java's own " + parser("javax.swing.text.html.parser.ParserDelegator")
    return lines.join("\n")
}
if (java.awt.GraphicsEnvironment.isHeadless()) { while (!turn(40000000L)) { }; return report() }        // only the authors' own trial

def area = new JTextArea("Reading..."); area.setEditable(false)
def copy = new JButton("Copy result"); copy.setEnabled(false)
copy.addActionListener({ event -> java.awt.Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new StringSelection(area.getText()), null); copy.setText("Copied") } as ActionListener)
def window = new JDialog(application.getMainFrame(), "Text scan (read only)", false)
window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE)
def timer = null
timer = new javax.swing.Timer(15, { event ->
    try {
        if (application.getProject() == null || !application.getProject().is(project)) { ended = "stopped: another project is open" }
        else if (!turn(40000000L)) { area.setText("Reading... " + read + " elements"); return }
    } catch (Throwable t) { ended = "failed: " + t.getClass().getSimpleName() }
    timer.stop(); area.setText(report()); area.setCaretPosition(0); copy.setEnabled(true)
} as ActionListener)
window.addWindowListener(new java.awt.event.WindowAdapter() { void windowClosed(java.awt.event.WindowEvent e) { timer.stop() } })
def whole = new JPanel(new BorderLayout(6, 6)); whole.add(new JScrollPane(area), BorderLayout.CENTER); whole.add(copy, BorderLayout.SOUTH)
window.setContentPane(whole); window.setSize(820, 560); window.setLocationRelativeTo(application.getMainFrame()); window.setVisible(true)
timer.start()
return "Reading. The result comes in its own window; nothing is changed."
